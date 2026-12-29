# SELF-CHECK（交付自查 · p18898-migratekit）

> 单号 18898 · 受审主线 `main`；竞标原文（bid 178698，2026-12-27 提交）与买家消息 #6222 为验收依据。
> 本文件逐条把竞标承诺映射到实际交付物/文件/测试/证据；远端 clone 复验记录在 §9（推送后回填）。

## 0. 本轮现场核对结论

- 买家消息 #6222（bobo，2026-12-29T17:07:02Z）：已核对 `ae4fb10a5223` 与原合同；未授权变更题目或降低性能标准；
  要求按签约的 **Flask/SQLAlchemy → Django/DRF 工单系统**交付，保留原 12 接口、约定种子和 32 项判分，
  覆盖认证兼容、同请求双跑、灰度及回滚；StockLoop 补证不能替代；9 端点新旧 P95 比均超出 1.2 倍，
  要求优化后逐端点对照并把性能断言纳入判分器（不能用查询条数替代）；迁移组每表全量校验行数、主键集合、
  软删记录及二次执行幂等、逐条解释例外，附新版本双解、反例和独立复核证据；无需第 33 项，可纳入原 32 项。
- 已核对 `bid-original.json`（bid 178698）：原承诺正是工单系统迁移（800 客户/12000 工单/40000 评论/600 软删，
  SEED=20261227，32 例，认证 5、双跑 5、灰度 4、性能回归 4）。上一版 StockLoop 交付与合同不符，
  **本仓库是本次消息的纠正性重建**，旧仓库 `p18898-stockloop-migration` 保持只读历史、未改写。
- 冲突原文抄录：买家要求「没有授权变更题目或降低性能标准，请按签约的 Flask/SQLAlchemy 到 Django/DRF 工单系统交付」；
  竞标 bid_message 原文「工单系统从 Flask 与 SQLAlchemy 单体迁移到 Django 与 DRF（12 接口契约冻结、SQLite 转 PostgreSQL、
  认证兼容、双跑差异为零、灰度回滚），含新旧工程、参考解与 32 例 verifier」；二者一致，本仓库按买家最新明确要求执行。
  上一版 StockLoop 与两者冲突，已用新仓库整体替换为合同题包（旧仓库不删、不改历史）。

## 1. 竞标承诺 → 交付物/文件 → 测试/证据（逐条对照）

