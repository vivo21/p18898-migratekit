# ClawHunt #18898 纠正版交付独立复核总报告（第 1 轮 fail → 第 2 轮 pass）

> **复核性质：独立 AI 复核，非人工签字（not a human signature）。** 本报告由独立 AI 会话基于合同原文、匿名克隆、实际命令与原始输出写成，不冒用任何人工、外部机构或平台签字，也不构成人工验收。
>
> **最终结论：第 2 轮 `pass`（无 high/medium 阻塞缺陷，可放行代码与判分器）。** 第 1 轮在 `a78ec40` 上因 2 high / 2 medium / 4 low 缺陷判 `fail`；提交方修复后的 `c04d59f` 已通过第 2 轮独立复核，第 1 轮 8 项全部关闭。最终文档提交须将本轮 `REVIEW-round2.md`、`review-round2.json` 与本报告原样纳入（详见 §5 集成条件）。

## 1. 两轮固定提交

| 轮次 | main | solution-ref | alt-ref | 反例 | 结论 |
|---|---|---|---|---|---|
| 第 1 轮 | `a78ec40a8cf5425ca5fd9017eb175b33664f542f` | `b827c37512bfe1f849cd9a1ca48a40ca2a9d1a02` | `cd78ac2147202eaff4aa3c121766d6069125a1ea` | evade 旧提交 | **fail**：2 high / 2 medium / 4 low |
| 第 2 轮 | `c04d59f603ec3d00a1d5fd54bbd1e5cea001e904` | `c8c97a9af1569ff31cb07009e60ce5c4ead7f94d` | `90f905cec980e826f82a6202083809f80a034389` | `498ed4a` / `11c728a` / `be10ff4` | **pass** |

第 2 轮核对了提交方声明的代码快照：main `95a4d2d503047a0cddea71332aae1b2f839578a6`、solution-ref `8a6996e6aab1d1f4eea890a545d34d8fa8c452cf`、alt-ref `8901e3d5d10a641110b5be19748536f317d98a5e`；`git diff --stat <代码快照>..<实际 HEAD> -- migratekit verifier` 均为空。旧 StockLoop 仓库 `main` 仍为 `ae4fb10a5223f2c74bde16519b1c3f89a48b28a7`，`159b07daaaba6eaed4bb0ca65855831c416015e0` 仍为其祖先；旧 review 未被冒用，旧仓库历史未改写。

第 1 轮报告原文已由提交方如实纳入 `evidence/review/REVIEW-round1.md` 与 `review-round1.json`（fail 结论、缺陷、非人工签字均保留）；本轮详细报告为独立的 `REVIEW-round2.md` / `review-round2.json`。第 1、2 轮均为独立 AI 会话复核，非人工签字。

## 2. 第 1 轮缺陷逐条关闭情况

