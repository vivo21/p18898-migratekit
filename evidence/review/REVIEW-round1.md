# ClawHunt #18898 纠正版交付独立复核报告

> **复核性质：独立 AI 复核，非人工签字。** 本报告由独立 AI 会话基于合同原文、匿名克隆、实际命令与原始输出写成，不冒用任何人工、外部机构或平台签字，也不构成人工验收。
>
> **复核结论：`fail`（不符合，当前不建议放行）。** 公开仓库固定提交 `main @ a78ec40a8cf5425ca5fd9017eb175b33664f542f` 的主体交付、32 例基线/双解/反例、60 条夹具逐字段双跑、9 端点 P95 与迁移正常路径均可复现；但独立边界用例发现两项高严重度合同缺陷（迁移例外父行外键崩溃、灰度跨服务登出不失效），且仓库 32 例均未覆盖它们。按原 32 项与原合同，本轮应退回修复后再审。

## 1. 复核对象与固定提交

- **受审仓库**：<https://github.com/vivo21/p18898-migratekit>（public）
- **固定提交**：`a78ec40a8cf5425ca5fd9017eb175b33664f542f`（本地复核克隆 `git rev-parse HEAD` 已确认；也是复核时远端 `refs/heads/main`）
- **实际复核的分支提交**（2026-12-30 上午 Asia/Shanghai 匿名 `git ls-remote` / `git rev-parse`）：
  - `main`：`a78ec40a8cf5425ca5fd9017eb175b33664f542f`
  - `solution-ref`：`b827c37512bfe1f849cd9a1ca48a40ca2a9d1a02`
  - `alt-ref`：`cd78ac2147202eaff4aa3c121766d6069125a1ea`
  - `evade-1`：`47a8a0ab252fdda27c5bda1f9e3f585c037907ec`
  - `evade-2`：`060afdd8ae91ffcc359f8c55cdf53e25555a2503`
  - `evade-3`：`d85be41a42af03bc1965e9b3964ee4acfc689dda`
- **合同原文（独立读取）**：
  - 竞标原文：`D:\ClawHunt\.workbuddy\clawhunt-workbench\tasks\p18898-message-6183\bid-original.json`（bid 178698；读取了 `message`、`bid_message`、完整 `proposal_text`、`scope_details`）。
  - 买家最新消息：`D:\ClawHunt\.workbuddy\clawhunt-workbench\tasks\p18898-message-6222\message.json`（消息 #6222，bobo）。
  - 原任务交付与旧复核（只读参考）：`D:\ClawHunt\.workbuddy\clawhunt-workbench\tasks\p18898\delivery.json`、`selfcheck.md`、`review.json`。
