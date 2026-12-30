# 验证证据（EVIDENCE）

> 本文件是**独立复核第 1 轮后发现并修复**的最终证据。所有命令为本机实际执行；原始输出在
> `evidence/runs/`、`evidence/migration/`、`evidence/perf/`、`evidence/screenshots/`、`evidence/clone/`。
> 环境版本见 `evidence/versions.txt`（Python 3.13.14、Django 5.1.15、djangorestframework 3.15.2、
> psycopg 3.3.11、Flask 2.3.3、Werkzeug 2.3.8、SQLAlchemy 1.4.54、pytest 8.3.5、PostgreSQL 17.6、
> Node 22.23.4 官方 win-x64 二进制）。

## 1. 六分支最终判分输出（`evidence/runs/`）

统一命令（仓库根）：

```
.venv\Scripts\python.exe -m pytest verifier -v [-s] -p no:cacheprovider
```

| 文件 | 分支 | 原始尾行 | 红集 |
|---|---|---|---|
| `1_baseline_main.txt` | main（基线） | `6 failed, 26 passed in 42.91s` | M6 A3 K7 K8 P1 P3 |
| `2_solution_ref.txt` | solution-ref | `32 passed in 246.89s` | — |
| `3_alt_ref.txt` | alt-ref | `32 passed in 241.60s` | — |
| `4_evade_1.txt` | evade-1 | `7 failed, 25 passed in 56.91s` | D1 D5 K1 K3 K5 P1 P2 |
| `5_evade_2.txt` | evade-2 | `6 failed, 26 passed in 245.93s` | M1 M2 M3 M4 M6 D1 |
| `6_evade_3.txt` | evade-3 | `1 failed, 31 passed in 263.58s` | D4（比对器字段差异辨别） |

基线分组失败数与竞标原文一一对上：契约 **2/8**（K7、K8）、迁移 **1/6**（M6）、认证 **1/5**（A3）、
双跑 **0/5**、灰度 **0/4**、性能回归 **2/4**（P1、P3）。

基线 5 处缺陷（`TASK.md` §9）：405 文案英文（B1）、批量返回不保持请求顺序（B2）、
迁移不清理目标表二次执行主键冲突（B3）、登录不升级旧密码哈希（B4）、健康检查 503（B5）。
第 1 轮复核指出的两类 high 缺陷（迁移父行坏数据级联、跨服务登出）已在**所有分支**修复：
- 迁移遇坏父行：子行逐条记 `missing_parent_customer` / `missing_parent_ticket` / `missing_parent_author`，不崩溃、不静默丢行；
- 登出：旧/新服务共享撤销表 `var/revoked_jti.txt`（`TICKETKIT_REVOKED_FILE`），两端任一登出，两端都 401；
- A5 扩展为 4 种跨服务登出组合；M6 增加坏父行级联例外子用例（原 32 例内，不新增第 33 项）；
- K3 增加 PATCH/DELETE 成功路径；K4/K8 增加 Unicode 伪数字参数 422；502 的 `X-Served-By` 收口为 `old|new`；
- 工单评论计数改为相关子查询（列表 new P95 由 ~70ms 降到 ~5.5ms）；PATCH 基准 5 轮 × 40 次取中位 P95。

## 2. 迁移逐表全量对平（`evidence/migration/`）

独立工具 `evidence/tools/reconcile.py`（只 import sqlite3/psycopg 与自身解析器，不 import 被测应用）：
每次重建 PG 库、重生成旧库、`manage.py migrate`、连续执行两次 `manage.py migrate_legacy`；
输出在 `reconcile_solution-ref.json`、`reconcile_alt-ref.json`，两套实现数字完全相同：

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
- 例外级联实测（`exception_cascade_solution-ref.json`）：把旧库客户 11 的 `credit_text` 改成坏金额后，
  迁移命令 rc=0，报告 `exceptions=111`（客户 1 条 `bad_amount`、其 15 张工单 `missing_parent_customer`、
  94 条评论 `missing_parent_ticket`/`missing_parent_author`、1 条令牌 `missing_parent_customer`），
  `source = imported + exceptions` 逐表成立（customers 800=799+1、tickets 12000=11985+15、
  comments 40000=39906+94、tokens 6=5+1），随后恢复正常种子迁移 rc=0、报告与首次一致；