| 第 1 轮缺陷 | 级别 | 第 2 轮复核结果 |
|---|---|---|
| D1 迁移坏父行金额异常→子行外键崩溃、无报告 | high | **已关闭**。M6 两套通过；自建 C10：坏 ticket 12000 → rc=0、4 条例外（1 bad_amount + 3 missing_parent_ticket）、PG 800/11999/39997/6；坏 customer 3 → rc=0、446 条例外、PG 799/12000/39555/6；四表 `source=imported+exceptions`，二次报告/指纹一致。另独立复现 customer 11 场景 111 条例外（1/15/49+45/1），与 `evidence/migration/exception_cascade_solution-ref.json` 完全一致。 |
| D2 灰度跨服务登出不失效 | high | **已关闭**。A5 四种组合两套通过；C4 20/20；旧/新任一端登出（含旧端登录→新端登出、迁移 old→新端登出、新端登录→旧端登出）后两端均 401；额外探测同样 401。默认不设环境变量时旧/新 `_revoked_file()` 都解析到同一 `var/revoked_jti.txt`。 |
| D3 32 例/60 夹具缺 D1/D2/DELETE 成功覆盖 | medium | **已关闭**。M6 增加坏父行级联、A5 覆盖跨服务登出、K3 增加 PATCH/DELETE 成功与软删后 404/include_deleted、K4/K8 增加 Unicode 伪数字；仍为 10 文件 32 例。60 夹具扩至 stats/customers/comments/customer detail/PATCH/DELETE，`--group all --strict` 两套均 60/60。 |
| D4 `REVIEW.md` 缺位却预称已兑现 | medium | **已关闭（第 1 轮范围）**。第 1 轮 fail 报告已真实进入 `evidence/review/`，文档明确写 fail→修复→第 2 轮，未删历史。最终 `REVIEW.md` 与本轮 r2 文件须在最终文档提交中补齐（§5）。 |
| D5 Unicode 伪数字参数 500 | low | **已关闭**。C1 30/30：`page=²`、`page_size=²`、`customer_id=²`、`ids=²` 旧/新均 422 JSON 指定 fields；K4/K8 也通过。 |
| D6 dual 失配 502 的 `X-Served-By=dual` 超枚举 | low | **已关闭**。C8 3/3：502 `dual_write_mismatch`、X-Gray-Route=dual、`X-Served-By=new`。 |
| D7 MANIFEST/快照/scan 陈旧 | low | **已关闭**。当前 MANIFEST 实际 main 111、solution-ref 111、alt-ref 110 项（evade 各 71），逐项 sha256 全部通过；SELF-CHECK §9 计数与实际一致；代码快照 diff 为空。我独立扫描当前 110 个 tracked 文本，禁词/凭证形态 0 命中。`evidence/scan.txt` 的 103 与全量文本 110 口径不同，见 §4 非阻塞说明。 |
| D8 新工程 26 文件、Node v24 偏差 | low | **已关闭**。new_django 实际 31 源文件、alt-ref 30（少 serializers.py）；新增模块均有实际 import。`evidence/versions.txt` 写 Node v22.23.4 官方 win-x64，`auth_playwright.txt` 为 ok=true；我的环境没有 node，未独立重跑可选 Playwright。 |

## 3. 第 2 轮实际复跑与关键证据

命令均在对应克隆根目录、Python 3.13.14 + `requirements.txt` 新建 venv 中串行运行，端口 9001/8216/8217 结束后均释放。

| 对象 | 原始尾行 | 红集 |
|---|---|---|
| main @c04d59f | `6 failed, 26 passed in 45.48s` | M6、A3、K7、K8、P1、P3（即契约 2/8、迁移 1/6、认证 1/5、双跑 0/5、灰度 0/4、性能回归 2/4 失败） |
| solution-ref @c8c97a9 | `32 passed in 282.56s (0:04:42)` | 无 |
| alt-ref @90f905c | `32 passed in 251.79s (0:04:11)` | 无 |
| evade-1 @498ed4a | `7 failed, 25 passed in 66.65s (0:01:06)` | D1、D5、K1、K3、K5、P1、P2 |
| evade-2 @11c728a | `6 failed, 26 passed in 255.31s (0:04:15)` | M1、M2、M3、M4、M6、D1 |
| evade-3 @be10ff4 | `1 failed, 31 passed in 215.08s (0:03:35)` | D4 |

其他关键复跑：

- **自建边界套件**（两套正确实现各一次）：10 组、**115 个检查**全部通过（10/10 组）。包括四种 Unicode 参数、旧/新令牌与过期/撤销/篡改、三类跨服务登出、灰度双写/回滚/会话、502 头、坏 ticket/customer 父行级联例外及二次幂等、DELETE 后普通读 404 / include_deleted / 批量顺序、12 业务+2 认证接口矩阵。
- **60 条夹具 all strict**：solution-ref 与 alt-ref 均 `{"equal":true,"total":60,"equal_count":60,"diffs":[]}`。我另独立抓取两套响应：solution↔alt 的 new/old 均 60/60 一致，各套 old↔new 均 60/60，diff_rows=[]。
- **迁移新鲜对平**：两套 `reconcile.py` 均 rc=0，all_pk=True、all_soft=True、两次报告一致、全表指纹一致、exceptions=[]；800/12000/40000/6、软删 50/200/350+撤销 1、时间差异 0、金额求和相等。报告四文件 SHA-256 仍一致（`65e1e9f8...`）。
- **P1 新鲜重跑（两套）**：均通过，9 端点全部 status=200；PATCH 两侧 5 轮、n=200。9 端点 new/old 比值如下，最大分别为 **0.1694 / 0.1608**，全部 ≤1.2：

