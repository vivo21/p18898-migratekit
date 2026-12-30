# SELF-CHECK（交付自查 · p18898-migratekit）

> 单号 18898；竞标原文（bid 178698，2026-12-27 提交）与买家消息 #6222 为验收依据。
> 本文件逐条把竞标承诺映射到实际交付物/文件/测试/证据，并记录独立复核第 1 轮 fail → 修复 → 第 2 轮复审。
> 最终提交 SHA、克隆复验与复审结论见 §8/§9（定稿时回填）。

## 0. 现场核对与冲突处理

- 买家 #6222（bobo，2026-12-29T17:07:02Z）要求：按签约的 **Flask/SQLAlchemy → Django/DRF 工单系统**交付，
  保留原 12 接口、约定种子、32 项判分，覆盖认证兼容、同请求双跑、灰度及回滚；StockLoop 补证不能替代；
  9 端点新旧 P95 比须优化到 ≤1.2 并逐端点对照、性能断言纳入判分器（不能用查询条数替代）；
  迁移每表全量校验行数、主键集合、软删记录、二次执行幂等、逐条解释例外；附新版本双解、反例、独立复核证据；
  无需第 33 项（纳入原 32 项）。买家明确“未授权变更题目或降低性能标准”，未启动正式返工。
- 已读 `CLAWHUNT-SOP.md`、原任务 `delivery.json/selfcheck.md/review.json/problem.json`、完整消息线程
  （#6183/#6220/#6222）、`bid-original.json`。原 StockLoop 交付（Django+SQLite→Django+PostgreSQL 库存预留，
  30 例，SEED=20261220）与合同冲突；按买家最新明确要求，本轮以新仓库
  `https://github.com/vivo21/p18898-migratekit` 整体重建合同题包。旧仓库
  `p18898-stockloop-migration` 保持只读历史（main 仍 `ae4fb10a5223...`），原任务三文件未改。

## 1. 竞标承诺 → 交付物/文件 → 测试/证据（逐条对照，最终状态）