- 判分器 M1–M6 用**独立解析器**对 800+12000+40000+6 行逐行比对行数、主键、软删、时间、金额，
  M6 断言第二次执行后报告相等、全表指纹相等、三个序列为 `MAX(id)+1,is_called=false`
  （tickets 12001、comments 40001、customers 801）。

## 3. 9 端点逐端点 P95（`evidence/perf/`）

命令：`.venv\Scripts\python.exe -m pytest verifier/test_06_perf_regression.py::test_p1_p95_within_1_2x_old_per_endpoint -q -s`
（判分器内部 `bench_all`：同一台机器、持久连接、nearest-rank P95；`GET /api/tickets`、`GET /api/customers`、
`GET /api/stats/overview` 为 20 预热 + 100 次；health、详情、batch、comments、customer 详情为 20 预热 + 250 次；
PATCH 为 5 轮 ×（10 预热 + 40 次）取 5 轮 P95 中位数；硬断言每个端点 `new/old ≤ 1.2`）。

参考解 `p95_solution_ref.json`（9 端点最大比值 0.2142）：

| 端点 | old P95 ms | new P95 ms | new/old | 样本 n |
|---|---|---|---|---|
| GET /api/health | 29.823 | 0.490 | 0.0164 | 250 |
| GET /api/tickets | 401.730 | 5.566 | 0.0139 | 100 |
| GET /api/tickets/{id} | 21.983 | 4.709 | 0.2142 | 250 |
| GET /api/tickets/batch | 47.792 | 3.924 | 0.0821 | 250 |
| GET /api/tickets/{id}/comments | 28.903 | 4.483 | 0.1551 | 250 |
| GET /api/customers | 123.206 | 6.461 | 0.0524 | 100 |
| GET /api/customers/{id} | 50.246 | 5.302 | 0.1055 | 250 |
| GET /api/stats/overview | 597.401 | 13.226 | 0.0221 | 100 |
| PATCH /api/tickets/{id} | 98.771 | 5.231 | 0.0530 | 200 |

第二实现 `p95_alt_ref.json`（9 端点全部 ≤1.2，最大比值 0.2503）：

| 端点 | old P95 ms | new P95 ms | new/old | 样本 n |
|---|---|---|---|---|
| GET /api/health | 21.203 | 0.479 | 0.0226 | 250 |
| GET /api/tickets | 507.721 | 5.092 | 0.0100 | 100 |
| GET /api/tickets/{id} | 25.136 | 3.274 | 0.1303 | 250 |
| GET /api/tickets/batch | 40.022 | 3.934 | 0.0983 | 250 |
| GET /api/tickets/{id}/comments | 16.585 | 4.151 | 0.2503 | 250 |
| GET /api/customers | 132.707 | 5.945 | 0.0448 | 100 |
| GET /api/customers/{id} | 49.290 | 4.526 | 0.0918 | 250 |
| GET /api/stats/overview | 634.372 | 13.184 | 0.0208 | 100 |
| PATCH /api/tickets/{id} | 93.076 | 4.304 | 0.0462 | 200 |

说明：旧 Flask 服务保留历史 N+1 与 Python 排序（列表/客户/统计/PATCH 各自慢），新服务用
`select_related`/相关子查询/聚合与 `CONN_MAX_AGE=None` 持久连接；两套新实现均显著快于旧服务。
性能断言由 `p1` 直接测 9 端点 P95 比值，**不使用查询条数替代**。

## 4. 双跑 60 条夹具（D 组与独立 CLI）

