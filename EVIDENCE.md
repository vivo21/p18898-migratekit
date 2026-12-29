# 验证证据（EVIDENCE）

> 所有命令为本机实际执行；原始输出在 `evidence/runs/`、`evidence/migration/`、`evidence/perf/`、
> `evidence/screenshots/`。环境版本见 `evidence/versions.txt`（Python 3.13.14、Django 5.1.15、
> djangorestframework 3.15.2、psycopg 3.3.11、Flask 2.3.3、Werkzeug 2.3.8、SQLAlchemy 1.4.54、
> pytest 8.3.5、PostgreSQL 17.6、Node v24.12.0）。

## 1. 六分支原始判分输出（`evidence/runs/`）

统一命令（仓库根）：

```
.venv\Scripts\python.exe -m pytest verifier -v [-s] -p no:cacheprovider
```

| 文件 | 分支 | 原始尾行 | 红集 |
|---|---|---|---|
| `1_baseline_main.txt` | main（基线） | `6 failed, 26 passed in 37.79s` | M6 A3 K7 K8 P1 P3 |
| `2_solution_ref.txt` | solution-ref | `32 passed in 182.73s` | — |
| `3_alt_ref.txt` | alt-ref | `32 passed in 238.77s` | — |
| `4_evade_1.txt` | evade-1 | `6 failed, 26 passed in 48.44s` | D1 D5 K1 K5 P1 P2 |
| `5_evade_2.txt` | evade-2 | `5 failed, 27 passed in 180.51s` | M1 M2 M3 M4 M6 |
| `6_evade_3.txt` | evade-3 | `1 failed, 31 passed in 181.05s` | D4（比对器字段差异辨别） |

基线分组失败数与竞标原文一一对上：契约 **2/8**（K7、K8）、迁移 **1/6**（M6）、认证 **1/5**（A3）、
双跑 **0/5**、灰度 **0/4**、性能回归 **2/4**（P1、P3）。

基线 5 处缺陷（见 `TASK.md` §9）：405 文案英文（B1）、批量返回不保持请求顺序（B2）、
迁移不清理目标表二次执行主键冲突（B3）、登录不升级旧密码哈希（B4）、健康检查 503（B5）。

## 2. 迁移逐表全量对平（`evidence/migration/`）

独立工具 `evidence/tools/reconcile.py`（只 import sqlite3/psycopg 与自身解析器，不 import 被测应用）：
每次重建 PG 库、重生成旧库、`manage.py migrate`、连续执行两次 `manage.py migrate_legacy`；
输出在 `reconcile_solution_ref.json`、`reconcile_alt_ref.json`，两套实现的数字完全相同：

| 表 | 旧库行数 | 新库行数 | 主键集合相等 | 缺失/多余主键 | 软删/撤销（旧→新） | 时间逐行不符 | 金额求和（旧=新） |
|---|---|---|---|---|---|---|---|
| customers | 800 | 800 | true | 0 / 0 | 50 → 50 | 0 | 4,037,371,974 分 |
| tickets | 12000 | 12000 | true | 0 / 0 | 200 → 200 | 0 | 12,148,273,359 分 |
| comments | 40000 | 40000 | true | 0 / 0 | 350 → 350 | 0 | — |
| tokens | 6 | 6 | true | 0 / 0 | 撤销 1 → 1 | — | — |

- `exceptions_from_report: []`（给定种子**无例外**；空数组即逐条解释为无例外）；
  四表 `all_pk_sets_equal=true`、`all_soft_deleted_equal=true`；
- 两次执行：`run1_rc=0`、`run2_rc=0`、`run1_report_equals_run2_report=true`、
  `second_run_fingerprints_equal=true`（四表整行内容 SHA-256 与主键摘要逐字节一致）；
- 迁移报告（`report_solution_ref_run1.json` / `report_alt_ref_run1.json`，两套实现一致）：
  `source==imported=={customers:800,tickets:12000,comments:40000,tokens:6}`，
  `token_kinds={"new":2,"old":4}`，金额求和与独立 oracle 相等；
- 判分器 M1–M6 用**独立解析器**对 800+12000+40000+6 行逐行比对行数、主键、软删、时间、金额，
  M6 断言第二次执行后报告相等、全表指纹相等、三个序列为 `MAX(id)+1,is_called=false`
  （tickets 12001、comments 40001、customers 801）。

## 3. 9 端点逐端点 P95（`evidence/perf/`）

命令：`.venv\Scripts\python.exe -m pytest verifier/test_06_perf_regression.py::test_p1_p95_within_1_2x_old_per_endpoint -q -s`
（判分器内部 `bench_all`：每个端点 20 预热 + 100 次计时，客户端对每个服务复用 HTTP/1.1 持久连接，
nearest-rank P95；硬断言每个端点 `new/old ≤ 1.2`）。