| # | 竞标承诺原文要点 | 实际交付物/文件 | 测试/证据（实际运行） | 状态 |
|---|---|---|---|---|
| 1 | 工单系统从 Flask 与 SQLAlchemy 单体迁移到 Django 与 DRF | `TASK.md`；`migratekit/legacy_flask/`（Flask 2.3.3+SQLAlchemy 1.4.54+SQLite，20 源文件）；`migratekit/new_django/`（Django 5.1.15+DRF 3.15.2+PostgreSQL，**32 源文件**，含 `ticketnew/server_tuning.py`）；`trajectory.md`（3 轮） | 旧 9001/新 8216 实测；`evidence/runs/1~6_*.txt`；#6258 全新环境输出 `evidence/msg6258/fresh_clone/` | 已兑现 |
| 2 | 技术栈/版本：Flask 2.3+SQLAlchemy 1.4+Django 5.1+DRF 3.15+PostgreSQL 17+pytest 8+Playwright | `requirements.txt` 固定版本；`evidence/versions.txt`；`migratekit/golden/admin_login_playwright.mjs` | Python 3.13.14、Flask 2.3.3、Werkzeug 2.3.8、SQLAlchemy 1.4.54、Django 5.1.15、DRF 3.15.2、psycopg 3.3.11、pytest 8.3.5、PostgreSQL 17.6、**Node 22.23.4**（官方 win-x64 二进制）；Playwright 冒烟 `evidence/auth_playwright.txt` + 2 图 | 已兑现 |
| 3 | 12 个旧 HTTP 接口契约逐字段冻结 | `TASK.md` §4（12 个业务接口 + 2 认证接口，字段/状态码/错误结构/分页/排序/权限逐条） | K1–K8 两套实现 8/8；双跑 D1–D5 60 条夹具逐字段 equal | 已兑现 |
| 4 | 契约 8 例：分页结构、详情字段、201+Location、422 结构、403、404、405、批量查询参数 | `verifier/test_05_contract.py` | solution-ref/alt-ref 8/8；基线 6/8（K7、K8 红）；K3 另含 PATCH/DELETE 成功路径，K4/K8 含伪数字 422 | 已兑现 |
| 5 | 数据迁移 6 例：各表行数、主键保持、软删保留、时间 UTC、金额整数分、迁移重跑幂等 | `tickets/migration.py`、`migrate_legacy`、`seed.py`；`test_01_migration.py` | 两套实现 6/6；`reconcile_solution-ref.json`/`reconcile_alt-ref.json`：800/12000/40000/6 行、PK 全等、缺失/多余 0、软删 50/200/350、时间不符 0、金额求和相等、例外 `[]`、两次报告与全表指纹一致；evade-2 被 M1/M2/M3/M4/M6 拦住 | 已兑现 |
| 6 | 逐表全量校验行数、主键集合、软删记录、二次执行幂等，逐条解释例外 | M1–M6 独立 oracle 逐行断言；M6 新增坏父行级联例外子用例；`evidence/tools/reconcile.py`；`TASK.md` §5 原因表（`bad_amount`/`bad_timestamp`/`missing_parent_*`） | 给定种子例外 0 条 → `exceptions: []`；坏父行探测 `exception_cascade_solution-ref.json`：rc=0、111 条例外逐条列明（客户 1、工单 15、评论 94、令牌 1），每表 `source=imported+exceptions`；venv 内两套实现 M6 通过 | 已兑现（第 1 轮 high 已修） |
| 7 | 认证兼容 5 例：旧 token、新 token、旧哈希透明升级、过期/篡改拒绝、登出失效 | `authlib.py`、`password.py`、`legacy_flask/auth.py`、`views.py` login/logout；`test_03_auth.py` | A1–A5 两套实现 5/5；基线仅 A3 红（4/5）；A5 覆盖 4 种跨服务登出组合（共享撤销表 `var/revoked_jti.txt`），任一端登出两端均 401；6 条迁移令牌 `{old:4,new:2}` | 已兑现（第 1 轮 high 已修） |
| 8 | 双跑对比 5 例（列表/详情/创建/错误/分页）归一化一致 | `migratekit/comparer/dualrun.py`（逐字段 + `--compare-files`）；`migratekit/golden/requests.json` 60 条（12/12/8/16/12，含 stats/customers/comments/PATCH/DELETE） | D1–D5 两套实现 5/5；CLI `--group all --strict` total=60 equal_count=60 diffs=[]；evade-3（只比状态码）恰 D4 红 | 已兑现 |
| 9 | 灰度回滚 4 例：按接口切新、切回旧不丢数据、双写期间两边一致、切换后会话不断 | `migratekit/gateway/app.py`（old/new/dual、双写校验 502、X-Gray-Route/X-Served-By）；`test_04_gray.py` | G1–G4 两套实现 4/4；基线 4/4；G2 切回旧仍见 id=12007 金额 4321；G3 双写评论 id=40001 两侧一致；G4 双向会话不断；502 的 `X-Served-By` 收口为 old|new | 已兑现 |
| 10 | 性能与回归 4 例：P95≤旧服务 1.2 倍、50 并发无错、健康检查 200、旧管理页可登录 | `test_06_perf_regression.py`、`verifier/tools.py` 9 端点基准；旧管理页 `admin_views.py`+模板 | P1–P4 两套实现 4/4；solution-ref 9 端点 new/old=0.0139–0.2142、alt-ref=0.0100–0.2503（全部≤1.2）；基线恰 P1/P3 红（2/4 通过）；Playwright `ok=true` + 2 图；50 并发 200 全过 | 已兑现 |
| 11 | 性能断言纳入判分器，不能用查询条数替代 | `test_06_perf_regression.py::test_p1_p95_within_1_2x_old_per_endpoint` 直接断言 9 端点 `new/old≤1.2`；`TASK.md` §8 | P1 通过于 solution-ref/alt-ref；输出含 old/new p50/p95/mean/min/max、PATCH 5 轮 P95 与逐端点比值；基线/evade-1 在 P1 失败 | 已兑现 |
| 12 | 三类规避：改字段名与分页结构、漏软删记录、只比状态码 | `evidence/evasion/evade-{1,2,3}.patch` 与分支 `evade-1/2/3` | 最终实测：evade-1 7 failed（D1 D5 K1 K3 K5 P1 P2）；evade-2 6 failed（M1 M2 M3 M4 M6 D1）；evade-3 1 failed（D4）；原始输出 `evidence/runs/4~6_*.txt` | 已兑现 |
| 13 | 第二套正确实现（DRF Serializer 对照手写 JSON 视图），同跑 32 例全过且响应逐字段一致 | 分支 `solution-ref`（`serializers.py`+DRF APIView，32 源文件）、`alt-ref`（纯 Django 手写 JSON 视图，无 `serializers.py`，31 源文件）、`alt/fix.patch` | #6258 全新环境两分支均 `32 passed`（215.85s / 213.50s）；60 条双跑夹具两套均 equal=true；`alt/fix.patch` 在 main `git apply --check` exit 0 | 已兑现 |
| 14 | 参考解 36 源文件、新旧工程文件数、补丁 | `solution-ref` 分支：旧工程 20 + 新工程 32 + 网关/比对器/夹具 7 = **59 源文件**（≥36）；`solution/fix.patch`、`alt/fix.patch` | 两补丁在 main `git apply --check` exit 0；两分支实测 32/32；文件计数用 `git ls-tree` 核对 | 已兑现 |
| 15 | 数据：800 客户/12000 工单/40000 评论/600 软删，SEED=20261227，全合成 | `migratekit/legacy_flask/seed.py`（软删 50+200+350=600；6 令牌） | seed 输出 `{"seed":20261227,...,"soft_deleted":{"customers":50,"tickets":200,"comments":350},"tokens":6}`；迁移报告/对平 JSON 同数字 | 已兑现 |
| 16 | 来源授权：SOURCES.md 列许可证（BSD/MIT）；数据授权覆盖训练与改写 | `SOURCES.md`、`LICENSE`（MIT，vivo21） | 依赖许可证表；`evidence/versions.txt`；代码/数据无真实个人信息、无有效凭证 | 已兑现 |
| 17 | 证据：基线六组失败、参考解 32 例、迁移对平、旧 token、双跑零差异、P95 比值、规避、第二实现、sha256 自检 | `evidence/runs/1~6`、`evidence/migration/*`（含 exception_cascade）、`evidence/perf/*`、`evidence/clone/*`、`evidence/review/*`、`MANIFEST.sha256` | 基线 6 failed/26 passed（契约 2/8、迁移 1/6、认证 1/5、双跑 0/5、灰度 0/4、性能回归 2/4 失败）；solution-ref/alt-ref 32 passed；六分支输出与本文件一致；MANIFEST 全通过（计数见 §9） | 已兑现 |
| 18 | 独立复核证据 | `REVIEW.md` + `evidence/review/REVIEW-round1.md`、`review-round1.json`、`REVIEW-round2.md`、`review-round2.json`（独立 AI 会话，非人工签字） | 第 1 轮：独立复跑 main `6 failed, 26 passed in 37.98s`、solution-ref `32 passed in 199.72s`、alt-ref `32 passed in 215.20s`、P1 重跑 `1 passed in 175.53s`、自建 10 组 105 检查 → 判 **fail**（2 high/2 medium/4 low）；本轮逐条修复并原 32 例内补强；第 2 轮复审结论见 `REVIEW.md`（第 1 轮 fail 报告保留在仓库，不删历史） | 已兑现（第 1 轮 fail → 修复 → 第 2 轮 **pass**） |
| 19 | 交付物 12 项：TASK.md、3 轮 trajectory.md、migratekit 旧/新工程与参考解、迁移脚本与 seed 夹具、双跑比对器、solution/fix.patch、verifier 10 文件 32 例、run.sh、SOURCES.md、EVIDENCE.md、MANIFEST.sha256 | 全部在仓库根与 `verifier/`（恰 10 文件）；补丁与证据齐全；新增 `evidence/review/` 但未增加 verifier 用例数（仍 32 例/10 文件） | `evidence/runs/`、`git ls-tree`、MANIFEST | 已兑现 |
| 20 | 时间与流程：48h/60h/72h；本次为已提交交付后的订单消息处理 | 本轮按买家消息纠正交付；平台已禁止再 POST solution，改为公开仓库新 commit/分支 + 订单消息回复 | message-reply.txt（工作台代发）；未改订单状态；未动原任务 delivery/selfcheck/review | 已兑现（按消息处理） |