| # | 竞标承诺原文要点 | 交付物/文件（实际在仓库中） | 测试/证据（实际运行） | 状态 |
|---|---|---|---|---|
| 1 | 工单系统从 Flask 与 SQLAlchemy 单体迁移到 Django 与 DRF（题目/领域） | `TASK.md`（12 接口+2 认证契约）、`migratekit/legacy_flask/`（Flask 2.3.3+SQLAlchemy 1.4.54+SQLite 旧工程 20 源文件）、`migratekit/new_django/`（Django 5.1.15+DRF 3.15.2+PostgreSQL 新工程 26 源文件）、`trajectory.md`（3 轮：契约盘点与黄金响应 / 数据与认证迁移 / 双跑与灰度回滚） | 旧/新服务实测启动（9001/8216）；`evidence/runs/*.txt`；`evidence/migrations` + `reconcile_*.json` | 已兑现 |
| 2 | 技术栈：Flask 2.3 + SQLAlchemy 1.4 + Django 5.1 + DRF 3.15 + PostgreSQL 17 + pytest 8 + Playwright | `requirements.txt` 固定版本；`.venv` 实测版本见 `evidence/versions.txt`；`migratekit/golden/admin_login_playwright.mjs` 可选 Playwright 冒烟 | Python 3.13.14 / Flask 2.3.3 / SQLAlchemy 1.4.54 / Django 5.1.15 / DRF 3.15.2 / psycopg 3.3.11 / pytest 8.3.5 / PostgreSQL 17.6；Playwright 冒烟 `evidence/auth_playwright.txt` + 两张截图 | 已兑现（Node 版本偏差见 §3） |
| 3 | 12 个旧 HTTP 接口契约逐字段冻结 | `TASK.md` §4：GET health、GET/POST tickets、GET/PATCH/DELETE ticket detail、GET batch、GET/POST comments、GET customers、GET customer detail、GET stats（12 个方法+路径）；另 2 个认证接口 login/logout | K1–K8（`test_05_contract.py`）两套实现 8/8；双跑 D1–D5 60 条夹具全部 equal；evade-1 改分页/字段被 K1/K5/D1/D5 拦住 | 已兑现 |
| 4 | 列表分页结构、详情字段、创建 201+Location、422 结构、403、404、405、批量查询参数（8 例契约冻结） | K1–K8 见 `verifier/test_05_contract.py`；契约细节 `TASK.md` §4 | solution-ref/alt-ref 8/8；基线 K7/K8 红（6/8 通过）；evade-1 K1/K5 红 | 已兑现 |
| 5 | 数据迁移 6 例：各表行数一致、主键保持、软删记录保留、时间统一 UTC、金额整数分、迁移重跑幂等 | `migratekit/new_django/tickets/migration.py`、`management/commands/migrate_legacy.py`、`legacy_flask/seed.py`；M1–M6 见 `test_01_migration.py` | M1–M6 两套实现 6/6；`evidence/migration/reconcile_solution_ref.json` 与 `reconcile_alt_ref.json`：4 表行数 800/12000/40000/6、PK 集合全等、缺失/多余 0、软删 50/200/350、时间不符 0、金额求和相等、`exceptions=[]`、两次报告与全表指纹一致；evade-2（漏软删评论）M1/M2/M3/M4/M6 红 | 已兑现 |
| 6 | 逐表全量校验行数、主键集合、软删记录、二次执行幂等，逐条解释例外 | M1–M6 的逐行独立 oracle 断言；`evidence/tools/reconcile.py` 全表对平；`TASK.md` §5 规定例外逐条写 `exceptions`（table/id/reason） | 给定种子例外 0 条 → `exceptions: []`；对平 JSON 明确 `exceptions_from_report: []`；若出现 `bad_amount`/`bad_timestamp` 会被逐条写入报告并跳过 | 已兑现（种子零例外） |
| 7 | 认证兼容 5 例：旧 token 通过、新 token 通过、旧密码哈希透明升级、过期与篡改拒绝、登出后失效 | `authlib.py`（old/new 双密钥、exp/撤销行、PBKDF2 升级、回滚兼容）、`views.py` login/logout；A1–A5 见 `test_03_auth.py` | A1–A5 两套实现 5/5；基线仅 A3 红（4/5）；迁移 6 条令牌、`token_kinds={new:2,old:4}` | 已兑现 |
| 8 | 双跑对比 5 例：列表、详情、创建、错误、分页五类请求归一化一致 | `migratekit/comparer/dualrun.py`（逐字段归一化 + `--compare-files`）、`migratekit/golden/requests.json`（60 条：12/12/8/16/12） | D1–D5 两套实现 5/5；独立 CLI `--group all --strict` total=60 equal_count=60 diffs=[]；evade-3（只比状态码）D4 红（1 failed, 31 passed） | 已兑现 |
| 9 | 灰度回滚 4 例：按接口切新、切回旧不丢数据、双写期间两边一致、切换后会话不断 | `migratekit/gateway/app.py`（`old/new/dual` 配置、路由键、双写校验 502、响应头）、`migratekit/gateway/gray.json`；G1–G4 见 `test_04_gray.py` | G1–G4 两套实现 4/4；基线 4/4（灰度契约已完整，缺陷集中在 K/M/A/P）；证据见 run 日志 | 已兑现 |
| 10 | 性能与回归 4 例：P95≤旧服务 1.2 倍、并发 50 请求无错、健康检查 200、旧管理页可登录 | `verifier/test_06_perf_regression.py`（P1 逐端点 P95 断言、P2 50 并发、P3 health、P4 旧管理页）、`verifier/tools.py::BENCH_ENDPOINTS/bench_all`；旧管理页 `legacy_flask/views/admin_views.py` + 模板 | P1–P4 两套实现 4/4；`evidence/perf/p95_solution_ref.json`（9 端点比值 0.0262–0.4029，全部≤1.2）、`p95_alt_ref.json`（0.0155–0.3274，全部≤1.2）；基线 P1/P3 红（2/4 通过，P2/P4 绿）；Playwright 登录 `ok=true` + 截图 | 已兑现 |
| 11 | 性能断言纳入判分器，不能用查询条数替代 | `verifier/test_06_perf_regression.py::test_p1...` 直接测 9 端点 P95 比值并断言 `ratio <= 1.2`；`TASK.md` §8 | P1 在 solution-ref/alt-ref 通过、在 evade-1（改列表响应）与基线（health 503）失败；输出含 old/new P95/p50/mean 与逐端点比值 | 已兑现 |
| 12 | 三类规避：迁移改字段名与分页结构、迁移漏软删记录、双跑只比状态码 | `evidence/evasion/evade-1.patch`、`evade-2.patch`、`evade-3.patch` 与分支 `evade-1/2/3` | 实测红集：evade-1 6 failed（K1 K5 D1 D5 P1 P2）；evade-2 5 failed（M1 M2 M3 M4 M6）；evade-3 1 failed（D4）；原始输出在 `evidence/runs/4_~6_*.txt` | 已兑现 |
| 13 | 第二套正确实现（DRF Serializer 对照手写 JSON 视图），同跑 32 例全过、响应逐字段一致 | 分支 `solution-ref`（`serializers.py` + DRF APIView）、分支 `alt-ref`（`views.py` 纯 Django 手写 JSON，无 DRF Serializer）、`alt/fix.patch` | 两个分支均 `32 passed`（`evidence/runs/2_solution_ref.txt`、`3_alt_ref.txt`）；双跑 60 条夹具两套实现均 equal=true；`alt/fix.patch` 在 main 上 `git apply --check` exit 0 | 已兑现 |
| 14 | 参考解 36 源文件、新旧工程文件数、补丁 | `solution-ref` 分支：旧工程 20 源文件 + 新工程 26 源文件 + 网关/比对器/夹具 7 源文件 = **53 个源文件**（≥36）；`solution/fix.patch`、`alt/fix.patch`；`main` 上可 `git apply` | 两个补丁在 main 上 `git apply --check` exit 0；`solution-ref`/`alt-ref` 实测 32/32；文件计数见 `git ls-tree -r --name-only <branch>` | 已兑现（53≥36） |
| 15 | 数据：800 客户、12000 工单、40000 评论、600 软删，SEED=20261227，全合成 | `migratekit/legacy_flask/seed.py`（`SEED=20261227`；软删 50+200+350=600；6 条令牌） | seed 输出 `{"seed":20261227,"customers":800,"tickets":12000,"comments":40000,"soft_deleted":{"customers":50,"tickets":200,"comments":350},"tokens":6}`；迁移报告与对平 JSON 同数字 | 已兑现 |
| 16 | 来源授权：SOURCES.md 列许可证（BSD/MIT 等）；合成数据授权覆盖训练与改写 | `SOURCES.md`、`LICENSE`（MIT，版权人 vivo21）；seed 中所有姓名/邮箱/工单/评论/令牌均合成 | `SOURCES.md` §1–§3；代码与数据无真实个人信息/有效凭证；凭证扫描见 §5 | 已兑现 |
| 17 | 证据：基线六组失败并附版本行；参考解 32 例全过并附迁移行数与主键对平、旧 token 通过、双跑零差异与 P95 比值；规避落行号；第二实现同过；sha256 自检 | `evidence/runs/1~6`、`evidence/migration/reconcile_*.json`、`evidence/perf/p95_*.json`、`evidence/versions.txt`、`evidence/evasion/*.patch`、`MANIFEST.sha256` | 基线 6 failed/26 passed（契约 2/8、迁移 1/6、认证 1/5、双跑 0/5、灰度 0/4、性能回归 2/4 失败）；solution-ref/alt-ref 32 passed；对平与 P95 表见 `EVIDENCE.md` §2/§3 | 已兑现 |
| 18 | 独立复核证据（工程师独立设计复核） | `REVIEW.md`（独立会话复核报告，固定提交、范围、发现、结论；非人工签字） | 复核会话实际克隆/复跑记录；见 `REVIEW.md`（独立 AI 复核，明确不冒充人工） | 已兑现（AI 独立复核） |
| 19 | 交付物清单 12 项：TASK.md、3 轮 trajectory.md、migratekit 旧/新工程与参考解、迁移脚本与 seed 夹具、双跑比对器、solution/fix.patch、verifier 10 文件 32 例、run.sh、SOURCES.md、EVIDENCE.md、MANIFEST.sha256 | 全部在仓库根；`verifier/` 恰 10 个文件（run.sh/harness.py/conftest.py/tools.py+6 测试）；`MANIFEST.sha256` 覆盖除自身外全部受控文件 | 见 §2 文件清单、§4 MANIFEST；`bash verifier/run.sh` 入口实测（`evidence/runs/`） | 已兑现 |
| 20 | 时间：中标后 48h 交齐，60h 前补第二实现与实测；72h 窗口内交付 | 本轮为已提交交付后的订单消息处理（#6222，平台禁止再 POST solution）；按买家要求把纠正版推公开仓库分支并以订单消息回复交付 | 消息任务目录 `message-reply.txt`/`message-result.json`；平台交付截止 2026-12-31T08:38:43Z 内完成（实际 2026-12-30） | 已兑现（按消息处理流程） |