- 夹具组成：`list` 12（含 stats、customers 列表等只读）、`detail` 12（含详情、评论列表、客户详情）、
  `create` 8（6 条创建 + PATCH 成功 + DELETE 已软删工单返回 404 边界；DELETE 成功路径由 K3 覆盖）、
  `error` 16、`pagination` 12，共 60 条；
  写入夹具逐条交替请求旧/新，保持两库序列同步（创建 id 12001–12006；灰度后续新建 id 12007）。
- `verifier/test_02_dualrun.py`：D1 list 12/12、D2 detail 12/12、D3 写操作 8/8、D4 error 16/16、
  D5 pagination 12/12 全部 `equal=true`（两套正确实现均通过）；D4 另用 `--compare-files`
  注入“同状态 200、响应体 subject 不同”的两份文件，要求比对器 `equal=false` 且 `--strict` exit 1。
- 独立 CLI：`python -m migratekit.comparer.dualrun --group all --strict --json-out var/dualrun.json`
  在两套实现上都是 `{"equal": true, "total": 60, "equal_count": 60, "diffs": []}`（D 组逐组输出见
  `evidence/runs/2_solution_ref.txt`、`3_alt_ref.txt`）。
- 比对维度：状态码、Content-Type 主类型、Location、JSON 响应体逐键逐值/数组按位置；
  evade-3 把比对器改成只比状态码后恰在 D4 被拦住（`1 failed, 31 passed`）。
- evade-1 把列表改成 `data/per_page` + `client_name` → D1/D5/K1/K3/K5/P1/P2 红（7 failed）；
  evade-2 漏掉软删评论 → M1/M2/M3/M4/M6 + D1（stats 的 deleted_comments 对不上）红（6 failed）。

## 5. 认证兼容、灰度回滚、契约冻结（A/G/K 组）

- A1 旧 `old.` 令牌通过（admin/customer 两种角色）；A2 新登录 `new.` 令牌通过；
  A3 旧 Werkzeug 哈希登录后升级为 `pbkdf2_sha256$…`、再次登录成功、旧服务也能验证升级后的哈希；
  A4 过期 new/old 令牌、已撤销令牌、篡改签名、畸形令牌均 401；
  A5 登出失效：新服务登录→新服务登出（两端 401）；迁移 `customer_old` 新端登出（旧端 401）；
  旧端登录 old 令牌→新端登出（两端 401）；新端登录 new 令牌→旧端登出（两端 401）。
- G1 仅 `GET /api/tickets` 切 new（`X-Served-By: new`），详情仍走 old；
  G2 `POST /api/tickets` 双写后 `GET /api/tickets/{id}` 切回 old 仍可见（id 12007、金额 4321），
  两侧响应逐字段一致；G3 双写评论 id 40001，两侧评论列表逐字段一致且都含新评论；
  G4 旧登录会话切 new 仍有效、新登录会话切回 old 仍有效。
- K1–K8：两套正确实现均通过；基线 K7/K8 红、其余 6 例绿。
  K3 覆盖创建 201+Location、PATCH 成功、DELETE 成功、软删后 404 与 include_deleted 可读；
  K4/K8 覆盖 Unicode 伪数字（上标²）→ 422 JSON 而非 500。
- 双写期间网关对写请求先旧后新，状态/体/Location 不一致时 502 `dual_write_mismatch`
  （`X-Gray-Route: dual`、`X-Served-By: new`，符合枚举 old|new）。

## 6. 旧管理页 Playwright 冒烟（`evidence/auth_playwright.txt`、`evidence/screenshots/`）

命令（旧服务 9001 已起；Node 22.23.4 从官方 win-x64 zip 下载到任务临时目录，不进仓库）：