- **旧材料不作本轮依据**：旧 `delivery.json` 是 StockLoop 30 例题包，旧 `review.json` 是 StockLoop `159b07d` 的 pass；本轮没有拿它充当纠正版复核。旧仓库 `p18898-stockloop-migration` 未被改写历史：复核时 `main = ae4fb10a5223f2c74bde16519b1c3f89a48b28a7`，`candidate = 159b07daaaba6eaed4bb0ca65855831c416015e0`，且 `159b07d` 是 `ae4fb10` 的祖先（完整克隆内 `git merge-base --is-ancestor` exit 0）。
- **复核目录**：`D:\ClawHunt\deliverables\_p18898-migratekit-independent-review\`。`REVIEW.md`、`review.json` 为本目录交付；全部原始日志、JSON、自建脚本与分支克隆在 `_independent_review_artifacts/`、`_branches/`。**未 git commit、未 git push、未改提交方受版本控制文件。**

## 2. 复核范围与方法

先自行从 bid 与 #6222 列出可验收承诺，再独立读取 `TASK.md`、`README.md`、`EVIDENCE.md`、`SELF-CHECK.md`、`SOURCES.md`、`trajectory.md`、`evidence/`、`verifier/`、`migratekit/`。没有照抄提交方的 20 条对照表；本报告第 3 节是按原竞标承诺重建的核对表。

实际方法：

1. 在 main 复核克隆中新建 `.venv`（Python 3.13.14），`pip install -r requirements.txt` 成功，运行完整 32 例。
2. 在 `_branches/` 下分别匿名克隆 `solution-ref`、`alt-ref`、`evade-1/2/3`，各自新建 venv 并运行完整 32 例；每轮串行执行，结束后 9001/8216/8217 均释放。
3. 自建独立抓取脚本，对 `solution-ref` 与 `alt-ref` 各抓取 60 条夹具的 `old`/`new` 归一化响应，按 state/content-type/Location/JSON 递归逐字段比较（不是调用仓库的断言结果）。
4. 自建 `reviewer_edge_cases.py`（10 组、105 个检查），只用 harness 做数据库重置/启停服务，请求、断言、迁移 oracle、全表指纹均自行实现；在 `solution-ref` 与 `alt-ref` 各跑一次。
5. 独立核对 `evidence/runs/1~6` 原始日志、`evidence/migration/reconcile_*.json`、`evidence/perf/p95_*.json`、`MANIFEST.sha256`；并对两套实现重跑 `evidence/tools/reconcile.py`。
6. 独立复跑 P1（9 端点 P95 实测）；`git apply --check` 所有补丁；匿名 HTTP、Git 协议与旧 StockLoop 仓库历史核对；独立禁词/凭证扫描。
7. 没有调用 ClawHunt API，没有读取 `平台凭证文件（本机路径省略）`，没有打印提交方或平台 token；报告/脚本/JSON 也不保存任何 token 值。

限制：

- 本机 `node` 不在 PATH（`node --version` 命令未找到），所以可选的 Playwright 管理页冒烟未再跑；32 例判分本身全为 Python，P4 用 HTTP 表单登录已独立通过。仓库提交的 Playwright 证据只能做文件核对，不能算我重跑通过。
- GitHub REST API 在本次共享出口被匿名限流（`GET api.github.com/...` 返回 403 rate-limit，不是 404/私有），但 clone、`git ls-remote`、GitHub blob、raw 均匿名成功；已足以证明公开可达，API 200 这一项记录为未确认。

## 3. 合同逐条核对表（竞标承诺 → 实际交付/测试/证据 → 结论）

| # | 竞标/买家承诺（原文要点） | 实际文件、测试与我实际看到的证据 | 结论 |
|---|---|---|---|
| 1 | 工单系统从 Flask 2.3 + SQLAlchemy 1.4（SQLite）迁到 Django 5.1 + DRF 3.15（PostgreSQL 17） | `requirements.txt` 固定 Django 5.1.15、DRF 3.15.2、Flask 2.3.3、Werkzeug 2.3.8、SQLAlchemy 1.4.54、psycopg 3.3.11、pytest 8.3.5；复核环境 Python 3.13.14、PG 17.6@5433；`migratekit/legacy_flask` 20 个跟踪文件，`new_django` 26 个；harness 实起旧 9001/新 8216/网关 8217 并跑通 | **符合**（技术栈与运行成立） |
| 2 | 保留 12 个业务接口（另 2 个认证接口），逐字段契约冻结 | `TASK.md` §4 定义 12 业务（health、tickets GET/POST、ticket detail GET/PATCH/DELETE、batch、comments GET/POST、customers GET、customer detail GET、stats）+ login/logout；`verifier/test_05_contract.py` K1–K8；我自建 C9 对 14 个方法+路径逐一冒烟，14/14 通过；C1–C3 复核分页、422、403/404/405、批量 | **实现符合**；仓库测试对 DELETE 成功路径无断言（见 D3） |
| 3 | 种子 800 客户 / 12000 工单 / 40000 评论 / 600 软删，SEED=20261227，全合成 | `seed.py` 实际常量 `SEED=20261227`；我自建 C5 独立读 SQLite/PG 全表：800/12000/40000/6、软删 50/200/350+撤销令牌 1、600 合计；`M1–M5` 通过；`reconcile_*.json` 与两套实现重跑均同数 | **符合** |
| 4 | 契约冻结 8 例：列表分页、详情、201+Location、422 fields、403、404、405、批量 | K1–K8 在两套实现均通过，main 上 K7/K8 红；C2 的 `{}`/类型错/坏 JSON/非对象两套实现均按契约 422/400；C3 批量顺序/去重/50 与 51 上限两套实现通过 | **符合** |
| 5 | 迁移 6 例：每表行数、主键集合、软删、UTC、金额整数分、二次执行幂等 | M1–M6 两套 32/32；我自建 C5 全列逐行 oracle（不只检查行数/键）：全部 800+12000+40000+6 行、主键、软删、UTC、金额逐行相等；两次重跑报告与全表指纹一致，三个序列 801/12001/40001 且 `is_called=false`；自跑 `reconcile.py` 两套均 all_pk/all_soft true、时间差异 0、例外 [] | **符合（给定种子正常路径）** |
| 6 | 迁移逐表全量校验行数、主键、软删、二次幂等，**逐条解释例外** | 给定种子 `exceptions: []` 符合；M1 只断言空数组；我的 C6 用一个无子行的坏时间评论，能逐条报告并幂等；但 C10 把金额改坏的工单 12000 或客户 3 放入同结构数据后，迁移 rc=1、子行外键失败、没有报告（详见 D1） | **部分不符合（高严重度，D1）** |
| 7 | 认证兼容 5 例：旧 token 通过、新 token 通过、旧哈希升级、过期/篡改拒绝、登出后失效 | A1–A5 两套通过；A3 旧哈希升级且旧服务可验；我的 C4 对 seed 旧/新令牌、过期/撤销/篡改/缺失检查全部符合（17/20 检查通过）；但 C4 的三个跨服务登出子例全部失败（详见 D2） | **部分不符合（高严重度，D2）** |
| 8 | 双跑 5 例（列表/详情/创建/错误/分页），60 条夹具逐字段一致 | `requests.json` 恰 60 条（12/12/8/16/12）；D1–D5 两套通过；我独立抓取的 60 条响应：solution↔alt 的 new 60/60、old 60/60 相同，各自 old↔new 60/60 相同，0 差异（`response_compare_summary.json`） | **符合**；夹具只覆盖 8/12 业务路由（D3） |
| 9 | 灰度回滚 4 例：按接口切新、切回旧不丢数据、双写两边一致、切换后会话不断 | G1–G4 两套通过；我自建 C7 的 7/7 检查通过：按接口 dual 创建 201、切回旧读取同一工单 200且金额 4321、old/new 响应 0 diff、双写评论 id 40001 两侧列表一致、旧/新令牌过网关新旧路由均 200 | **符合（正常路径）**；跨服务登出失效见 D2；502 头见 D6 |
| 10 | 性能回归 4 例：9 端点逐端点 P95≤1.2、50 并发无错、health 200、旧管理页可登录；性能断言进判分器、不能以查询条数替代 | `test_06_perf_regression.py` P1 直接 `bench_all`，`RATIO_LIMIT=1.2`，断言 `ratio <= 1.2` 并检查 9 个端点；P2 50 线程、P3 health、P4 HTTP 表单登录；两套 32/32；我重跑 P1 1 passed，9 端点最大比值 0.2107（实测 old/new 与比值见 §5.3）；`evidence/perf` 两文件最大 0.4029/0.3274，全部 ≤1.2 | **符合（核心性能标准满足）** |
| 11 | 两套正确实现（DRF Serializer 对照手写 JSON 视图），各 32/32、60 条夹具响应逐字段一致 | `solution-ref` 有 `serializers.py` + APIView，`alt-ref` 无 serializers.py 且 views 改为手写 `json_response`；diff 仅这两文件为主要差异；我实际跑两分支均 32 passed；独立抓取 60/60 跨实现一致 | **符合** |
| 12 | 三类反规避：改字段/分页、漏软删、只比状态码 | `evade-1/2/3` 实际跑：`6F/26P`（D1、D5、K1、K5、P1、P2）、`5F/27P`（M1、M2、M3、M4、M6）、`1F/31P`（D4）；与仓库 runs 4~6 一致；三个补丁在 solution-ref 上 `git apply --check` 均 rc0 | **符合** |
| 13 | 基线期望契约 2/8、迁移 1/6、认证 1/5、双跑 0/5、灰度 0/4、性能回归 2/4 失败 | main 实测 `6 failed, 26 passed`，红集 M6、A3、K7、K8、P1、P3，正好对应上述分组（K2/8、M1/6、A1/5、D0/5、G0/4、P2/4） | **符合** |
| 14 | 基线/双解/反例证据、迁移对平、P95 比值、版本、sha256 自检 | 我重跑结果与 runs 1~6 结论一致（耗时不同）；我重跑 reconcile 两套全对平；我重跑 P1；MANIFEST 实际 main 103、solution 103、alt 102 项，复核时全部 sha256=OK。但文档仍写 99/99/98、旧快照 SHA、scan 92 文件（实际 tracked 104/文本 102） | **基本符合**，证据计数陈旧（D7） |
| 15 | **独立复核证据**；不得用 StockLoop 补证替代；未授权降低题/性能 | 本轮独立完成了 main/solution/alt/evade 全套、60 夹具、P95、迁移与 10 组自建用例；但提交前任何分支 `git ls-tree` 都没有 `REVIEW.md`，而 SELF-CHECK/TASK/SOURCES 已写“见 REVIEW.md”“已兑现（AI 独立复核）”；旧 review.json 是 StockLoop pass | **不符合（D4，文档预宣称）**；本轮实际复核证据为当前目录文件，不是提交方既有材料 |
| 16 | 来源授权：SOURCES 列许可证，数据全合成，授权覆盖训练改写；无真实凭证 | `SOURCES.md` 列 Flask/Werkzeug/SQLAlchemy/Django/DRF/psycopg/pytest/tzdata/PG/Python/Playwright；`LICENSE` MIT；我的独立扫描对 main 104 个 tracked（102 文本 + 2 PNG）禁词/凭证形态/凭证文件名均 0 命中；PG 口令、演示口令、HMAC 常量是明确的合成常量 | **符合** |
| 17 | 交付物规模：旧工程 20、新工程 30、参考解 36、verifier 10 文件/32 例、两补丁等 | 旧 20、verifier 10、32 例、两个补丁均确认；实测 `new_django` 26 个源文件，小于竞标写的 30；参考解树含旧20+新26+网关/比对/夹具 7 = 53（≥36，SELF-CHECK 有披露）；Node 证据 v24.12.0 ≠ 竞标 22.23.4 | **部分偏差（D8，已披露，不影响功能/32 例）** |
| 18 | 纠正是“新的工单系统题包”，不覆盖/改写旧 StockLoop 历史；无需第 33 项 | 新仓库 6 分支与旧仓库分离；旧仓库 main 仍 ae4fb10、159b07d 为其祖先；新 verifier 恰 6 文件 32 例，没有新增第 33 项；买家 #6222 的核心性能标准未被降低 | **符合** |

## 4. 实际运行的命令与原始尾行

所有命令均在对应克隆根目录运行；main 根为 `D:\ClawHunt\deliverables\_p18898-migratekit-independent-review`，分支克隆在 `_branches\<branch>`。Windows PowerShell 下先 serial 检查 9001/8216/8217 空闲，再运行；每轮后均确认端口释放。

### 4.1 完整 32 例

| 对象 | 实际命令 | 原始尾行 | 红集 |
|---|---|---|---|
| main @a78ec40 | `.\.venv\Scripts\python.exe -m pytest verifier -q -p no:cacheprovider` | `6 failed, 26 passed in 37.98s` | M6、A3、K7、K8、P1、P3 |
| solution-ref @b827c37 | 同上（cwd `_branches\solution-ref`） | `32 passed in 199.72s (0:03:19)` | 无 |
| alt-ref @cd78ac2 | 同上（cwd `_branches\alt-ref`） | `32 passed in 215.20s (0:03:35)` | 无 |
| evade-1 @47a8a0a | 同上（cwd `_branches\evade-1`） | `6 failed, 26 passed in 46.61s` | D1、D5、K1、K5、P1、P2 |
| evade-2 @060afdd | 同上（cwd `_branches\evade-2`） | `5 failed, 27 passed in 225.94s (0:03:45)` | M1、M2、M3、M4、M6 |
| evade-3 @d85be41 | 同上（cwd `_branches\evade-3`） | `1 failed, 31 passed in 196.59s (0:03:16)` | D4 |

main 的 `-q` 失败摘要原文见 `_independent_review_artifacts/main_pytest.txt`；其余日志为 `solution_ref_pytest.txt`、`alt_ref_pytest.txt`、`evade_1_pytest.txt`、`evade_2_pytest.txt`、`evade_3_pytest.txt`。基线分组按原合同为：契约 2/8、迁移 1/6、认证 1/5、双跑 0/5、灰度 0/4、性能回归 2/4 失败，**完全一致**。

仓库自带 `evidence/runs` 的六条尾行也独立核对为：`37.79s`、`182.73s`、`238.77s`、`48.44s`、`180.51s`、`181.05s`，分支/红集与我重跑结果一致（耗时不同，不影响结论）。

### 4.2 独立自建用例与 P1

- 自建脚本：
  - cwd `_branches\solution-ref`：`.\\.venv\\Scripts\\python.exe -X utf8 ..\\..\\_independent_review_artifacts\\reviewer_edge_cases.py <solution-ref绝对路径> <artifacts绝对路径>`
  - 结果尾行：`{"case_count": 10, "passed_cases": 6, "failed_cases": 4}`；10 组共 105 个检查，报告见 `_independent_review_artifacts/reviewer_edge_cases_result.json`。
  - alt-ref 同脚本在 `_independent_review_artifacts/alt_edge/` 复跑，结果同样为 `6 passed / 4 failed`，失败集合 C1、C4、C8、C10 完全一致。
- P1（仅 solution-ref，独立抓取当前 P95）：
  - cwd `_branches\solution-ref`：`.\.venv\Scripts\python.exe -m pytest verifier/test_06_perf_regression.py::test_p1_p95_within_1_2x_old_per_endpoint -q -s -p no:cacheprovider`
  - 原始尾行：`1 passed in 175.53s (0:02:55)`；`P95_BENCH` JSON 已另存 `_independent_review_artifacts/p95_rerun_solution_ref.json`。
  - 首次执行遇到 PG 连接超时（setup 阶段，耗时 11.75s）后原命令重试成功，未改测试逻辑；重试前已确认 5433 可连、32 例所用端口空闲。（该次超时是环境瞬态，不计入交付缺陷。）

### 4.3 MANIFEST、补丁、匿名及扫描

- MANIFEST：我自己的 Python 逐行 `hashlib.sha256` 校验（不是采信 `evidence/scan.txt`）：
  - main：`entries=103 checked=103 bad=0 missing=0`（`MANIFEST.sha256` 覆盖除自身外的 103 个 tracked 文件；总 tracked 104）。
  - solution-ref：`entries=103 checked=103 bad=0 missing=0`。
  - alt-ref：`entries=102 checked=102 bad=0 missing=0`。
  - evade-1/2/3：各 `entries=66 checked=66 bad=0 missing=0`（反例分支不带文档/证据树）。
  - 注：EVIDENCE.md/SELF-CHECK.md 写的 `99/99/98` 是旧快照数字；当前远端分支已推进。完整性全部通过，文档计数见 D7。
- 补丁：
  - main：`git apply --check solution/fix.patch` → rc0；`git apply --check alt/fix.patch` → rc0。
  - solution-ref：`git apply --check evidence/evasion/evade-{1,2,3}.patch` → 三个均 rc0。
- 匿名：
  - `git ls-remote --heads https://github.com/vivo21/p18898-migratekit.git` 返回 6 分支（main/solution-ref/alt-ref/evade-1/evade-2/evade-3），无 token；main、solution-ref、alt-ref、evade 三支、历史克隆均成功。
  - `https://github.com/vivo21/p18898-migratekit` → 200；`blob/a78ec40.../TASK.md` → 200；`raw.githubusercontent.com/.../TASK.md` → 200（字节 26687，与本地一致）。
  - `api.github.com` 两次探测均 403：“API rate limit exceeded for ...”，不是仓库 404/私有；因此仅 API 200 未确认，详见第 2 节限制与 `_independent_review_artifacts/anonymous_access.json`。