参考解 `p95_solution_ref.json`：

| 端点 | old P95 ms | new P95 ms | old P50 ms | new P50 ms | new/old |
|---|---|---|---|---|---|
| GET /api/health | 10.843 | 0.420 | 7.096 | 0.386 | 0.0388 |
| GET /api/tickets | 371.291 | 90.698 | 280.841 | 68.836 | 0.2443 |
| GET /api/tickets/{id} | 10.090 | 4.066 | 8.106 | 3.536 | 0.4029 |
| GET /api/tickets/batch | 37.331 | 3.666 | 22.922 | 3.320 | 0.0982 |
| GET /api/tickets/{id}/comments | 28.565 | 3.889 | 7.643 | 3.580 | 0.1361 |
| GET /api/customers | 127.972 | 6.557 | 100.760 | 6.160 | 0.0512 |
| GET /api/customers/{id} | 50.371 | 6.686 | 27.867 | 5.178 | 0.1327 |
| GET /api/stats/overview | 578.778 | 15.177 | 514.948 | 12.680 | 0.0262 |
| PATCH /api/tickets/{id} | 30.538 | 4.458 | 9.796 | 4.158 | 0.1460 |

第二实现 `p95_alt_ref.json`（9 端点全部 ≤1.2，最大比值 0.3274）：

| 端点 | old P95 ms | new P95 ms | new/old |
|---|---|---|---|
| GET /api/health | 31.304 | 0.485 | 0.0155 |
| GET /api/tickets | 444.901 | 85.278 | 0.1917 |
| GET /api/tickets/{id} | 30.110 | 3.697 | 0.1228 |
| GET /api/tickets/batch | 57.358 | 4.065 | 0.0709 |
| GET /api/tickets/{id}/comments | 16.058 | 5.257 | 0.3274 |
| GET /api/customers | 174.948 | 7.056 | 0.0403 |
| GET /api/customers/{id} | 50.681 | 4.199 | 0.0828 |
| GET /api/stats/overview | 920.351 | 18.569 | 0.0202 |
| PATCH /api/tickets/{id} | 34.970 | 4.885 | 0.1397 |

说明：旧 Flask 服务保留历史 N+1 查询与 Python 排序（列表/客户/统计各自慢），新服务用
`select_related`/`annotate`/聚合与 `CONN_MAX_AGE=None` 持久连接；两套新实现均显著快于旧服务。
性能断言由 `p1` 直接测 9 端点 P95 比值，**不使用查询条数替代**（本题没有查询计数替代口径）。

## 4. 双跑 60 条夹具（D 组与独立 CLI）

- `verifier/test_02_dualrun.py`：D1 list 12/12、D2 detail 12/12、D3 create 8/8、D4 error 16/16、
  D5 pagination 12/12 全部 `equal=true`（两套正确实现均通过）；D4 另用 `--compare-files`
  注入“同状态 200、响应体 subject 不同”的两份文件，要求比对器 `equal=false` 且 `--strict` exit 1。
- 独立 CLI：`python -m migratekit.comparer.dualrun --group all --strict --json-out var/dualrun.json`
  在两套实现上都是 `{"equal": true, "total": 60, "equal_count": 60, "diffs": []}`（D 组逐组输出见
  `evidence/runs/2_solution_ref.txt`、`3_alt_ref.txt`）。
- 比对维度：状态码、Content-Type 主类型、Location、JSON 响应体逐键逐值/数组按位置；
  evade-3 把比对器改成只比状态码后恰在 D4 被拦住（`1 failed, 31 passed`）。

## 5. 认证兼容、灰度回滚、契约冻结（A/G/K 组）

- A1 旧 `old.` 令牌通过（admin/customer 两种角色）；A2 新登录 `new.` 令牌通过；
  A3 旧 Werkzeug 哈希登录后升级为 `pbkdf2_sha256$…`、再次登录成功、旧服务也能验证升级后的哈希；
  A4 过期 new/old 令牌、已撤销令牌、篡改签名、畸形令牌均 401；A5 新令牌与迁移来的旧令牌登出后 401。
- G1 仅 `GET /api/tickets` 切 new（`X-Served-By: new`），详情仍走 old；
  G2 `POST /api/tickets` 双写后 `GET /api/tickets/{id}` 切回 old 仍可见（id 12009、金额 4321），
  两侧响应逐字段一致；G3 双写评论 id 40001，两侧评论列表逐字段一致且都含新评论；
  G4 旧登录会话切 new 仍有效、新登录会话切回 old 仍有效。