```
.\node.exe --version   # v22.23.4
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
- `evade-1`：把列表改成 `data/per_page` 且 `customer_name→client_name` → D1/D5/K1/K3/K5/P1/P2 红（7 failed）。
- `evade-2`：迁移只丢弃软删评论（客户/工单全保留、序列仍对齐）→ M1/M2/M3/M4/M6 红 + D1（stats 差异）红（6 failed）。
- `evade-3`：比对器只比状态码 → 仅 D4 红（1 failed），说明“只比状态码”的反规避被专门抓住。

## 8. 独立复核第 1 轮（失败）与修复

独立 AI 会话（非人工签字）在固定提交 `a78ec40a8cf5425ca5fd9017eb175b33664f542f`（修复前）独立复跑并给出
**fail**，报告在 `evidence/review/REVIEW-round1.md` / `review-round1.json`。实际复跑：
main `6 failed, 26 passed in 37.98s`、solution-ref `32 passed in 199.72s`、alt-ref `32 passed in 215.20s`、
evade-1 6 failed、evade-2 5 failed、evade-3 1 failed、P1 重跑 `1 passed in 175.53s`（最大比值 0.2107）、
自建 10 组 105 个检查。

第 1 轮缺陷与本轮修复/被哪个用例/证据覆盖：

| 级别 | 第 1 轮缺陷 | 修复 | 当前验证 |
|---|---|---|---|
| high | 迁移坏父行触发子行外键崩溃、不生成报告 | 子行逐条记 `missing_parent_*` 并跳过；迁移不崩溃、报告照常生成；`source=imported+exceptions` | `exception_cascade_solution-ref.json`（111 条例外、rc=0）；M6 内新增级联子用例两套实现通过；旧代码会被该子用例拦住 |
| high | 跨服务登出后令牌仍可访问（迁移令牌、旧签发、新签发） | 旧/新服务共享撤销表（`TICKETKIT_REVOKED_FILE`，默认 `var/revoked_jti.txt`），登出追加 jti、两端校验都查 | A5 扩展为 4 种跨服务登出组合，两套实现通过 |
| medium | 32 例/60 夹具漏上述 D1/D2、DELETE 成功路径无测试 | A5/M6/K3/K4/K8 在原 32 例内补强；60 夹具扩展路由（stats/customers/comments/customer detail/PATCH/DELETE） | 最终 `evidence/runs/` 六分支实际输出 |
| medium | `REVIEW.md` 复核前不存在却标记已兑现 | 本轮写入 `REVIEW.md` + `evidence/review/` 两轮记录；`SELF-CHECK` 如实写“第 1 轮 fail、第 2 轮复审结论” | 仓库文件与最终 SHA |
| low | Unicode 伪数字查询参数 500 | 新旧服务所有整数参数改为 ASCII 0-9 校验（`is_ascii_digits`/`_ascii_digits`） | K4/K8 新增 `page=%C2%B2` 等 → 422；两套实现通过 |
| low | dual 失配 502 的 `X-Served-By=dual` 超出枚举 | 502 也返回 `X-Served-By: new`（枚举 old|new） | 代码 + TASK §7；网关检查 |
| low | EVIDENCE/SELF-CHECK 的 MANIFEST 计数、快照 SHA、scan 计数陈旧 | 本轮按最终文件重算并回填（MANIFEST 覆盖全部受控文件；clone 快照见 §9） | `MANIFEST.sha256`、§9 |
| low | 新工程 26 源文件（承诺 30）、Node v24（承诺 22.23.4） | 新工程增至 31 文件（alt-ref 30；`constants/http/password/querysets/health` 均为实际使用模块）；下载 Node 22.23.4 官方二进制重跑 Playwright | `evidence/versions.txt`、`auth_playwright.txt`、文件计数见 SELF-CHECK §2 |

第 2 轮独立复核（同一独立 AI 会话对修复后提交复审）结论：**pass**，第 1 轮 8 项缺陷全部关闭，无新 high/medium。
复审实际复跑：main @ `c04d59f` `6 failed, 26 passed in 45.48s`（M6 A3 K7 K8 P1 P3）；
solution-ref @ `c8c97a9` `32 passed in 282.56s`；alt-ref @ `90f905c` `32 passed in 251.79s`；
evade-1 `7 failed, 25 passed in 66.65s`、evade-2 `6 failed, 26 passed in 255.31s`、evade-3 `1 failed, 31 passed in 215.08s`；
P1 两套各重跑 `1 passed`（最大比值 0.1694 / 0.1608）；60 夹具 `--group all --strict` 两套与跨实现均 60/60、0 diff；
自建 C1–C10 两套均 10/10 组、115/115 检查通过；坏 ticket 12000 场景 rc=0、4 条例外，坏 customer 3 场景 rc=0、
446 条例外，customer 11 场景 111 条例外，均 `source=imported+exceptions` 且二次重跑报告/指纹一致；
MANIFEST main 111/111、solution-ref 111/111、alt-ref 110/110、evade 各 71/71（bad=0）；旧 StockLoop main 仍
`ae4fb10a5223...`、`159b07d` 为祖先。唯一 low 文档项（C08 的 DELETE 打在已软删工单返回 404，非成功路径）已在本文件
与 TASK §6 改为“404 边界；DELETE 成功由 K3 覆盖”。详见 `evidence/review/REVIEW-round2.md` / `review-round2.json` / `REVIEW.md`。

## 9. 仓库、匿名可访问性与新克隆复验（修复版最终）

- 公开仓库：`https://github.com/vivo21/p18898-migratekit`（public，6 分支；旧 StockLoop 仓库未改）。
- 克隆复验快照提交（修复版）：