| 端点 | solution-ref 比值 | alt-ref 比值 |
|---|---:|---:|
| GET /api/health | 0.0270 | 0.0137 |
| GET /api/tickets | 0.0197 | 0.0148 |
| GET /api/tickets/{id} | 0.1694 | 0.1139 |
| GET /api/tickets/batch | 0.1131 | 0.0709 |
| GET /api/tickets/{id}/comments | 0.1441 | 0.1608 |
| GET /api/customers | 0.0574 | 0.0460 |
| GET /api/customers/{id} | 0.1106 | 0.1546 |
| GET /api/stats/overview | 0.0256 | 0.0204 |
| PATCH /api/tickets/{id} | 0.0631 | 0.0643 |

提交方 `evidence/perf` 两套最大比值 0.2142 / 0.2503，我逐项核对状态、样本量/轮次和 9 端点比值，均全部 ≤1.2。判分器仍对逐端点比值 `<=1.2` 硬断言，未使用查询条数替代；新采样协议（重端点 100、轻端点 250、PATCH 5 轮×40 取中位 P95）在 TASK/README 明示，阈值未降低。

- **反例**：三个 evade 实际红集与提交方 `evidence/runs` 一致（4~6 文件分别为 7F/6F/1F）。
- **匿名访问**：匿名 clone/ls-remote 的 main、solution-ref、alt-ref、evade 三支均成功；GitHub repo、blob `TASK.md`、raw `TASK.md`、API repo、API commit `c04d59f` 本轮均返回 **200**。
- **安全性**：我独立扫描 main 112 个 tracked（110 文本+2 PNG），禁词/凭证形态/凭证文件名均 0 命中；MANIFEST 111/111、solution 111/111、alt 110/110 均无坏项。
- **工作树**：六分支 `git status` 均干净；我未写入提交方仓库的 tracked 文件、未 commit/push。

## 4. 新发现与非阻塞事项

1. **L1 [low，文档] C08 被描述为“DELETE 成功”，实际是 404。** `TASK.md:271`、`EVIDENCE.md:106` 写 create 组含“DELETE 成功”；实际 C08 是 `DELETE /api/tickets/11999`，11999 属于种子软删工单，旧/新均按合同 404 `工单不存在`。K3 已覆盖新服务 DELETE 成功，我也独立对比了旧/新成功 DELETE（id 12001，双方 200、归一化相同）。建议修正文案（“已软删 DELETE 404”或换未软删 id）；不阻断。
2. **L2 [说明，非缺陷] `evidence/scan.txt` 计数 103 与全量文本 110 不同。** 提交方未附扫描脚本，无法确认其排除口径；按常见“跳过 4 个 UTF-16 日志、2 个隐藏点文件、MANIFEST 1 个”的口径恰为 103，不能据此认定陈旧或漏扫。我独立扫描全部 110 文本 0 命中，未发现凭证/禁词；仅建议最终文档注明口径。
3. **L3 [process，非缺陷] 本轮 `REVIEW-round2.md`/`review-round2.json` 与最终 `REVIEW.md` 尚未写入 `c04d59f` 树中。** 第 1 轮 fail 报告已在 `evidence/review/`；提交方在派单消息中已明确第 2 轮报告将写入最终 `REVIEW.md`。放行条件是提交方在最终文档/证据提交中原样纳入本轮三份文件，且在纳入前不要声称最终复核文件已入库。
4. **限制：** 本机没有 node，未独立重跑可选 Playwright（Node 22.23.4）脚本；证据文件与版本已核对，32 例中的 P4 HTTP 登录独立通过。

## 5. 结论与放行意见

**最终结论：`pass`（第 2 轮通过），第 1 轮 fail 已修复并保留历史。**