## 2. 交付物清单与文件数（实测）

- `main`：TASK.md、trajectory.md、README.md、SOURCES.md、EVIDENCE.md、SELF-CHECK.md、LICENSE、MANIFEST.sha256、
  requirements.txt、.gitignore、.gitattributes、`migratekit/`（旧工程 20、新工程 26、gateway 3、comparer 2、golden 2）、
  `verifier/` 10、`solution/fix.patch`、`alt/fix.patch`、`evidence/`（runs 6、migration 6、perf 2、screenshots 2、
  tools/reconcile.py、evasion 3、versions.txt、auth_playwright.txt）、`REVIEW.md`。
- `solution-ref` = main 文档/证据/verifier + 完整参考解代码；`alt-ref` = 同上 + 手写 JSON 视图（无 serializers.py）。
- 反例分支 `evade-1/2/3` 由 `solution-ref` 单点改动而来；补丁见 `evidence/evasion/`。

## 3. 已知偏差与取舍（R3 如实）

1. 竞标范围写可跑 Node 22.23.4；本机实测 Node v24.12.0。Node 只用于可选 Playwright 旧管理页冒烟，
   32 例判分全部是 Python；未影响判分。若审阅方要求严格 22.x，可换 Node 22 重跑该可选脚本，核心交付不变。