| 分支 | 提交 | 匿名克隆 + MANIFEST | 全新空目录最小克隆后实测 |
|---|---|---|---|
| main（基线） | `95a4d2d503047a0cddea71332aae1b2f839578a6` | 匿名 `git clone --branch main --depth 1 https://github.com/vivo21/p18898-migratekit.git`；`manifest checked=111 bad=0` | 新建 `.venv` + `pip install -r requirements.txt` → `6 failed, 26 passed in 35.41s`（`evidence/clone/baseline_main.txt`） |
| solution-ref | `8a6996e6aab1d1f4eea890a545d34d8fa8c452cf` | 匿名克隆；`manifest checked=111 bad=0` | 新建 venv + 安装 → `32 passed in 252.43s`（`evidence/clone/solution_ref.txt`） |
| alt-ref | `8901e3d5d10a641110b5be19748536f317d98a5e` | 匿名克隆；`manifest checked=110 bad=0`（少 `serializers.py`） | 新建 venv + 安装 → `32 passed in 273.85s`（`evidence/clone/alt_ref.txt`） |

- 匿名访问（`evidence/remote.txt`）：`blob/TASK.md` 200、`blob/EVIDENCE.md` 200、`raw.githubusercontent.com/TASK.md` 200、
  匿名 `git ls-remote` exit 0 列出 6 分支；共享出口的匿名 GitHub REST API 本次返回 403 rate limit（外部限流，非仓库 403；
  blob/raw/ls-remote 均正常）。克隆命令不带任何凭证。
- 禁词/凭证扫描（`evidence/scan.txt`）：`forbidden-word hits: 0`、`credential-pattern hits: 0`、`hit files: none`。
- 复核快照之后的提交只改文档/证据/复核记录/MANIFEST；代码、verifier、补丁树不变：
  `git diff 95a4d2d503047a0cddea71332aae1b2f839578a6 <最终main HEAD> -- migratekit verifier` 应为空
  （最终 commit SHA 以交付消息与 SELF-CHECK §9 为准）。
- 独立复核第 2 轮（同一独立 AI 会话，复审修复后的提交）记录见 `REVIEW.md` 与 `evidence/review/`。

## 10. 订单消息 #6258：P1 连接策略修复与全新环境复验（2026-12-30）

### 10.1 买家反馈与根因

买家 #6258 在 Linux ARM64、Python 3.13.18、PostgreSQL 17.6 上按原判分器复验 `ff26982f33e1`：
两套实现各 7/9 个端点 P95 超过 1.2 倍；健康检查旧→新分别为 1.41→49.35、1.78→49.25 毫秒，工单详情、
批量、评论、客户列表与详情、更新也超标。买家单测发现旧服务逐次关闭连接、新服务复用连接，等响应头约 45 毫秒；
在隔离容器中只给 Django runserver 的请求处理器启用 `TCP_NODELAY`，旧服务、判分器和阈值保持不变时，
双解均 32/32，最高比值 0.777 和 0.619。