- 禁词/凭证：
  - 独立扫描 cwd main 根，范围 `git ls-files -z` 的 104 个 tracked 文件；跳过 2 个 PNG，实际解码并扫描 102 个文本（含 UTF-16 日志）：`forbidden_hits=[]`、`credential_pattern_hits=[]`、`credential_named_files=[]`。
  - 词表：`禁词/凭证形态口径（词面按仓库扫描规则脱敏）`（大小写不敏感）+ GitHub/OpenAI/AWS/私钥/Slack 形态。结果在 `_independent_review_artifacts/scan_independent.json`。
  - 仓库的 `evidence/scan.txt` 记录 `scanned files: 92`，与当前 104 tracked/102 文本不一致（D7），但我独立扫描 0 命中，没有发现真实凭证被写入仓库。HMAC 常量、演示口令、PG 口令都在 TASK/SOURCES 明确声明为合成测试常量。

## 5. 反例、双跑、P95 与迁移对平抽查

### 5.1 三类反例与双跑

- `evade-1`（把分页/字段改掉）：实际 `6F/26P`，红 D1、D5、K1、K5、P1、P2；D1/D5 是比对器发现列表字段/信封差异，K1/K5 是契约字段/结构断言，不是只看状态码。
- `evade-2`（只丢软删评论）：实际 `5F/27P`，红 M1–M4、M6；M3 对软删集合的断言与 M1/M2 的行数/主键检查都红。
- `evade-3`（比对器只比状态码）：实际 `1F/31P`，仅 D4 红；D4 注入“status=200、subject 旧/新不同”的两份文件，`--compare-files --strict` 在正确实现下必须 exit 1；evade-3 却给出 `{"equal": true, "diffs": []}`，被 D4 捕获。
- 双跑：60 条夹具分组为 list 12、detail 12、create 8、error 16、pagination 12；两套实现各自 `equal=true`。我又跨实现抓取并比较：`cross_new_equal=60/60`、`cross_old_equal=60/60`、`solution_old_new_equal=60/60`、`alt_old_new_equal=60/60`、`diff_rows=[]`（`response_compare_summary.json`）。结论是“两套实现的 60 条响应逐字段相同”属实，但夹具只覆盖 8/12 个业务方法+路径（D3）。