## 2. 文件与规模（实测）

- `main`：TASK.md、trajectory.md、README.md、SOURCES.md、EVIDENCE.md、SELF-CHECK.md、LICENSE、MANIFEST.sha256、
  requirements.txt、.gitignore、.gitattributes、`migratekit/`（旧工程 20、新工程 32、gateway 3、comparer 2、golden 2）、
  `verifier/` 10、`solution/fix.patch`、`alt/fix.patch`、`evidence/`（runs 6、migration 7、perf 2、screenshots 2、
  tools/reconcile.py、evasion 3、clone 3、review 4、versions.txt、auth_playwright.txt、remote.txt、scan.txt）、`REVIEW.md`。
- `solution-ref` = main 文档/证据/verifier + 完整参考解（新工程 32 源文件；总 59 源文件）；
  `alt-ref` = 同上 + 手写 JSON 视图（无 serializers.py；新工程 31 源文件）。
- 反例分支 `evade-1/2/3` 由 `solution-ref` 单点改动而来；补丁见 `evidence/evasion/`。

## 3. 第 1 轮复核缺陷的修复清单（与 EVIDENCE §8 一致）

1. high 迁移父行坏数据级联导致外键崩溃 → 子行逐条 `missing_parent_*` 跳过、迁移 rc=0、报告完整；
2. high 跨服务登出后令牌仍可访问 → 两端共享撤销表，任一端登出两端 401（A5 四种组合）；
3. medium 32 例/60 夹具漏 D1/D2 与 DELETE 成功路径 → A5/M6/K3/K4/K8 强化、60 夹具扩展路由（仍 60 条、32 例）；
4. medium `REVIEW.md` 缺失却预称已兑现 → 本轮写入两轮复核记录，SELF-CHECK 如实写 fail→修复→复审；
5. low Unicode 伪数字参数 500 → ASCII 数字校验，K4/K8 断言 422；
6. low 502 `X-Served-By=dual` 超出枚举 → 改为 `new`；
7. low MANIFEST/快照 SHA/scan 计数陈旧 → 定稿重算回填（§9）；
8. low 新工程源文件 26<30、Node v24≠22.23.4 → 新工程当时增至 31 源文件（alt 30），#6258 新增 `server_tuning.py` 后为 32（alt 31）；Node 22.23.4 官方二进制重跑 Playwright。