根因：旧服务 Werkzeug 2.3 dev server 的协议版本为 `HTTP/1.0`，每个响应后关闭连接；新服务 Django 5.1
runserver 的协议版本为 `HTTP/1.1`，同一客户端持久连接被复用。Django 的响应头与响应体分多次写 socket；
Linux 上未设置 `TCP_NODELAY` 时，Nagle 算法与对端延迟 ACK 叠加，响应会多等约 40ms。关闭连接产生的 FIN
会让待发数据立即冲刷，因此旧服务没有同样的等待。

### 10.2 修复位置与连接策略

- `migratekit/new_django/manage.py`：当命令为 `runserver` 时，在执行命令前调用
  `ticketnew.server_tuning.enable_tcp_nodelay()`；
- `migratekit/new_django/ticketnew/server_tuning.py`：幂等地包装
  `django.core.servers.basehttp.WSGIRequestHandler.setup`，对每个已接受的连接 socket 执行
  `setsockopt(IPPROTO_TCP, TCP_NODELAY, 1)`；
- 连接策略：保留新服务 HTTP/1.1 keep-alive（复用连接），仅给每个连接启用 `TCP_NODELAY`；旧服务不改；
- 数据库连接仍为 `CONN_MAX_AGE=None`（Django 持久连接）、`CONN_HEALTH_CHECKS=False`；
- 判分器 `verifier/` 未改：仍为 10 文件 32 例，P1 仍对原 9 个端点逐项计算 new/old P95 并硬断言
  `<= 1.2`，采样、端点与阈值均不变；没有用查询条数替代，也没有放宽标准；
- 修复同步到全部六个分支：main、solution-ref、alt-ref、evade-1、evade-2、evade-3。

### 10.3 运行时 socket 证据

命令（在仓库根，运行 `evidence/msg6258/tools/verify_nodelay.py`；本次分别在 solution-ref 与 alt-ref
全新克隆上以 `VERIFY_ROOT` 指向克隆根执行，PostgreSQL 17.6 已由判分器迁移）：

```
.venv\Scripts\python.exe evidence/msg6258/tools/verify_nodelay.py
```

实际输出（完整文件 `evidence/msg6258/perf/runtime_nodelay.txt`、`runtime_nodelay_alt.txt`）：

```json
{"passed": true, "responses": 5, "all_status_200": true, "all_http_1_1": true,
 "same_client_socket_all_requests": true, "nodelay_setsockopt_calls": 2,
 "nodelay_lines": ["NODELAY_SET fd=720 value=1", "NODELAY_SET fd=732 value=1"]}
```

第二套实现同样 `passed=true`、5/5 响应 200、同一客户端 socket 复用 5 次、接受连接时 2 次
`NODELAY_SET ... value=1`。这证明修复落在真实 `manage.py runserver` 的启动路径上，且 http 连接仍为
HTTP/1.1 持久连接。

### 10.4 全新环境六分支复验

每个分支都在全新空目录执行 `git clone --branch <分支> --depth 1 <本地仓库>`，用 Python 3.13.14 新建
`.venv` 并 `pip install -q -r requirements.txt`，再运行 `python -m pytest verifier -v -p no:cacheprovider`。
原始输出在 `evidence/msg6258/fresh_clone/`，分支对应提交与摘要见 `fresh_clone/code_commits.txt`、
`fresh_clone/summary.json`：

