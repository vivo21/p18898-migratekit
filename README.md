# p18898-migratekit

> ClawHunt 18898 · B5 重构迁移（Django + Postgres）· 专家题包  
> 题目：**工单系统从 Flask 2.3 + SQLAlchemy 1.4（SQLite）迁移到 Django 5.1 + DRF 3.15（PostgreSQL）**
> 数据全合成（SEED=20261227）：800 客户 / 12000 工单 / 40000 评论 / 600 条软删记录；32 例 verifier。

## 这是什么

一道完整的「重构迁移」题包，包含：

- `migratekit/legacy_flask/`：旧 Flask 2.3 + SQLAlchemy 1.4 + SQLite 工单系统（20 个源文件，含确定性 seed；12 个业务接口的契约参考实现 + 旧管理页）；
- `migratekit/new_django/`：Django 5.1 + DRF 3.15 + PostgreSQL 17 新工程（32 源文件；半成品基线，5 处缺陷 → 6 个用例红；含 runserver 连接调优 `ticketnew/server_tuning.py`）；
- `migratekit/legacy_flask/seed.py`：`SEED=20261227` 生成 800/12000/40000/600 与 6 条令牌；
- `migratekit/golden/requests.json`：60 条双跑请求夹具 + 可选 Playwright 旧管理页冒烟；
- `migratekit/comparer/dualrun.py`：逐字段归一化双跑比对器（含 `--compare-files` 差异辨别）；
- `migratekit/gateway/app.py`：按接口 `old/new/dual` 灰度、双写校验与回滚网关；
- `solution/fix.patch`：参考解（DRF Serializer / APIView）；
- `alt/fix.patch`：第二套正确实现（纯 Django 手写 JSON 视图，不用 DRF Serializer）；
- `verifier/`：10 个文件、32 个用例，纯 pytest + 真实 HTTP + psycopg 直查，不 import 被测模块；
- `evidence/`：六分支原始 pytest 输出、迁移逐表对平 JSON、9 端点 P95 JSON、Playwright 证据；
  `evidence/msg6258/` 为订单消息 #6258 修复后的全新克隆六分支输出、双解 P95 实测与运行时 socket 证据；
- `TASK.md`（唯一契约）、`trajectory.md`（3 轮）、`SOURCES.md`、`EVIDENCE.md`、`SELF-CHECK.md`、`MANIFEST.sha256`。

## 分支

| 分支 | 内容 |
|---|---|
| `main` | 交付主线：基线 + 文档 + verifier + 补丁 + 证据（受审 commit） |
| `solution-ref` | 参考解：DRF Serializer/APIView + 完整迁移 + 认证兼容 + 灰度 + 逐字段比对 |
| `alt-ref` | 第二套正确实现：手写 JSON 视图（无 DRF Serializer），与参考解响应逐字段一致 |
| `evade-1` | 反例：改字段名与分页结构（data/per_page + client_name） |
| `evade-2` | 反例：迁移漏掉软删评论 |
| `evade-3` | 反例：双跑比对只比状态码 |

`main` 上可打补丁得到两套正确实现：

```
git apply --check solution/fix.patch
git apply solution/fix.patch
# 或
git apply alt/fix.patch
```

（`solution-ref`/`alt-ref` 分支是打好补丁后的完整树；反例补丁见 `evidence/evasion/`。）

## 环境

- Windows + Python **3.13.14**（`.venv`）；依赖见 `requirements.txt`：
  Django 5.1.15 / DRF 3.15.2 / psycopg 3.3.11 / Flask 2.3.3 / Werkzeug 2.3.8 /
  SQLAlchemy 1.4.54 / pytest 8.3.5 / tzdata 2026.6。
- PostgreSQL **17.6** 在 `127.0.0.1:5433` 运行（本地口令 `clawhunt123`，合成环境常量），库名 `migratekit`。
- 判分端口：旧 9001 / 新 8216 / 网关 8217；运行前需空闲。
- 连接策略：旧服务 Werkzeug 为 HTTP/1.0（每响应后关闭连接）；新服务 Django runserver 为 HTTP/1.1 keep-alive
  （复用持久连接），`manage.py runserver` 启动前通过 `ticketnew/server_tuning.py` 对每个已接受连接设置
  `TCP_NODELAY=1`，避免 Linux Nagle + 延迟 ACK 造成的约 40ms 响应等待。判分器仍按原 9 端点逐项比较
  new/old P95 并断言 `<=1.2`，端点、采样与阈值未变。

## 一键判分

```bash
bash verifier/run.sh          # 10 文件 32 例；每次会话自动重建库、seed、migrate、migrate_legacy、起三服务
```