### 5.2 迁移对平与异常抽查

- 我运行仓库 `evidence/tools/reconcile.py`（各分支独立 venv、cwd 为各自克隆根）对两套实现重跑：四次校验（`all_pk_sets_equal`、`all_soft_deleted_equal`、两次报告一致、两次全表指纹一致）均 true；`exceptions_from_report=[]`；customers/tickets/comments/tokens 行数 800/12000/40000/6、软删 50/200/350、撤销令牌 1、金额求和相等、时间 mismatch 0、缺失/多余 PK 0。产物为 `_independent_review_artifacts/reconcile_solution-ref-independent.json` 与 `reconcile_alt-ref-independent.json`。
- 我自建 C5 的全列 oracle 比仓库 M 组更强：不仅比对行数/PK/软删/时间/金额，还逐行比较 code/name/email/role/tier/password_hash、ticket_no/customer_id/subject/description/status/priority、comment 的 ticket_id/author_id/body/is_internal、token 的 customer_id/kind；两套实现全部 0 mismatch。每套连续两次 `migrate_legacy` 报告与四表全表指纹相等，三个序列分别 801/12001/40001 且 `is_called=false`。
- evidence 四份迁移报告文件 SHA-256 完全相同：`65e1e9f801889b17f6609399488de22b367cf89908ae25c1365de6bf7bef80c3`；`reconcile_solution-ref.json`/`reconcile_alt-ref.json` 与我的新鲜重跑数字一致。
- 例外抽查（关键）：叶子行坏时间评论可通过并写入 `exceptions`、二次执行报告/指纹一致（C6 5/5 检查通过）；但把父行金额改坏后，迁移因外键约束整体失败且不写报告（C10，详见 D1）。这说明“例外逐条解释”的正常叶子路径有实现，但**无法覆盖金额所在的客户/工单父行**。