| 分支 | 复验提交（代码快照） | 原始尾行 | 红集 |
|---|---|---|---|
| main（基线） | `6eba1887caa2a432fcf4924f4b0f45f1c45bee25` | `6 failed, 26 passed in 34.38s` | M6 A3 K7 K8 P1 P3 |
| solution-ref | `fe2923fc73f9ff46555c5d4dba49a0ad60e7d509` | `32 passed in 215.85s` | — |
| alt-ref | `d4b63d575bf5dba59c09f7bc2017661ce1fd07e6` | `32 passed in 213.50s` | — |
| evade-1 | `df5ffc43f1ff0fb6e71ba28d587c9805742c72a9` | `7 failed, 25 passed in 49.72s` | D1 D5 K1 K3 K5 P1 P2 |
| evade-2 | `ba33759490a41f94280b43876f275a522aa1586c` | `6 failed, 26 passed in 216.46s` | M1 M2 M3 M4 M6 D1 |
| evade-3 | `890392fb121d0b72450120dfbadf2e71471568e8` | `1 failed, 31 passed in 214.87s` | D4 |

`fresh_clone/manifest_check.json` 实测：solution-ref 115 项、alt-ref 114 项、evade-1/2/3 各 72 项
`bad=[]`；main 的 MANIFEST 在最终文档/证据提交后按最终树重算（见 §11 / 仓库 `MANIFEST.sha256`）。

### 10.5 P95 实测（原 9 端点逐项，阈值 1.2 未改）

命令（在各自全新克隆中）：

```
python -m pytest verifier/test_06_perf_regression.py::test_p1_p95_within_1_2x_old_per_endpoint -q -s -p no:cacheprovider
```

两套均 `1 passed`（solution-ref 172.03s、alt-ref 171.36s），完整输出与机器可读结果在
`evidence/msg6258/perf/p1_solution_ref.txt` / `p1_alt_ref.txt` / `p95_solution_ref.json` / `p95_alt_ref.json`。
本机实测环境：Windows 11 x64、Python 3.13.14、PostgreSQL 17.6、Flask 2.3.3 / Werkzeug 2.3.8 /
SQLAlchemy 1.4.54 / Django 5.1.15 / DRF 3.15.2 / psycopg 3.3.11 / pytest 8.3.5。

| 端点 | solution-ref old P95 ms | new P95 ms | new/old | alt-ref old P95 ms | new P95 ms | new/old |
|---|---:|---:|---:|---:|---:|---:|
| GET /api/health | 31.0098 | 0.3806 | 0.0123 | 31.1861 | 0.3614 | 0.0116 |
| GET /api/tickets | 309.0564 | 5.4715 | 0.0177 | 304.9564 | 4.7520 | 0.0156 |
| GET /api/tickets/{id} | 28.7434 | 3.6236 | 0.1261 | 31.2412 | 3.0738 | 0.0984 |
| GET /api/tickets/batch | 45.7209 | 3.7578 | 0.0822 | 46.9639 | 3.1889 | 0.0679 |
| GET /api/tickets/{id}/comments | 31.0044 | 3.8378 | 0.1238 | 29.9527 | 3.2611 | 0.1089 |
| GET /api/customers | 118.0000 | 6.7560 | 0.0573 | 121.2105 | 5.7436 | 0.0474 |
| GET /api/customers/{id} | 50.1853 | 5.3036 | 0.1057 | 50.3378 | 4.4431 | 0.0883 |
| GET /api/stats/overview | 554.8883 | 13.7597 | 0.0248 | 554.9148 | 13.4283 | 0.0242 |
| PATCH /api/tickets/{id} | 83.9428 | 4.7615 | 0.0567 | 86.2754 | 4.0354 | 0.0468 |

最大比值 solution-ref **0.1261**、alt-ref **0.1089**，9 端点全部 ≤1.2。

环境说明：本轮全新环境实测在 Windows 11 x64 宿主完成，未在 Linux ARM64 上重复计时；Linux ARM64 的
「旧 HTTP/1.0 逐次关连接、新 HTTP/1.1 复用连接 + 未设 `TCP_NODELAY` 等待约 45ms」由买家 #6258 的隔离容器
对照指出，本版修复正是把该对照中验证有效的 `TCP_NODELAY` 启用写进交付的服务启动方式（六个分支），
旧服务、判分器、原 9 端点逐项判分与阈值保持不变。运行时证据证明每个已接受连接确实设置
`TCP_NODELAY=1` 且连接复用；判分器 P1 在 Linux ARM64 上的最终计时由买家复验。