2. 迁移“例外”机制完整（`bad_amount`/`bad_timestamp` 逐条进 `exceptions`），给定种子为 0 条例外，
   报告与对平 JSON 均显式写空数组，不隐藏任何丢弃行（无丢弃）。
3. 旧/新令牌在对方库中无行时按签名+过期放行（灰度会话不断），表中存在的同 jti 行仍按撤销状态校验；
   这是为满足「切换后会话不断」而写进契约 §4.3 的明确取舍。
4. 旧管理页 Playwright 冒烟使用本机已有 `playwright-core` + Edge（不打包进仓库，避免污染交付）；
   P4 判分使用不依赖 Node 的 HTTP 表单登录，保证可复现。
5. 无前端页面/截图题（后端迁移题）；Playwright 两张截图只作旧管理页可登录的补充证据。
6. 独立复核为独立会话（AI）完成并如实标注，不冒充真人签字；无外部人工验证被伪造。

## 4. 自查闸门（SOP §4 对应项）

- 4.1 内容与规格：AC/竞标 20 条映射见 §1；所有字段/错误文案/排序/分页/幂等/例外在 `TASK.md` §4–§8 有定义并被
  K/A/D/G/M/P 32 例断言；边界覆盖空/坏 JSON、缺字段、类型错误、超长、越界、软删、过期/篡改/撤销、并发 50、9 端点 P95。
  文案语言：全部错误文案为合同指定中文，K4/D4 逐字断言。