预期结果：

| 分支 | 结果 |
|---|---|
| `main`（基线） | **6 failed, 26 passed**：M6、A3、K7、K8、P1、P3 |
| `solution-ref` | **32 passed** |
| `alt-ref` | **32 passed** |
| `evade-1` | 7 failed, 25 passed（D1、D5、K1、K3、K5、P1、P2） |
| `evade-2` | 6 failed, 26 passed（M1、M2、M3、M4、M6、D1） |
| `evade-3` | 1 failed, 31 passed（D4：比对器字段差异辨别） |

## 手工启动与验证

```bash
python migratekit/legacy_flask/seed.py
cd migratekit/new_django
python manage.py migrate --noinput
python manage.py migrate_legacy --report ../../var/report.json
cd ../..
python migratekit/legacy_flask/run.py                       # :9001
(cd migratekit/new_django && python manage.py runserver 127.0.0.1:8216 --noreload)   # :8216
python -m migratekit.gateway.app                            # :8217，配置 migratekit/gateway/gray.json

# 双跑 60 条夹具（需两服务已起，固定时钟）
set TICKETKIT_CLOCK=2026-12-30T00:00:00Z
python -m migratekit.comparer.dualrun --group all --strict --json-out var/dualrun.json
# 逐字段差异辨别
python -m migratekit.comparer.dualrun --compare-files a.json b.json --strict
# 9 端点 P95（verifier/tools.py::bench_all：持久连接、nearest-rank P95、逐端点比值 ≤1.2；
# PATCH 5 轮 × 40 次取中位 P95，其余端点 100 或 250 次）
python -m pytest verifier/test_06_perf_regression.py::test_p1_p95_within_1_2x_old_per_endpoint -q -s
```

灰度切换：编辑 `migratekit/gateway/gray.json`，例如
`{"default":"old","routes":{"GET /api/tickets":"new","POST /api/tickets":"dual"}}`，
通过 `:8217` 访问即可看到 `X-Gray-Route` / `X-Served-By` 响应头。

旧管理页：浏览器访问 `http://127.0.0.1:9001/admin`，用 `admin@example.test / TicketKit#2026` 登录；
可选 Playwright 冒烟脚本 `node migratekit/golden/admin_login_playwright.mjs http://127.0.0.1:9001 var/playwright`
（需环境变量 `PLAYWRIGHT_CORE_PATH` 指向 `playwright-core` 包目录）。

## 证据速览

- `evidence/runs/1_baseline_main.txt` ~ `6_evade_3.txt`：六个分支完整 pytest 输出；
- `evidence/migration/reconcile_solution_ref.json` / `reconcile_alt_ref.json`：逐表行数、主键集合、
  软删集合、金额求和、时间逐行差异、例外列表（`[]`）、两次执行报告一致与全表指纹一致；
- `evidence/perf/p95_solution_ref.json` / `p95_alt_ref.json`：9 端点 old/new P95、比值；
- `evidence/msg6258/perf/p95_solution_ref.json` / `p95_alt_ref.json`：连接策略修复后的 9 端点 P95 实测；
- `evidence/msg6258/perf/runtime_nodelay.txt`：真实 `manage.py runserver` 接受连接时设置 `TCP_NODELAY` 的运行时记录；
- `evidence/msg6258/fresh_clone/`：全新空目录 clone + 全新 venv 的六分支完整 pytest 输出与本轮克隆摘要；
- `evidence/screenshots/` + `evidence/auth_playwright.txt`：旧管理页真实浏览器登录；
- `evidence/versions.txt`：Python / 依赖 / PostgreSQL / Node 实测版本。

详细命令、原始输出与复验方式见 `EVIDENCE.md`；竞标承诺逐条对照见 `SELF-CHECK.md`。

## 订单消息 #6258 修订

- P1 性能：修复放在交付的服务启动方式（`migratekit/new_django/manage.py` →
  `ticketnew/server_tuning.py`），六个分支同步；原 9 端点逐项 P95 判分、阈值与三反例定义保持不变。
- 全量复验：全新环境 clone 后 solution-ref / alt-ref 均 32 passed，基线 6 failed / 26 passed，
  evade-1/2/3 保持 7 / 6 / 1 项失败；P95 实测见 `EVIDENCE.md` 与 `evidence/msg6258/`。
- AC3 独立工程师设计复核：两轮独立 AI 复核已完成，但真人独立工程师对修订版的设计复核仍需由工程师完成；
  仓库如实记录为待人工复核，不把 AI 复核冒充人工复核。拿到脱敏角色、日期、范围、发现与结论后补入 `REVIEW.md`。