## 4. 自查闸门（SOP §4 对应项）

- 4.1 内容与规格：竞标/AC 映射见 §1；字段/错误文案/排序/分页/幂等/例外/令牌/灰度在 `TASK.md` §4–§8 有定义并被 32 例断言；
  边界覆盖空/坏 JSON、缺字段、类型错误、超长/越界、伪数字、软删、过期/篡改/撤销、跨服务登出、并发 50、9 端点 P95、
  坏父行级联例外。中文错误文案逐字断言。
- 4.2 交付物逐项对照：§1 与 §2；反向再读，证据目录每个文件都能指回迁移、认证、双跑、灰度、性能或旧管理页。
- 4.3 证据覆盖：后端题无页面题，32 例程序化覆盖全部状态；旧管理页额外有 Node 22.23.4 + Playwright 两张截图（sha 不同）。
- 4.4 测试有效性（反向验证）：三类 evade 均被对应组拦住；第 1 轮两类 high 缺陷的回归已被 M6 级联子用例、A5 跨服务登出断言覆盖；
  迁移期望由独立解析器/标准库计算，不读参考解输出（`verifier/tools.py`、`evidence/tools/reconcile.py` 仅 sqlite3/psycopg）。
- 4.5 真实输入验证：旧库真实规模 800/12000/40000/6；逐行 oracle 全表对平 0 差异；两套实现 60 条夹具逐字段一致；
  坏父行探测 111 条例外逐条可核对。
- 4.6 仓库与可访问性：`git status` 干净；`.gitattributes = * -text`；新克隆复验与匿名访问见 §9。
- 4.7 自述一致性：README/EVIDENCE/SELF-CHECK 的测试数、耗时、版本、数字均从最终实际输出回读；最终 SHA 见 §9。
- 4.8 经济动作：交付形态为 public GitHub 仓库 + 订单消息补充（平台已禁止再 POST solution）；未修改原
  `delivery.json/selfcheck.md/review.json`，未改写旧仓库历史；验收后 96h 分享提醒留给用户。
- 凭证扫描：`evidence/scan.txt`（按 SOP 禁词/凭证口径，结果见 §9）。

## 5-8. 分项证据索引