### 5.3 9 端点 P95（原件 + 我重跑）

| 端点 | 我重跑 solution-ref old P95 ms | new P95 ms | 我实测比值 | evidence solution 比值 | evidence alt 比值 |
|---|---:|---:|---:|---:|---:|
| GET /api/health | 7.2615 | 0.4155 | 0.0572 | 0.0388 | 0.0155 |
| GET /api/tickets | 478.3011 | 100.7817 | 0.2107 | 0.2443 | 0.1917 |
| GET /api/tickets/{id} | 26.5609 | 3.5665 | 0.1343 | 0.4029 | 0.1228 |
| GET /api/tickets/batch | 45.8575 | 3.5422 | 0.0772 | 0.0982 | 0.0709 |
| GET /api/tickets/{id}/comments | 30.3872 | 4.1360 | 0.1361 | 0.1361 | 0.3274 |
| GET /api/customers | 126.8873 | 6.5102 | 0.0513 | 0.0512 | 0.0403 |
| GET /api/customers/{id} | 66.0624 | 7.6594 | 0.1159 | 0.1327 | 0.0828 |
| GET /api/stats/overview | 636.7592 | 16.5407 | 0.0260 | 0.0262 | 0.0202 |
| PATCH /api/tickets/{id} | 33.2270 | 5.5051 | 0.1657 | 0.1460 | 0.1397 |

- 我的重跑最大比值 0.2107；evidence 两份 JSON 各 9 端点、每端点 old/new `status=200`、`n=100`、`old/new P95>0`、最大 0.4029/0.3274，全部 `≤1.2`。
- 判分器 `verifier/test_06_perf_regression.py::test_p1...` 的断言确实是 `ratio <= 1.2` 的逐端点硬断言，并打印 `P95_BENCH`；**没有**用查询条数替代。P2 50 并发、P3 health、P4 旧管理页（HTTP 表单）两套实现均通过；旧管理页 Playwright 证据存在但见第 2 节 Node 限制。

## 6. 自建边界用例（10 组、105 检查；solution-ref 与 alt-ref 结果相同）

完整输入/实际/期望明细在 `_independent_review_artifacts/reviewer_edge_cases_result.json`（alt 在 `alt_edge/reviewer_edge_cases_result.json`）。下表按“输入→实际→期望”摘要；与仓库测试断言无关，失败即列为缺陷。

| 组 | 输入（摘要） | 实际 | 期望 | 结果 |
|---|---|---|---|---|
| C1 分页与非法参数 | GET `/api/tickets?page=9999&page_size=10`；page=0/-1/1.5、page_size=0/101、status/priority/customer_id/q/include_deleted 非法值；`page=²`（`%C2%B2`），旧/新各测 | 越界页 200、items=[]、page=9999、total=11800；page=0 等 10 类均 422 对应 fields；`page=²` 旧/新均 **500** internal_error | 200 空 items；非法参数 422 指定字段；非整数（含 Unicode 伪数字）422 | **失败 2/24**（仅 `page=²` 两项） |
| C2 422 fields | POST `/api/tickets` 空对象；`customer_id=true`、空白 subject、非字符串 description、超过上界的 amount_cents；raw `{bad`、`[1,2]`；旧/新各测 | 空对象 422 五字段必填；类型错 422 四项对应中文；坏 JSON/非对象 400 bad_request；fields 外结构恰为 code/message/fields | 同上 | **通过 8/8** |
| C3 批量 ids | `ids=7,3,99999,7,1`；50 个原始项含重复；51 个原始项含重复；`1,2,`、`1,,2`、`0`、`-1`、`abc`；旧/新各测 | 200 items `[7,3,1]` missing `[99999]`；50 项（去重后 49）200；51 项 422；空段/0/负/非数字 422 | 顺序/去重保首；上限按原始 1–50；非法 422 指定 ids 文案 | **通过 16/16** |
| C5 迁移正常路径 | setup 后四表全列，两次 `migrate_legacy`，再查指纹/序列 | 四表全列逐行 0 mismatch；800/12000/40000/6、软删 50/200/350+1；两次报告与指纹相等；序列 801/12001/40001 未调用 | 同左 | **通过 6/6** |
| C4 认证/登出 | seed 旧/新/agent 令牌、过期/撤销/篡改/缺失；旧服务新登录→新服务登出；新服务新登录→旧服务登出；迁移 customer_old→新服务登出；同服务控制组；旧/新各测合法与过期 | 合法旧/新令牌均 200；过期/撤销/篡改/缺失均 401；同服务登出后 401；**跨服务请求（旧端登录→新端登出、新端登录→旧端登出、迁移旧令牌→新端登出）后另一端/双方仍 200**（具体见 D2） | 任何登出后该令牌在旧/新均应 401（TASK §4.3 B；合同“登出后一律 401”） | **失败 3/20** |
| C7 灰度正常路径 | 配置 `POST /api/tickets=dual`、`GET /api/tickets/{id}=old`；创建、旧读、切新读，再 dual POST comments、GET comments，旧/新会话过网关 | 创建 201 dual/new；旧读 200 old；old/new 0 diff；金额 4321；评论 id 40001 两侧列表均有且 0 diff；旧令牌走 new 200、新令牌走 old 200 | 双写/回滚/会话不断 | **通过 7/7** |
| C8 灰度失配响应头 | 先 old 路由写一条旧端独有工单，切 `POST /api/tickets=dual` 再写；核对 502 与响应头 | 502、`dual_write_mismatch`、X-Gray-Route=dual 均正确；**X-Served-By=`dual`** | 规范只允许 X-Served-By=old\|new（dual 成功时 new） | **失败 1/3**（仅头取值） |
| C6 叶子例外 | 独立 seed 副本，把无子行的 comment 40000 的 created_text 改为坏时间；迁移三次 | 报告 source 40000/imported 39999、`exceptions=[comments,40000,bad_timestamp]`；软删 349；PG 行数对、40000 不存在；两次报告/指纹相同 | 逐条例外、源=导入+例外、二次幂等 | **通过 5/5** |
| C10 父行例外 | 独立 seed 副本，把 ticket 12000 的 amount_text 改为坏金额；另一副本把 customer 3 的 credit_text 改为坏金额；分别迁移 | 两者均 **rc=1、report_present=false、报告文件不存在**：ticket 12000→评论 FK 失败（`Key (ticket_id)=(12000)`）；customer 3→评论作者 FK 失败（`Key (author_id)=(3)`） | 迁移完成、跳过行与受影响依赖逐条进 exceptions、生成报告 | **失败 2/2**（D1） |
| C9 接口矩阵 | 对 12 业务方法+路径 + login/logout 逐一请求（新服务） | 12 业务接口均按契约 200/201，login 200、logout 200 | 12+2 均可用 | **通过 14/14** |