- 主体判分：main `6 failed, 26 passed` 的红集与第 1 轮/竞标完全一致；solution-ref、alt-ref 各 `32 passed`；三个反例分别被对应用例拦住。
- 第 1 轮 8 项缺陷全部关闭：两项 high 修复均有两套实现的直接行为、原 32 例和自建边界检查支撑；原有正常路径未回归（32 例固定顺序中 test_03 的 A5 之后 test_04 的 G4 仍通过，全员 32/32）。
- 性能、迁移、双跑、清单、匿名访问与旧仓库历史均已独立复核；没有 new high/medium 阻塞缺陷。
- 放行条件：提交方将本轮 `REVIEW-round2.md`、`review-round2.json`、最终 `REVIEW.md` 原样纳入最终文档/证据提交；建议顺手修正 L1 的 C08 文案并注明 L2 的扫描计数口径。

## 6. 声明

- **独立 AI 复核，非人工签字。** 不冒用任何人工、外部机构或平台签字。
- 未修改提交方仓库任何 tracked 文件，未 git commit/push；未修改平台、旧任务目录、旧 StockLoop 仓库；所有写入仅在独立复核目录。测试只重建本地 `migratekit` 库和临时 SQLite。
- 未调用 ClawHunt API，未读取 `平台凭证文件（本机路径省略）`，未打印 token。
- 结论基于我的匿名克隆、实际命令、原始输出和本轮自建用例；没有把提交方 SELF-CHECK/证据文档或旧 StockLoop review 当作通过替代。
- 本报告仅对 `c04d59f` 及上述代码快照有效，不自动覆盖未来提交。详细逐项记录见 `REVIEW-round2.md`，机器可读结果见 `review-round2.json`。

## 7. 订单消息 #6258：P1 连接策略修复与 AC3 状态（2026-12-30）

- **P1 连接策略修复（交付的服务启动方式）**：买家在 Linux ARM64、Python 3.13.18、PostgreSQL 17.6 上复验
  `ff26982f33e1` 时，两套实现各有 7/9 个端点 P95 超过 1.2 倍；根因是旧服务 Werkzeug dev server 为
  HTTP/1.0（每个响应后关闭连接），新服务 Django runserver 为 HTTP/1.1 keep-alive（复用连接），而 Django
  响应头/响应体分多次写 socket，在 Linux 上未设置 `TCP_NODELAY` 时 Nagle 与对端延迟 ACK 叠加产生约 45ms 等待。
  本次在交付的新服务启动入口 `migratekit/new_django/manage.py` 中，于 `runserver` 前调用
  `ticketnew.server_tuning.enable_tcp_nodelay()`，在 `WSGIRequestHandler.setup()` 中对每个已接受连接设置
  `TCP_NODELAY=1`；保留 HTTP/1.1 keep-alive。旧服务、判分器断言、原 9 端点逐项判分和 `<=1.2` 阈值均未改动。
  修复已同步到 main、solution-ref、alt-ref、evade-1、evade-2、evade-3 六个分支；全新环境复验与 P95 实测见
  `EVIDENCE.md` §10 与 `evidence/msg6258/`。
- **两轮独立 AI 复核的适用范围**：本报告 §1–§6 的两轮复核针对修复前代码快照（`a78ec40`/`c04d59f` 等），
  属于独立 AI 技术复核、不是人工签字，也不是对本次连接策略修订版的真人工程师设计复核。
- **AC3 独立工程师设计复核状态：待完成（需真人独立工程师）。** 截至本消息，仍未取得非本交付作者的独立工程师
  对修订版提交的设计复核意见。需要工程师复核的范围：`verifier/` 10 文件 32 例的独立设计（迁移 6、双跑 5、
  认证 5、灰度 4、契约 8、性能回归 4），覆盖功能与回归、正确性检查、原 9 端点逐项 P95≤1.2 与 50 并发，
  以及本次连接策略修复（`manage.py` + `ticketnew/server_tuning.py`）；交付脱敏角色、日期、范围、发现和结论。
  在收到真人工程师书面意见前，本文件如实标记为待人工复核，不以 AI 自审或从前的 AI 复核冒充人工复核。