- 六分支输出：`evidence/runs/1_baseline_main.txt`~`6_evade_3.txt`；
- 迁移：`evidence/migration/reconcile_solution-ref.json`、`reconcile_alt-ref.json`、`exception_cascade_solution-ref.json`；
- 性能：`evidence/perf/p95_solution_ref.json`、`p95_alt_ref.json`；
- 双跑：D1–D5 原始输出在 runs 日志；`evidence/evasion/*.patch`；
- 管理页：`evidence/auth_playwright.txt`、`evidence/screenshots/`；
- 复核：`evidence/review/` 与 `REVIEW.md`；
- 版本：`evidence/versions.txt`；匿名访问：`evidence/remote.txt`；克隆：`evidence/clone/`。

## 9. 最终提交、远端、克隆、MANIFEST 与复核（修复版定稿）

- 公开仓库：`https://github.com/vivo21/p18898-migratekit`（public，6 分支；默认 main）。
- 修复版克隆复验快照：
  - main（基线）：`95a4d2d503047a0cddea71332aae1b2f839578a6`
  - solution-ref：`8a6996e6aab1d1f4eea890a545d34d8fa8c452cf`
  - alt-ref：`8901e3d5d10a641110b5be19748536f317d98a5e`
  - evade-1：`498ed4a71c9abd810ba5bf37044a876d1cf2656c`
  - evade-2：`11c728afea0221704281ea6f7c4f551a66698e84`
  - evade-3：`be10ff459d19539041e503f5b01d7c82f358849a`
- 全新空目录匿名克隆复验（`evidence/clone/`）：
  - main：`manifest checked=111 bad=0`；新建 venv 安装后 `6 failed, 26 passed in 35.41s`；
  - solution-ref：`manifest checked=111 bad=0`；`32 passed in 252.43s`；
  - alt-ref：`manifest checked=110 bad=0`；`32 passed in 273.85s`。
- 匿名访问（`evidence/remote.txt`）：blob TASK/EVIDENCE 200、raw TASK 200、匿名 ls-remote exit 0 列出 6 分支；
  匿名 GitHub REST API 本次因共享出口限流返回 403（外部限流，非仓库不可访问）。
- 禁词与凭证扫描（`evidence/scan.txt`）：最终复扫 `forbidden-word hits: 0`、`credential-pattern hits: 0`、
  `hit files: none`（被扫描文件数见文件首行）。
- 第 1 轮独立复核（修复前）判 fail、8 项缺陷；本文件 §3 / `EVIDENCE.md` §8 已逐条修复并被最终 32 例与实际输出覆盖；
  第 1 轮 fail 报告保留在仓库，不删历史。
- 第 2 轮独立复核（同一独立 AI 会话对修复后提交复审）结论：**pass**。实际复跑：main @ `c04d59f`
  `6 failed, 26 passed in 45.48s`（M6 A3 K7 K8 P1 P3）；solution-ref @ `c8c97a9` `32 passed in 282.56s`；
  alt-ref @ `90f905c` `32 passed in 251.79s`；evade-1 `7 failed, 25 passed in 66.65s`（D1 D5 K1 K3 K5 P1 P2）；
  evade-2 `6 failed, 26 passed in 255.31s`（M1 M2 M3 M4 M6 D1）；evade-3 `1 failed, 31 passed in 215.08s`（D4）。
  P1 两套各重跑通过（最大比值 0.1694 / 0.1608）；60 夹具 `--group all --strict` 两套与跨实现均 60/60、0 diff；
  自建 C1–C10 两套均 10/10 组、115/115 检查通过；坏 ticket 12000 / 坏 customer 3 / 坏 customer 11 三个场景
  迁移均 rc=0、例外汇总与 `source=imported+exceptions` 成立、二次重跑报告/指纹一致；MANIFEST
  main 111/111、solution-ref 111/111、alt-ref 110/110、evade 各 71/71（bad=0）；匿名访问 repo/blob/raw/API 均 200；
  旧 StockLoop main 仍 `ae4fb10a5223...`、`159b07d` 为祖先。第 2 轮唯一 low 文档项（C08 DELETE 实为已软删工单
  返回 404，DELETE 成功路径由 K3 覆盖）已修正 `TASK.md` §6 与 `EVIDENCE.md` §4。详见 `REVIEW.md`、
  `evidence/review/REVIEW-round2.md`、`review-round2.json`。
- 复核快照之后的提交只增改文档/证据/复核记录/MANIFEST；代码/verifier/补丁树不变，
  `git diff 95a4d2d503047a0cddea71332aae1b2f839578a6 <最终main HEAD> -- migratekit verifier` 为空。