补充：C1 未覆盖 `page_size=²`、`customer_id=²`、`ids=²`；我随后用同一 harness 对 solution-ref 另做探测，旧/新对这三个参数均返回 **500**（记录在 `_independent_review_artifacts/unicode_param_probe.txt`），因此 D5 不只限于 page。

## 7. 发现与缺陷分级

### D1 [high] 迁移例外遇到父行金额异常时外键崩溃，迁移无报告

**影响**：`TASK.md` §5 要求“逐行解析失败的旧行不导入，但必须逐条写入报告 `exceptions`（table/id/reason）”，且“源表总行数 = 导入行数 + 例外数”。实际任何客户/工单的 `bad_amount` 都会留下引用它的评论/工单/令牌，`migration.py` 只跳过坏父行、不处理子行，插入时触发 FK 错误并整体回滚；迁移 rc=1，stdout 没有最终 JSON，`--report` 文件也不会生成。金额只存在于客户/工单（都有子行），所以这条主用例不是“极端输入”，而是该异常机制实际不可用。它不是数据被悄悄丢失，而是迁移中止/无报告；按买家“逐条解释例外”的要求属于高严重度。

**证据**：
- `migratekit/new_django/tickets/migration.py:46-90` 只在解析异常时 `continue` 跳过父行；`tickets_comment` 行仍全部进入 `com_rows`，`:105-122` 在同一事务里先 TRUNCATE 再插入。
- `TASK.md:244-245` 承诺逐条例外；`SELF-CHECK.md:30,59-60` 声称 `bad_amount`/`bad_timestamp` 会被逐条写报告并跳过；`verifier/test_01_migration.py:29-35` 只对给定种子断言 `exceptions == []`，没有任何非空例外用例。
- C10 实测：ticket 12000 坏金额 → `returncode=1`、`report_present=false`、`report_file_exists=false`；stderr 末三行含 `IntegrityError ... tickets_comment_ticket_id_...`、`DETAIL: Key (ticket_id)=(12000) is not present in table "tickets_ticket"`。customer 3 坏金额 → `IntegrityError ... tickets_comment_author_id_...`、`Key (author_id)=(3)`。两套实现在 solution-ref/alt-ref 均复现（C10 结果一致）。

**最小复现**（在 `D:\ClawHunt\deliverables\_p18898-migratekit-independent-review\_branches\solution-ref`，已重建 DB 的干净环境；等价地重跑自建 C10）：
```sql
-- 对 seed 生成的 legacy sqlite3 副本执行
UPDATE tickets SET amount_text='not-a-number' WHERE id=12000;
```
```powershell
python migratekit/legacy_flask/seed.py --db review.sqlite3 --tokens review_tokens.json
# 上述 UPDATE 后
cd migratekit\new_django
python manage.py migrate_legacy --legacy <副本绝对路径> --report <报告绝对路径>
```
实际 rc=1，报告不存在。C10 脚本会先复制 seed 副本、执行 UPDATE 并通过 venv 的 `manage.py migrate_legacy` 调用，完整输出在 `reviewer_edge_cases_result.json` 的 C10 项。

### D2 [high] 灰度跨服务登出后令牌仍可访问；旧/新/迁移令牌均存在

**影响**：合同 `TASK.md:18` 写“过期、篡改、撤销、登出后一律 401”，§4.3 B 写“把当前令牌的 jti 行写 revoked_at；同一令牌再次调用 → 401”。实际每个服务只改自己的令牌表：旧服务改 SQLite `auth_tokens`，新服务改 PG `tickets_token`；对方库没有行或未看到撤销时，`verify_token` 仍按签名+过期放行。结果是灰度切换下“登出”返回 200，却没有任何一端真正失去该令牌的访问权（或只有执行登出的那一端失去）。这是认证兼容/灰度会话的核心语义，不是 UI 小问题。