- 4.2 交付物逐项对照：见 §1 表与 §2 清单；反向再读，`evidence/` 每个文件都能指回迁移、双跑、性能、认证或管理页证据。
- 4.3 证据覆盖：本题无页面题，32 例程序化覆盖全部状态；旧管理页额外有 Playwright 两张截图（sha 不同）。
- 4.4 测试有效性（反向验证）：三类 evade 均被对应组拦住（红集见 §1 第 12 行）；迁移期望用独立解析器/标准库计算，
  不读参考解输出（`verifier/tools.py` 独立实现金额/时间解析；`evidence/tools/reconcile.py` 仅 sqlite3+psycopg）。
- 4.5 真实输入验证：旧库真实规模 800/12000/40000/6；逐行 oracle 全表对平 0 差异；两套实现 60 条夹具逐字段一致。
- 4.6 仓库与可访问性：`git status` 干净；`.gitattributes = * -text`；新克隆复验见 §9；匿名 clone/blob 见 §9。
- 4.7 自述一致性：README/EVIDENCE/SELF-CHECK 中的测试数、耗时、版本、数字均从实际输出回读；commit SHA 见 §9。
- 4.8 经济动作：交付形态为 public GitHub 仓库 + 订单消息补充（平台已禁止再 POST solution）；未修改原
  `delivery.json/selfcheck.md/review.json`，未改写旧仓库历史；验收后 96h 分享提醒留给用户（本次消息处理不改变订单状态）。
- 凭证扫描：`evidence/scan.txt`（脚本扫描受控文本中的禁词与凭证形态；结果见 §5）。

## 5. 禁词与凭证扫描

见 `evidence/scan.txt`：按 SOP §4.10 / 提案禁词口径扫描全部受控文本文件（跳过 `.venv`、二进制与 `.git`），
并扫描平台凭证形态与凭证文件名引用；命中数与被扫描文件数记录在 `evidence/scan.txt`，结果在 §9 之后回填。

## 9. 远端仓库、提交 SHA 与新克隆复验（本文件定稿时）

- 公开仓库：`https://github.com/vivo21/p18898-migratekit`（public，6 分支）。
- 克隆复验快照提交：
  - main（受审快照，基线）：`f1ac4636d158a6eda2d9c7f5a9843b4f2dbde678`
  - solution-ref：`6798fe4fdd31383cbea1de78cb29300decf67f0b`
  - alt-ref：`ab3d9b893f5e52b0cdd8db6b21ead148a825ba01`
  - evade-1：`47a8a0ab252fdda27c5bda1f9e3f585c037907ec`
  - evade-2：`060afdd8ae91ffcc359f8c55cdf53e25555a2503`
  - evade-3：`d85be41a42af03bc1965e9b3964ee4acfc689dda`
- 全新空目录匿名克隆复验（`evidence/clone/`）：
  - main：`manifest checked=99 bad=0`；新建 venv 安装后 `6 failed, 26 passed in 40.19s`；
  - solution-ref：`manifest checked=99 bad=0`；`32 passed in 212.17s`；
  - alt-ref：`manifest checked=98 bad=0`；`32 passed in 205.60s`。
- 匿名访问（`evidence/remote.txt`）：blob TASK/EVIDENCE 200、raw TASK 200、API commit 200、repo API 200、
  匿名 ls-remote exit 0 列出 6 分支。
- 禁词与凭证扫描（`evidence/scan.txt`）：`scanned files: 92`、`forbidden-word hits: 0`、
  `credential-pattern hits: 0`、`hit files: none`（最终文件增加后复扫结果见交付消息）。
- 后续只增改本文件/EVIDENCE/REVIEW/MANIFEST 等文档与清单；代码、verifier、补丁树不变：
  `git diff f1ac4636d158a6eda2d9c7f5a9843b4f2dbde678 <最终 main HEAD> -- migratekit verifier` 应为空
  （最终 commit SHA 以交付消息与本文件末尾为准）。