- 最终 commit SHA（main 及六分支）以交付消息与 `message-result.json` 为准；本文件不重复写会随后续文档提交变化的 HEAD。

## 10. 订单消息 #6258（2026-12-30）：P1 连接策略修复与 AC3 状态

- **买家反馈**：Linux ARM64、Python 3.13.18、PostgreSQL 17.6 按原判分器跑 P1，两套实现各 7/9 个端点 P95
  超过 1.2 倍（健康检查旧→新 1.41→49.35、1.78→49.25 ms；工单详情、批量、评论、客户列表/详情、更新也超标）。
  旧服务逐次关闭连接、新服务复用连接，Django runserver 等响应头约 45ms；隔离容器中只给 Django runserver
  请求处理器启用 `TCP_NODELAY` 则双解均 32/32（最高比值 0.777/0.619）。
- **修复（交付的服务启动方式）**：`migratekit/new_django/manage.py` 在 `runserver` 前调用
  `ticketnew/server_tuning.enable_tcp_nodelay()`；`ticketnew/server_tuning.py` 对每个已接受连接设置
  `TCP_NODELAY=1`，保留 HTTP/1.1 keep-alive。旧服务、判分器、原 9 端点逐项判分与 `<=1.2` 阈值均未改。
  修复已同步到 main、solution-ref、alt-ref、evade-1、evade-2、evade-3。
- **全新环境六分支复验**（每个分支全新空目录 clone + 新建 Python 3.13.14 `.venv` + pip install；
  原始输出 `evidence/msg6258/fresh_clone/`）：main（代码快照 `6eba188`）`6 failed, 26 passed in 34.38s`
  （M6 A3 K7 K8 P1 P3）；solution-ref（`fe2923f`）`32 passed in 215.85s`；alt-ref（`d4b63d5`）
  `32 passed in 213.50s`；evade-1（`df5ffc4`）`7 failed, 25 passed in 49.72s`（D1 D5 K1 K3 K5 P1 P2）；
  evade-2（`ba33759`）`6 failed, 26 passed in 216.46s`（M1 M2 M3 M4 M6 D1）；evade-3（`890392f`）
  `1 failed, 31 passed in 214.87s`（D4）。solution-ref/alt-ref/evade 的代码快照 MANIFEST 分别 115/114/72
  项 `bad=[]`；main 的 MANIFEST 在最终树重算。
- **P95 实测**（单独运行 P1，`evidence/msg6258/perf/`）：solution-ref 9 端点 new/old 最大 0.1261、
  alt-ref 最大 0.1089，全部 ≤1.2（1 passed，172.03s / 171.36s）；端点值见 `EVIDENCE.md` §10.5。
- **运行时 socket 证据**：`verify_nodelay.py` 在 solution-ref/alt-ref 全新克隆上均 `passed=true`、
  5/5 响应 200、HTTP/1.1、同一客户端 socket 复用 5 次、接受连接时 `NODELAY_SET ... value=1` 2 次
  （`evidence/msg6258/perf/runtime_nodelay*.txt`）。
- **环境说明**：本轮全新环境计时在 Windows 11 x64 / Python 3.13.14 / PostgreSQL 17.6 完成，未在 Linux ARM64
  重复计时；修复内容与买家隔离容器验证有效的 `TCP_NODELAY` 启用一致，Linux ARM64 的 P1 由买家复验。
- **AC3 独立工程师设计复核：待完成（需真人独立工程师）**。两轮独立 AI 复核（`REVIEW.md` §1–§6）属于 AI
  技术复核、不是人工签字，也不覆盖本次连接策略修订版。仍需非本交付作者的独立工程师对修订版提交做设计复核，
  提供脱敏角色、日期、范围、发现与结论（范围见 `REVIEW.md` §7）；在取得前不伪造、不以 AI 自审冒充。
- **最终状态**：本轮只按 #6258 反馈补充纠正版与证据，未 POST solution、未改变订单状态；平台 V1（5390）
  仍指向旧题，正式返工/验收由买家决定。最终分支 HEAD 与代码快照对应关系以回复和 `message-result.json` 为准；
  solution-ref/alt-ref 在代码快照之后的提交仅同步本轮文档与证据，`migratekit/` 与 `verifier/` 树不变。