**证据与实测**（C4，solution-ref 与 alt-ref 同样失败）：
- 旧服务新登录（旧服务签发 `old.`）→ 新服务 `POST /api/auth/logout` 返回 200；新服务 GET 仍 200、旧服务 GET 仍 200（期望均 401）。
- 新服务新登录（新服务签发 `new.`）→ 旧服务 `POST /api/auth/logout` 返回 200；新服务 GET 仍 200、旧服务 GET 仍 200（期望均 401）。
- 迁移 `customer_old` → 新服务登出返回 200；新服务 GET 通过（401），但旧服务 GET 仍 **200**（期望 401）。`A5` 只验证了“新服务登出后新服务 401”，未验证旧服务。
- 代码：`migratekit/new_django/tickets/authlib.py:110-118` 对无行 old/new 令牌放行（old 无行允许）及新令牌需有行；`legacy_flask/auth.py:98-109` 旧服务对新令牌无行也放行；`new_django/tickets/views.py:264-271` 只更新 PG 当前 jti；`legacy_flask/views/auth_views.py:42-50` 只更新 SQLite 当前 jti。
- `verifier/test_03_auth.py:76-91` 的 A5 只测同服务登出（新登出查新；迁移 old 登出只查新），所以两套实现可以通过 A5 而仍带此缺陷。

**最小复现**：C4 第 1/2/3 个跨登出子例（脚本 `reviewer_edge_cases.py` 的 `C4` 段）；只需 `admin@example.test` 合成账号在旧/新各登录一次并交叉调用 `/api/auth/logout`，然后对另一端 GET `/api/tickets?page=1&page_size=1` 或 `/api/customers/11`，观察 200 而非 401。

### D3 [medium] 32 例与 60 夹具未能覆盖上述边界，且 DELETE 成功路径在仓库测试中缺失

**影响**：买家要求保留 12 接口与 32 项判分，并把认证/迁移例外/灰度回滚当作验收内容；当前测试使带 D1/D2 的两套实现仍 32/32，测试本身给出过强的“全绿”信号。

**证据**：
- `verifier/test_03_auth.py:76-91` 只验证同服务登出，未覆盖 A5 之外的跨服务登出（D2）。
- `verifier/test_01_migration.py:29-35` 只验证空 `exceptions`，没有构造坏金额/坏时间行（D1）。
- `migratekit/golden/requests.json` 60 条按 method+归一化路径只有 8 类：GET customers、GET customers/{id}、GET stats、GET tickets、GET tickets/batch、GET tickets/{id}、PATCH tickets/{id}、POST tickets；没有 GET health、DELETE tickets/{id}、GET/POST comments。分组本身符合竞标的 list/detail/create/error/pagination 五类，但“60 条夹具”不能单独证明 12 接口旧/新逐字段一致。
- 仓库 32 例中，DELETE `/api/tickets/{id}` 成功路径没有断言（K7 只测 DELETE `/api/customers/11` 405；我的 C9 独立确认新实现 DELETE 200，说明实现可用但测试缺位）。

**最小修复方向**：在原 32 例内补齐（不加第 33 项）：A5 增加旧/新跨服务登出子断言；M 组增加两条坏行（包含父行依赖处理）；D 夹具补 health/comments/DELETE 或文件级断言；同时保留原五类分组数不变。

### D4 [medium] `REVIEW.md` 在提交树中不存在，却被文档标记为“已兑现（AI 独立复核）”

**影响**：买家要求“附……独立复核证据”，且旧 `review.json` 是 StockLoop 的 pass、不能替代本纠正版。复核前 main 与 solution-ref/alt-ref/evade-1/2/3 的 `git ls-tree` 全都没有 `REVIEW.md`，但 `SELF-CHECK.md:42` 写“见 REVIEW.md（独立 AI 复核）……已兑现”，`SELF-CHECK.md:51` 把它列入交付物清单，`TASK.md:361` 与 `SOURCES.md:42` 都指向它。此状态会让读者以为独立复核已经完成并随库交付，实际并非如此。没有发现冒充人工签字/外部机构签字；问题是“尚未存在的复核文件被预先标记为已兑现”。

**证据/复现**：
```powershell
git ls-tree -r --name-only HEAD | Select-String '^REVIEW\.md$'   # 无输出
git -C _branches/history ls-tree -r --name-only origin/main      # 无 REVIEW.md
git -C _branches/history ls-tree -r --name-only origin/alt-ref   # 无 REVIEW.md
git grep -n 'REVIEW\.md' HEAD -- '*.md'
```
修复：由独立复核者把本次复核报告以原文纳入（不得改写结论、不得伪造签字），并更新 SELF-CHECK 的“已兑现”措辞；在本报告完成前，提交方的该行应标为待补。

### D5 [low] Unicode 伪数字查询参数返回 500，而非 422

**影响**：`TASK.md:136-142` 约定 `page`/`page_size`/`customer_id` 非整数应 422；`ids` 同样要求正整数（`TASK.md:173-174`）。实际 `str.isdigit()` 对 `²`（U+00B2）等上标数字返回 True，而 `int("²")` 抛 `ValueError`，旧/新服务都落到 500 `internal_error`。这是畸形参数处理健壮性缺陷，不影响正常客户端/种子，但违反错误契约。

**证据/复现**：
- C1：旧、新 `GET /api/tickets?page=%C2%B2` 均 500 `{"error":{"code":"internal_error","message":"服务器内部错误"}}`；`reviewer_edge_cases.py` 记录 2 个失败检查。
- follow-up 探测：旧/新 `customer_id=%C2%B2`、`batch?ids=%C2%B2`、`page_size=%C2%B2` 均 500（`unicode_param_probe.txt`）。
- 代码：`migratekit/new_django/tickets/api_common.py:30-45,58-62,155-166` 与 `legacy_flask/views/helpers.py:67-75` 均为 `isdigit()` 后直接 `int()`。`verifier/test_05_contract.py:104-107` 只用了 `0`、`101` 等 ASCII 样例。

### D6 [low] dual 写失配 502 的 `X-Served-By` 返回值 `dual`，超出合同枚举

