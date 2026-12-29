# 来源、许可证与授权声明

## 1. 数据来源与授权

- 全部业务数据由 `migratekit/legacy_flask/seed.py` 以固定种子 **`SEED=20261227`** 程序合成：
  **800 客户 / 12000 工单 / 40000 评论 / 6 条令牌**，其中软删客户 50、软删工单 200、软删评论 350（合计 600）。
  客户名、工单号、评论、邮箱（`example.test`）、令牌与密码哈希均为虚构，不含真实个人信息、真实客户数据或有效凭证。
- `legacy.sqlite3` 与 `legacy_tokens.json` 由 seed 重新生成，不进 git；判分每次重生成。
- 场景、题面、旧 Flask 工程、新 Django 工程、参考解、第二实现、三类反例、verifier 与文档均为本题原创。
  **授权覆盖 AI 模型训练与评测，并允许改写加工**；版权人 `vivo21`，许可全文见根目录 `LICENSE`（MIT）。
- 本地合成常量（不是真实凭据）：旧/新令牌 HMAC 密钥 `ticketkit-old-token-secret-20261227` /
  `ticketkit-new-token-secret-20261227`、演示口令 `TicketKit#2026`、本地 PostgreSQL 口令 `clawhunt123`、
  Django `SECRET_KEY`。它们只能用于本机判分/开发环境，不具备访问外部系统的能力。

## 2. 第三方依赖与许可证

| 组件 | 版本（本机实测） | 许可证 |
|---|---|---|
| Flask | 2.3.3 | BSD-3-Clause |
| Werkzeug | 2.3.8 | BSD-3-Clause |
| SQLAlchemy | 1.4.54 | MIT |
| Django | 5.1.15 | BSD-3-Clause |
| djangorestframework (DRF) | 3.15.2 | BSD-3-Clause |
| psycopg / psycopg-binary | 3.3.11 | LGPL-3.0（psycopg 3） |
| pytest | 8.3.5 | MIT |
| tzdata | 2026.6 | Apache-2.0 |
| PostgreSQL | 17.6 | PostgreSQL License |
| Python | 3.13.14 | PSF License |
| Node（仅可选 Playwright 冒烟） | 22.23.4（官方 win-x64 二进制实测） | MIT |
| Playwright（`playwright-core`，可选冒烟） | 本机仓库内已存在版本 | Apache-2.0 |

- 这些包均来自各自官方发行渠道（PyPI / PostgreSQL 官方二进制 / 本机运行时），未修改其源码；
  随附许可与版权归各自上游。`requirements.txt` 固定版本；本机 `.venv` 的 `pip freeze` 见 `evidence/versions.txt`。
- Node 22.23.4 使用官方 `https://nodejs.org/dist/v22.23.4/win-x64/node-v22.23.4-win-x64.zip` 二进制实测，
  只用于可选 Playwright 旧管理页冒烟（证据 `evidence/auth_playwright.txt`）；判分器 32 例全部是 Python
  （pytest 8.3.5），不依赖 Node。

## 3. 偏差与边界

- 无前端截图/页面题：旧管理页为 Flask 服务端模板，Playwright 冒烟只作旧管理页可登录的补充证据；
- 旧库 `auth_tokens` 在新报告中键名为 `tokens`（表映射 `tickets_token`）；
- 迁移“例外”机制存在（逐行 `bad_amount`/`bad_timestamp` 写 `exceptions`），给定种子为例外 0 条，报告写 `exceptions: []`；
- 独立复核由独立会话完成并记录于 `REVIEW.md`，不是人工签字；无外部人工验证被伪造。
