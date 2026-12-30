# 订单消息 #6258 证据（P1 连接策略修复）

日期：2026-12-30（Asia/Shanghai）；单号 18898；仓库 `vivo21/p18898-migratekit`。

## 修复

- 交付新服务启动入口 `migratekit/new_django/manage.py` 在 `runserver` 前调用
  `ticketnew.server_tuning.enable_tcp_nodelay()`。
- `ticketnew/server_tuning.py` 幂等包装 `WSGIRequestHandler.setup`，对每个已接受连接设置
  `TCP_NODELAY=1`；保留 Django runserver 的 HTTP/1.1 keep-alive。
- 旧服务 Werkzeug 为 HTTP/1.0（每响应后关闭连接）；新服务 HTTP/1.1 复用连接。Django 响应头/体分次写 socket，
  Linux 上未设置 `TCP_NODELAY` 时 Nagle + 延迟 ACK 会产生约 40ms 等待（买家 #6258 在 Linux ARM64 实测约 45ms）。
- 修复同步到 main、solution-ref、alt-ref、evade-1、evade-2、evade-3；`verifier/`、旧服务、原 9 端点逐项
  P95 判分与 `<=1.2` 阈值均未改动。

## 目录

- `fresh_clone/main.txt`、`solution-ref.txt`、`alt-ref.txt`、`evade-1.txt`、`evade-2.txt`、`evade-3.txt`：
  全新空目录 clone + 新建 Python 3.13.14 `.venv` + `pip install -r requirements.txt` 后的完整
  `pytest verifier -v -p no:cacheprovider` 输出；
- `fresh_clone/summary.json`、`code_commits.txt`：六分支尾行、耗时与测试时代码提交；
- `fresh_clone/manifest_check.json`：代码快照分支的 MANIFEST 校验；
- `perf/runtime_nodelay.txt`、`runtime_nodelay_alt.txt`：真实 `manage.py runserver` 接受连接时
  `NODELAY_SET ... value=1` 与同客户端 socket 复用 5 次的运行时输出；
- `perf/p1_solution_ref.txt` / `p1_alt_ref.txt`：单独运行 P1 的完整输出；
- `perf/p95_solution_ref.json` / `p95_alt_ref.json`：9 端点 old/new P95、样本量与比值；
- `tools/verify_nodelay.py`：可复现的运行时 socket 校验脚本。

## 结果

| 分支 | 尾行 | 红集 |
|---|---|---|
| main | `6 failed, 26 passed in 34.38s` | M6 A3 K7 K8 P1 P3 |
| solution-ref | `32 passed in 215.85s` | — |
| alt-ref | `32 passed in 213.50s` | — |
| evade-1 | `7 failed, 25 passed in 49.72s` | D1 D5 K1 K3 K5 P1 P2 |
| evade-2 | `6 failed, 26 passed in 216.46s` | M1 M2 M3 M4 M6 D1 |
| evade-3 | `1 failed, 31 passed in 214.87s` | D4 |

P1 单独实测：solution-ref 最大 new/old = 0.1261、alt-ref = 0.1089，9 端点全部 ≤1.2。
运行时 socket 校验：`passed=true`、5/5 响应 200、`all_http_1_1=true`、`same_client_socket_all_requests=true`、
`nodelay_setsockopt_calls=2`（均为 `value=1`）。

环境说明：以上计时在本机 Windows 11 x64、Python 3.13.14、PostgreSQL 17.6 完成；Linux ARM64 的复验由
买家执行。修复采用买家隔离容器对照中验证有效的 `TCP_NODELAY` 启用，未降低判分阈值或改判分口径。