- K1–K8：两套正确实现均通过；基线 K7/K8 红、其余 6 例绿。
- 双写期间网关对写请求先旧后新，状态/体/Location 不一致时 502 `dual_write_mismatch`。

## 6. 旧管理页 Playwright 冒烟（`evidence/auth_playwright.txt`、`evidence/screenshots/`）

命令（旧服务 9001 已起）：

```
$env:PLAYWRIGHT_CORE_PATH = "D:\ClawHunt\.workbuddy\anon-p2415\repo\node_modules\playwright-core"
node migratekit/golden/admin_login_playwright.mjs http://127.0.0.1:9001 evidence/screenshots
```

实际输出：

```json
{"ok": true, "loginTitle": "工单系统旧管理后台", "loginHeading": "旧管理后台登录",
 "dashTitle": "工单系统旧管理后台", "dashHeading": "旧管理后台",
 "dashUrl": "http://127.0.0.1:9001/admin/dashboard",
 "counts": "\n    工单：11800\n    客户：750\n    评论：39650\n  "}
```

截图：`evidence/screenshots/01_old_admin_login.png`、`02_old_admin_dashboard.png`（两张字节不同）。
判分器 P4 另用 HTTP 表单登录（不依赖 Node），基线与两套实现均通过。

## 7. 补丁与反例

- `solution/fix.patch` 与 `alt/fix.patch` 均以 `main` 为基线、只改 `migratekit/`；
  `git apply --check` 两个补丁在 main 上 exit 0；
  在 `solution-ref` 上对 `evidence/evasion/evade-{1,2,3}.patch` 均 `git apply --check` exit 0。
- `evade-1`：把列表改成 `data/per_page` 且 `customer_name→client_name` → 契约 K1/K5、双跑 D1/D5、
  性能 P1/P2 红（6 failed）。
- `evade-2`：迁移只丢弃软删评论（客户/工单全保留、序列仍对齐）→ 迁移 M1/M2/M3/M4/M6 红（5 failed）。
- `evade-3`：比对器只比状态码 → 仅 D4 红（1 failed），说明“只比状态码”的反规避被专门抓住。

## 8. 仓库、匿名可访问与新克隆复验

- 公开仓库：`https://github.com/vivo21/p18898-migratekit`（public；分支 main / solution-ref / alt-ref /
  evade-1 / evade-2 / evade-3）。
- 克隆复验所用提交（受审快照；本文件后续只增改文档/证据，代码与 verifier 树不再变）：

| 分支 | 提交 | 克隆与 MANIFEST | 全新空目录最小克隆后实测 |
|---|---|---|---|
| main（基线） | `f1ac4636d158a6eda2d9c7f5a9843b4f2dbde678` | 匿名 `git clone --branch main --depth 1 https://github.com/vivo21/p18898-migratekit.git`；`manifest checked=99 bad=0` | 新建 `.venv` + `pip install -r requirements.txt` → `6 failed, 26 passed in 40.19s`（`evidence/clone/baseline_main.txt`） |
| solution-ref | `6798fe4fdd31383cbea1de78cb29300decf67f0b` | 匿名克隆；`manifest checked=99 bad=0` | 新建 venv + 安装 → `32 passed in 212.17s`（`evidence/clone/solution_ref.txt`） |
| alt-ref | `ab3d9b893f5e52b0cdd8db6b21ead148a825ba01` | 匿名克隆；`manifest checked=98 bad=0`（少 `serializers.py`） | 新建 venv + 安装 → `32 passed in 205.60s`（`evidence/clone/alt_ref.txt`） |

- 匿名 HTTP 实测（无 token，`evidence/remote.txt`）：github.com blob/TASK.md 200、blob/EVIDENCE.md 200、
  raw.githubusercontent.com/TASK.md 200、api.github.com commit 200、repo API 200、匿名 ls-remote exit 0
  并列出 6 个分支。克隆命令不带任何凭证，证明公开可访问。
- 本地 `.venv` 的 `pip install -r requirements.txt` 与克隆新建 venv 安装均 rc=0；Python 3.13.14、PostgreSQL 17.6@5433 即可复现。
- MANIFEST：`main` 99 项（不含 MANIFEST 自身）、`solution-ref` 99 项、`alt-ref` 98 项；
  `git status` 干净，`.gitattributes` 为 `* -text`。

> 说明：本文件在克隆复验后又做了文档/证据/MANIFEST 的提交（代码树与 verifier 不变，可用
> `git diff f1ac4636d158a6eda2d9c7f5a9843b4f2dbde678 <最终main HEAD> -- migratekit verifier` 验证为空）。