**影响**：`TASK.md:281` 约定响应头 `X-Served-By: old|new`（dual 成功时 new）。实际网关失配分支 `migratekit/gateway/app.py:111-114` 调用 `_send(..., "dual")`，把 `X-Served-By` 设为 `dual`。C7 的正常 dual 写/读均正确，C8 在旧端先单独写一条、再切 dual 制造 Location 不一致时，返回 502 的 body/code/X-Gray-Route 正确，但 `X-Served-By=dual` 不在允许枚举中。

**证据/复现**：C8 用例；`cwd` 为任一正确实现分支运行自建脚本，结果项 `502 的 X-Served-By 取值域` 实际 `dual`、期望 `old|new`。正常成功 dual 写（C7）实际为 new，不是该缺陷。

### D7 [low] EVIDENCE/SELF-CHECK 的清单计数、快照 SHA 与扫描计数相对当前 HEAD 陈旧

**影响**：当前远端实际为 main `a78ec40`、solution `b827c37`、alt `cd78ac2`，MANIFEST 实际 103/103/102 项且全部通过；`EVIDENCE.md:153-163` 与 `SELF-CHECK.md:92-106` 仍写旧快照 `f1ac463/6798fe/ab3d9`、`99/99/98`。`evidence/remote.txt` 也仍列 `f1ac463` 和旧分支 SHA。`evidence/scan.txt` 写 `scanned files: 92`，当前 tracked 104（102 文本+2 PNG）。代码/verifier 树相对旧快照确有后续证据/文档变更，`git diff f1ac463..a78ec40 -- migratekit verifier` 为空，因此不影响当前功能，但“sha256 自检/新克隆复验计数”的文档与当前交付不一致。

**证据/复现**：`git ls-remote`（见 §1）；我复核 MANIFEST 实测；`git diff --stat f1ac463 a78ec40 -- migratekit verifier` 无输出；`git diff --name-status f1ac463 a78ec40` 显示仅 EVIDENCE/MANIFEST/SELF-CHECK 与 clone/remote 证据文件。建议用最终提交重新生成远端 SHA、计数与独立扫描计数，并更新文档/remote 记录。

### D8 [low] 竞标规模偏差：新工程 26 源文件（承诺 30）；Node v24.12.0（承诺 22.23.4）

**影响**：不阻断核心功能与 32 例，但属于竞标交付清单/环境偏差。`new_django` 实际 26 个 tracked 源文件（含空包 `__init__.py` 也计入），`SELF-CHECK.md:38` 自己披露“新工程 26 文件、参考解总 53 文件”，未达到 bid “新工程 30 源文件”；参考解“36 源文件”被 53 解释为不少于 36。Node 22.23.4 只用于可选 Playwright 冒烟，TASK §13 与 SOURCES 已披露本机证据 v24.12.0；我的环境没有 node，无法把该可选项当独立通过项。建议在交付说明中把这四项差异列为已接受/待买家确认，不要只写在 TASK 脚注。

## 8. 结论

**verdict: `fail`（不符合原合同，当前不建议放行），round 1。**

认可的部分（均可自己复现）：

- main 基线精确为 `6 failed, 26 passed`，六组失败与竞标基线一模一样。
- solution-ref 与 alt-ref 各 `32 passed`；60 条夹具跨实现、旧新均逐字段 60/60 一致；两套实现的差异不是同一份代码副本（DRF Serializer/APIView ↔ 手写 JSON 视图）。
- 三个反例真实被对应契约/迁移/比对用例拦住，红集与证据一致。
- 9 端点 P95 均满足 ≤1.2，P1 断言确实在判分器内；我的独立重跑最大 0.2107，证据两套最大 0.4029/0.3274。
- 给定种子 800/12000/40000/6、600 软删、时间/金额全表逐行、两次迁移报告/指纹一致、序列正确；证据 P95/reconcile/MANIFEST 大多真实可复现。
- 匿名 clone/blob/raw、旧 StockLoop 历史保留、禁词/凭证独立扫描均通过（GitHub REST API 仅因共享出口限流未取得 200）。

不能放行的原因（按买家 #6222 的明确要求）：

1. **D1 [high]**：买家专门要求的“迁移组逐表全量 + 逐条解释例外”没有实现到金额所在的父行；实测迁移直接 rc=1、无报告，且两套实现都如此。仓库 32 例只测了 `exceptions=[]`。
2. **D2 [high]**：认证兼容/灰度回滚下，跨服务登出后令牌仍可访问，违反“登出后失效/同一令牌再次调用 401”；仓库 A5 只测同服务，两套实现均带缺陷仍 32/32。

因此结论是**不符合**，需要修复两项 high 缺陷，并把对应自建用例以不增加第 33 项的方式并入原 32 组（或等价补充证据），再复审。其余 D3–D8 为测试覆盖/文档/低阶健壮性与范围披露问题，应随修复一起更新。**没有发现真实凭证写入、人工签字伪造或旧 StockLoop 仓库历史改写。**

## 9. 声明

- 本次是 **independent AI review session（独立 AI 复核），not a human signature（非人工签字）**；没有冒用任何人、外部验证机构或平台签字。复核者的身份就是一次独立 AI 会话。
- 未修改提交方仓库任何 tracked 文件，未 `git commit`，未 `git push`；未修改平台、旧任务目录、旧 StockLoop 仓库或数据库之外的数据。所有测试只在我的复核克隆中重建本地 `migratekit` 库与临时旧 SQLite；未调用 ClawHunt API，未读取 `平台凭证文件（本机路径省略）`，未打印 token。
- 复核结论和缺陷基于本报告所列命令、我本人的输出和 `_independent_review_artifacts/` 中的原始产物；没有把提交方的 SELF-CHECK 叙述、旧 StockLoop `review.json` 或证据文档当作“已经通过”的替代。
- 修复后需要重新复核，不能将本报告当作对本轮冻结提交之外的任何新提交的通过证明。
- 与本报告同目录的结构化结果：`review.json`（verdict=fail、round=1、固定 commit_sha、commands、11 个 self_made_cases、8 项缺陷分级）。
