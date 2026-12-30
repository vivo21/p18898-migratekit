# ticketkit —— 工单系统从 Flask 2.3 + SQLAlchemy 1.4（SQLite）迁移到 Django 5.1 + DRF 3.15（PostgreSQL）

> 题包版本：2026-12-30 · 单号 18898 · 数据全部合成（SEED=20261227）。
> 本文是做题者的**唯一契约**；`verifier/`、`migratekit/legacy_flask/`、`migratekit/golden/` 为只读判分资产，不得修改。
> 本题是「重构迁移」方向的全栈后端题：旧服务是 Flask 2.3 单体（`legacy_flask/`），
> 新工程是 Django 5.1 + DRF 3.15 半成品（`new_django/`），还缺认证兼容、全量幂等迁移、双跑比对器与灰度网关。

## 1. 背景与范围

旧工单系统已经服务客户多年，12 个 HTTP 接口的字段命名与分页结构被客户系统直接依赖；它跑在 SQLite 上，
金额与时间存成混乱文本、软删用 0/1、密码哈希是 Werkzeug 格式、令牌是 `old.` 前缀自签名。
现在要在**不改旧接口契约**的前提下迁到 Django 5.1 + DRF 3.15 + PostgreSQL 17：

- 12 个业务接口逐字段冻结，状态码、错误结构、分页结构、创建返回的 `Location` 头都保持一致；
- 旧库 800 客户 / 12000 工单 / 40000 评论 / 6 条令牌**全量**迁入 PostgreSQL，主键保持、软删保留、
  金额转整数分、时间统一 UTC、重复执行幂等，逐条列明例外（给定种子为例外 0 条）；
- 旧 `old.` 令牌与迁移来的令牌继续可用；新登录签发 `new.` 令牌；旧 Werkzeug 密码哈希在首次登录成功后
  透明升级为 Django PBKDF2；过期、篡改、撤销、登出后一律 401；
- 旧/新服务用同一批 60 条请求夹具双跑，归一化后**逐字段**一致（不能只比状态码）；
- 灰度网关按接口在 `old` / `new` / `dual` 之间切换：按接口切新、双写期间两边一致、
  切回旧服务不丢数据、切换后旧/新会话语义不被切断；
- 9 个端点分别测旧服务与新服务的 P95，**逐端点 new/old ≤ 1.2**，性能断言写进判分器（不是查询条数）。

判分入口是 `verifier/run.sh`，共 10 个文件、32 个用例（6 组）。

## 2. 环境与启动

| 组件 | 版本（本机实测，见 `evidence/versions.txt`） |
|---|---|
| Python | 3.13.14（虚拟环境 `.venv`） |
| Flask | 2.3.3 |
| Werkzeug | 2.3.8 |
| SQLAlchemy | 1.4.54 |
| Django | 5.1.15 |
| djangorestframework | 3.15.2 |
| psycopg | 3.3.11（psycopg[binary]） |
| pytest | 8.3.5 |
| tzdata | 2026.6 |
| PostgreSQL | 17.6，`127.0.0.1:5433`，库名 `migratekit` |
| Node（仅可选 Playwright 冒烟） | 22.23.4（官方 win-x64 二进制实测；判分主流程为 Python） |

- 数据库口令 `clawhunt123` 是本地合成开发常量（不是真实凭证）；连接参数可用
  `MIGRATEKIT_DB_HOST / PORT / USER / PASSWORD / NAME` 覆盖。
- 固定时钟：设置 `TICKETKIT_CLOCK=2026-12-30T00:00:00Z` 后，所有写入时间、登录过期时间、双跑创建时间可复现。
  判分器固定该值；不设置时取当前 UTC 秒级时间。
- 依赖只有 `requirements.txt` 八项；虚拟环境 `.venv` 已装好（不进 git）。
- 三个服务与端口：
  - 旧服务 `python migratekit/legacy_flask/run.py`（或在该目录 `flask --app app run --port 9001`）→ 9001；
  - 新服务 `python manage.py runserver 127.0.0.1:8216 --noreload`（工作目录 `migratekit/new_django/`）→ 8216；
  - 灰度网关 `python -m migratekit.gateway.app`（工作目录仓库根）→ 8217。
- 连接策略（启动方式已内置，性能契约的一部分）：
  - 旧服务 Werkzeug 2.3 dev server 的协议版本是 `HTTP/1.0`，每个响应后关闭连接；
  - 新服务 Django 5.1 runserver 的协议版本是 `HTTP/1.1`，同一客户端持久连接被复用；
  - 新服务启动入口 `migratekit/new_django/manage.py` 在 `runserver` 前调用
    `ticketnew.server_tuning.enable_tcp_nodelay()`，在 `WSGIRequestHandler.setup()` 中对每个已接受连接
    设置 `TCP_NODELAY=1`。Django 的响应头与响应体分多次写 socket；在 Linux 上若未设置 `TCP_NODELAY`，
    会与对端延迟 ACK 叠加产生约 40ms 等待。保留 HTTP/1.1 keep-alive、消除分段等待；
  - 数据库连接为 `CONN_MAX_AGE=None`（Django 持久连接）、`CONN_HEALTH_CHECKS=False`，与 HTTP 连接策略相互独立；
  - 判分器 `verifier/tools.py::bench_all` 对每个服务复用 HTTP/1.1 持久连接并逐端点比较 P95，
    原 9 端点与 `<=1.2` 阈值保持不变。
- 判分流程（`verifier/harness.py` 自动执行）：
  1. 重建 `migratekit` 库；
  2. 运行 `migratekit/legacy_flask/seed.py` 重新生成旧 SQLite 与 `legacy_tokens.json`；
  3. `manage.py migrate --noinput`；
  4. `manage.py migrate_legacy`（全量迁移，stdout 最后一行是 JSON 报告）；
  5. 起旧服务 9001、新服务 8216、网关 8217；
  6. 按固定顺序跑 6 个测试文件、32 个用例（见 §10）。
- 手工复现同一环境（Python 用 `.venv` 内的解释器）：

```
python migratekit/legacy_flask/seed.py
cd migratekit/new_django && python manage.py migrate --noinput && python manage.py migrate_legacy
python migratekit/legacy_flask/run.py
python manage.py runserver 127.0.0.1:8216 --noreload
cd ../.. && python -m migratekit.gateway.app
```

- 依赖只有 PostgreSQL 17.6 在 5433 端口运行；不需要 Redis、消息队列或前端构建。

## 3. 数据模型与种子

旧库表（SQLite，`legacy.sqlite3`，由 `seed.py` 以 `SEED=20261227` 确定性生成并 `VACUUM`）：

| 旧表 | 行数 | 关键列 |
|---|---|---|
| `customers` | 800 | id, code, name, email, role, tier, `credit_text`（金额文本）, `created_text`（混合时间文本）, is_deleted, password_hash |
| `tickets` | 12000 | id, ticket_no, customer_id, subject, description, status, priority, `amount_text`, `created_text`, `updated_text`, is_deleted |
| `comments` | 40000 | id, ticket_id, author_id, body, is_internal, `created_text`, is_deleted |
| `auth_tokens` | 6 | jti(PK), customer_id, kind(old/new), issued_text, expires_text, revoked_text |

- 软删：客户 id 751–800（50 条）、工单 id 11801–12000（200 条）、评论 id 39651–40000（350 条），
  合计 **600** 条软删记录；软删是业务状态，必须保留、不得丢弃。
- 账号：id=1 管理员 `admin@example.test`；id=2–10 坐席 `agent00NN@example.test`；
  id=11–800 客户 `customer00NN@example.test`；统一合成演示口令 `TicketKit#2026`。
  密码哈希为确定性 Werkzeug 格式 `pbkdf2:sha256:1000$<salt>$<hex>`。
- 令牌（合成密钥，见 `config.py`/`authlib.py`，非真实凭据）：
  `admin_old`/`customer_old`（旧令牌有效）、`agent_new`（新格式）、`expired_old`/`expired_new`（已过期）、
  `revoked_old`（已撤销）。`legacy_tokens.json` 只在 seed 后生成（不进 git）。
- 金额文本三种写法（`¥1,234.56` / `1,234.56` / `1234.56`），迁移与旧接口都解析为整数分；
  工单状态 `open/pending/resolved/closed`，优先级 `low/normal/high/urgent`。

目标 PostgreSQL 表（Django 模型 `tickets/models.py`，表名 `tickets_*`）：

| 表 | 关键列与约束 |
|---|---|
| `tickets_customer` | id(PK 保持), code, name, email, role, tier, `credit_cents`(bigint), `created_at`(timestamptz), is_deleted(bool), password_hash |
| `tickets_ticket` | id(PK 保持), ticket_no(unique), customer_id(FK), subject, description, status, priority, `amount_cents`(bigint), created_at, updated_at, is_deleted |
| `tickets_comment` | id(PK 保持), ticket_id(FK), author_id(FK), body, is_internal, created_at, is_deleted |
| `tickets_token` | jti(PK 保持), customer_id(FK), kind, issued_at, expires_at, revoked_at(nullable) |

- 金额列必须 `bigint`，时间列必须 `timestamp with time zone`（UTC）；序列在迁移后重置为 `MAX(id)+1` 且 `is_called=false`。

## 4. HTTP 契约（12 个业务接口 + 2 个认证接口）

所有响应为 JSON（UTF-8）。下面「业务接口」共 12 个（方法+路径计）。错误体统一为：

```json
{"error":{"code":"<code>","message":"<中文说明>"}}
```

422 校验错误多一个 `fields` 对象：`{"error":{"code":"validation_error","message":"请求校验失败","fields":{"<字段>":"<中文消息>"}}}`。

| 码 | 状态 | message |
|---|---|---|
| `bad_request` | 400 | `请求体不是有效的 JSON` / `请求体必须是 JSON 对象` |
| `unauthorized` | 401 | `认证凭据无效` / `邮箱或密码错误` |
| `forbidden` | 403 | `无权执行此操作` |
| `not_found` | 404 | `工单不存在` / `客户不存在` / `接口不存在` |
| `method_not_allowed` | 405 | `方法不允许` |
| `validation_error` | 422 | `请求校验失败` |
| `unavailable` | 503 | `服务未就绪`（仅基线健康检查未接线时出现） |
| `internal_error` | 500 | `服务器内部错误` |

### 4.1 鉴权规则

除 `GET /api/health` 与 `POST /api/auth/login` 外，全部接口要求 `Authorization: Bearer <token>`；
缺失/无效/过期/被撤销/登出后 → 401 `unauthorized`（message=`认证凭据无效`）。
角色：`admin`、`agent`（合称员工 staff）、`customer`。

### 4.2 业务接口逐个定义

**① GET /api/health**（公开）
200 `{"status":"ok","service":"ticketkit","version":"1.0"}`；其余方法 405。

**② GET /api/tickets**（任意已认证用户）
查询参数：`page`（≥1 整数，默认 1；0/负数/非整数 → 422 `page 必须为正整数`）、
`page_size`（1–100 整数，默认 20；否则 422 `page_size 必须在 1 到 100 之间`）、
`status`（open/pending/resolved/closed；否则 422 `status 必须是 open、pending、resolved 或 closed`）、
`priority`（low/normal/high/urgent；否则 422 `priority 必须是 low、normal、high 或 urgent`）、
`customer_id`（正整数；否则 422 `customer_id 必须为正整数`）、
`q`（对 subject、ticket_no 做不区分大小写包含匹配；长度 >100 → 422 `q 最长 100 个字符`）、
`include_deleted`（`true|false`；否则 422 `include_deleted 必须是 true 或 false`；`true` 仅 staff，否则 403）。
成功 200 信封固定 4 键：`{"items":[...],"total":N,"page":P,"page_size":S}`；
排序 `created_at DESC, id DESC`；默认排除软删工单。
列表项固定 11 键：`id, ticket_no, customer_id, customer_name, subject, status, priority, amount_cents, created_at, updated_at, comment_count`；
`comment_count` 只计未软删评论（`tickets_comment.is_deleted=false`）。

**③ POST /api/tickets**（任意已认证用户）
JSON 对象字段：`customer_id`（正整数，须为未软删客户）、`subject`（非空字符串 1–120）、
`description`（非空字符串 1–2000）、`priority`（4 值之一）、`amount_cents`（非负整数，上界 `100000000000`）。
字段校验消息：`<field> 必填`；`customer_id 必须为正整数`；`客户不存在`；
`主题必须为 1 到 120 个字符`；`描述必须为 1 到 2000 个字符`；
`优先级必须是 low、normal、high 或 urgent`；`金额必须为非负整数（分）`。
成功 **201**，响应体为详情 14 键（`status` 固定 `open`、`comment_count=0`、`is_deleted=false`），
并带 `Location: /api/tickets/<id>`；`ticket_no = "T2026-%05d" % id`。

**④ GET /api/tickets/<id>**（任意已认证用户）
可选 `include_deleted=true`（仅 staff，否则 403；非法值 422）。
成功 200 详情固定 14 键：
`id, ticket_no, customer_id, customer_name, customer_email, subject, description, status, priority, amount_cents, created_at, updated_at, comment_count, is_deleted`；
不存在或已软删（且未 include_deleted）→ 404 `工单不存在`。

**⑤ PATCH /api/tickets/<id>**（仅 staff，否则 403）
JSON 对象可含 `status`、`priority` 至少一个；都缺 → 422 `fields.body = 至少提供 status 或 priority 之一`；
值合法性同上（422）；不存在/已软删 → 404；成功 200 返回更新后的详情 14 键，`updated_at` 取当前时钟；
未知字段忽略。员工校验先于工单查询（非员工一律 403）。

**⑥ DELETE /api/tickets/<id>**（仅 staff，否则 403）
软删（`is_deleted=true`、更新 `updated_at`），成功 200 `{"id":<id>,"deleted":true}`；
不存在或已软删 → 404。

**⑦ GET /api/tickets/batch?ids=1,2,3**（任意已认证用户）
`ids` 必填：1–50 个逗号分隔的正整数；重复值保留首次出现；非法（空、0、负、非数字、空段、>50 个）→
422 `ids 必须为 1 到 50 个逗号分隔的正整数`。
成功 200 `{"items":[...],"missing":[...]}`：`items` 为未软删且存在的工单列表项（11 键），
**严格按请求 ids 顺序**；`missing` 为不存在/已软删的 id，按请求中出现顺序。

**⑧ GET /api/tickets/<id>/comments**（任意已认证用户）
工单不存在/已软删 → 404；分页参数同上；默认排除软删评论；排序 `created_at ASC, id ASC`。
成功 200 信封 4 键；评论项固定 7 键：`id, ticket_id, author_id, author_name, body, is_internal, created_at`。

**⑨ POST /api/tickets/<id>/comments**（任意已认证用户）
JSON 对象：`body` 必填且 1–2000 非空字符串（消息 `body 必填` / `评论内容必须为 1 到 2000 个字符`）；
`is_internal` 可选布尔（非法 → 422 `is_internal 必须为布尔值`）。
校验通过后工单不存在/已软删 → 404；`is_internal=true` 且非 staff → 403。
成功 **201** 评论对象 7 键 + `Location: /api/tickets/<id>/comments/<comment_id>`。

**⑩ GET /api/customers**（仅 staff，否则 403）
分页同上；默认排除软删客户；排序 `id ASC`；成功 200 信封 4 键；
客户列表项固定 9 键：`id, code, name, email, tier, credit_cents, ticket_count, open_ticket_count, created_at`。
`ticket_count` 为非软删工单数，`open_ticket_count` 为非软删且 `status=open` 的工单数。

**⑪ GET /api/customers/<id>**（任意已认证用户；customer 只能读自己，否则 403）
不存在/已软删 → 404 `客户不存在`；成功 200 = 客户 9 键 + `recent_tickets`（最近 5 条非软删工单列表项，
排序 `created_at DESC, id DESC`）。

**⑫ GET /api/stats/overview**（仅 staff，否则 403）
成功 200：
```json
{"customers":750,"tickets":11800,"comments":39650,
 "deleted_customers":50,"deleted_tickets":200,"deleted_comments":350,
 "by_status":{"open":0,"pending":0,"resolved":0,"closed":0},
 "by_priority":{"low":0,"normal":0,"high":0,"urgent":0}}
```
`customers/tickets/comments` 只计未软删；`by_status/by_priority` 只统计未软删工单。

### 4.3 认证接口（2 个，兼容性契约）

**A. POST /api/auth/login**（公开）
JSON：`email`（非空字符串，缺少 → `email 必填`，非法 → `email 必须为非空字符串`）、
`password`（非空字符串，缺少 → `password 必填`，非法 → `password 必须为非空字符串`）；其他方法 405。
成功 200：`{"token":"<new.xxx>","token_type":"Bearer","expires_at":"YYYY-MM-DDTHH:MM:SSZ","user":{"id","email","name","role"}}`；
无效凭据 401 `邮箱或密码错误`。
登录成功时若库中密码哈希是旧 Werkzeug 格式 `pbkdf2:sha256:<iters>$<salt>$<hex>`，
必须透明升级为 Django 格式 `pbkdf2_sha256$<iters>$<salt>$<base64>` 并写回；
之后旧服务也要能校验升级后的哈希（灰度回滚兼容）。

**B. POST /api/auth/logout**（已认证）
把当前令牌的 `jti` 行写 `revoked_at`（幂等），并把 `jti` 追加到**灰度共享撤销表**（`TICKETKIT_REVOKED_FILE`，
默认 `<repo>/var/revoked_jti.txt`），成功 200 `{"ok":true}`；同一令牌再次调用 → 401。
**跨服务登出**：旧/新两端任一端登出后，同一令牌在两端都必须 401（包括迁移来的 `old.` 令牌、旧服务登录签发的
`old.` 令牌、新服务登录签发的 `new.` 令牌）；两端每次校验都读取该共享撤销表。

令牌格式（旧/新共用结构，合成 HMAC 密钥）：`<kind>.<payload_b64>.<hmac_sha256_hex>`，
`kind∈{old,new}`，payload 为 `{"sub","role","email","jti","iat","exp","kind"}`。
- 校验：签名（按 kind 取对应密钥）、`payload.kind` 与前缀一致、`exp > now`、`jti` 不在共享撤销表；
- 令牌行存在性与撤销：`new.` 令牌必须在 `tickets_token` 中存在且 `revoked_at IS NULL` 且 `customer_id=sub`；
  `old.` 令牌若表中有同 `jti` 行则必须未撤销且归属一致，若表中无行（迁移后旧服务新签发）则按签名+过期放行；
- 旧服务对 `new.` 令牌同理：旧库无行时按签名+过期放行，有行时校验撤销；
- 用户必须存在、未软删，`role/email` 与 payload 一致。

## 5. 迁移规则（旧 SQLite → 新 PostgreSQL）

入口 `manage.py migrate_legacy [--legacy PATH] [--report PATH]`；stdout 最后一行输出一个 JSON 报告，`--report` 另存同内容。

- **重建式 + 幂等**：每次先 `TRUNCATE` 目标四表（`RESTART IDENTITY CASCADE`）再全量导入；重复执行报告 JSON 与四表全表指纹
  （按主键排序的整行内容 SHA-256）逐字节一致；迁移后 `tickets_customer/tickets_ticket/tickets_comment` 序列置为
  `MAX(id)+1, is_called=false`（下一次插入与旧库 `max(id)+1` 分配一致）。
- **全量**：`customers` 800、`tickets` 12000、`comments` 40000、`auth_tokens` 6（映射到 `tickets_token`），
  源表总行数 = 导入行数 + 例外数；给定种子**例外 0 条**（`exceptions: []`）。
- **主键保持**：四表新库主键集合必须与旧库完全相等，不新增、不丢失、不重排。
- **软删保留**：`is_deleted` 原样搬迁；软删客户 50、工单 200、评论 350，合计 600；`revoked_at` 非空令牌 1 条。
- **金额**：`credit_text`/`amount_text` 去 `¥/￥`、千分位逗号与空白，按十进制转整数分（最多 2 位小数）；
  `credit_cents`、`amount_cents` 为 `bigint`，与旧库逐行相等；求和进入报告 `amount_sums`。
- **时间**：`created_text/updated_text/issued_text/expires_text/revoked_text` 解析为 UTC `timestamptz`；
  无时区文本按 `+08:00` 解释，`Z` 与 `±HH:MM` 按所给偏移；全部逐行与独立 oracle 相等。
- **例外**：逐行解析失败的旧行不导入，但必须逐条写入报告 `exceptions`（`table`、`id`、`reason`：
  `bad_amount` / `bad_timestamp`）；因父行被跳过而无法导入的子行也必须逐条记录并继续迁移，不得触发外键崩溃：
  `missing_parent_customer`（工单、令牌、评论作者）、`missing_parent_ticket`（评论）、`missing_parent_author`（评论）。
  每张表满足 `source = imported + exceptions`（按表计数）；迁移命令以 0 退出并照常生成报告。
  给定种子为例外 0 条（空数组即逐条解释为“无例外”）。
- **报告键**（`json.dumps(..., sort_keys=True)`，无运行时间等非确定字段）：

```json
{"success":true,
 "source":{"customers":800,"tickets":12000,"comments":40000,"tokens":6},
 "imported":{"customers":800,"tickets":12000,"comments":40000,"tokens":6},
 "exceptions":[],
 "soft_deleted":{"customers":50,"tickets":200,"comments":350},
 "amount_sums":{"customers_credit_cents":4037371974,"tickets_amount_cents":12148273359},
 "pk_sha256":{"customers":"...","tickets":"...","comments":"...","tokens":"..."},
 "token_kinds":{"new":2,"old":4},
 "ranges":{"customers_created_at":["...","..."],"tickets_created_at":["...","..."],"comments_created_at":["...","..."]}}
```

（上面金额为给定种子实测值；`pk_sha256` 是各表按主键升序 `str(id)+"\n"` 拼接后的 SHA-256。）

## 6. 双跑比对器（`migratekit/comparer/dualrun.py`）

- 60 条请求夹具在 `migratekit/golden/requests.json`：`list` 12（含 stats / customers 列表等只读接口）、
  `detail` 12（含详情、评论列表、客户详情）、`create` 8（6 条创建 + PATCH 成功 + DELETE 已软删工单
  返回 404 的边界；DELETE 成功路径由 K3 覆盖）、
  `error` 16、`pagination` 12；写入类夹具逐条交替请求旧/新以保持两库序列同步；
  请求头中的 `${ADMIN_OLD}/${CUSTOMER_OLD}/${AGENT_NEW}` 从 `legacy_tokens.json` 解析。
- 对每条夹具分别请求旧服务与新服务（创建类逐条交替请求，保持两库序列同步），归一化后比较：
  `status`、`Content-Type` 主类型、`Location`、JSON 响应体（逐键逐值、数组按位置、长度）。
- CLI：`python -m migratekit.comparer.dualrun --group <list|detail|create|error|pagination|all> --strict
  [--old URL] [--new URL] [--json-out PATH]`；全部一致 `equal=true`、exit 0；有差异 `--strict` 时 exit 1 并给出 `diffs`。
- 离线差异检测：`--compare-files A.json B.json --strict`；A/B 为 `{"status":200,"body":{...}}`，
  只要响应体任一字段不同就必须 `equal=false` 且 `--strict` exit 1（用于拦住“只比状态码”的假比对器）。

## 7. 灰度网关（`migratekit/gateway/app.py`）

- 配置文件默认 `migratekit/gateway/gray.json`（可用 `MIGRATEKIT_GRAY_CONFIG` 覆盖），每个请求重新读取：
  `{"default":"old","routes":{"<METHOD> <归一化路径>":"old|new|dual"}}`。
- 路由键：`GET /api/tickets`、`POST /api/tickets`、`GET /api/tickets/{id}`、`PATCH /api/tickets/{id}`、
  `DELETE /api/tickets/{id}`、`GET /api/tickets/batch`、`GET|POST /api/tickets/{id}/comments`、
  `GET /api/customers`、`GET /api/customers/{id}`、`GET /api/stats/overview`、`GET /api/health`、
  `POST /api/auth/login|logout`。数字 id 以 `{id}` 表示。
- 响应头：`X-Gray-Route: old|new|dual`、`X-Served-By: old|new`（dual 写/读成功时 served_by=`new`）。
- `old`：转发旧服务；`new`：转发新服务；`dual`：GET 由新服务读；写（POST/PATCH/DELETE）依次写旧、写新，
  要求两侧状态码、响应体与 `Location` 一致；不一致返回 502
  `{"error":{"code":"dual_write_mismatch","message":"双写响应不一致"}}`（`X-Gray-Route: dual`、`X-Served-By: new`）。
- 会话：网关不改写 `Authorization`；旧/新令牌按 §4.3 互相可验，切换路由后会话不断。
- 双写期间两侧数据一致；切回 `old` 后此前双写的新建工单/评论在旧库可见，不丢数据。

## 8. 性能契约（P95，逐端点，写进判分器）

- 9 个基准端点（`verifier/tools.py::BENCH_ENDPOINTS`）：
  `GET /api/health`、`GET /api/tickets?page=1&page_size=20`、`GET /api/tickets/1`、
  `GET /api/tickets/batch?ids=1,2,3,4,5`、`GET /api/tickets/1/comments?page=1&page_size=20`、
  `GET /api/customers?page=1&page_size=20`、`GET /api/customers/11`、`GET /api/stats/overview`、
  `PATCH /api/tickets/1 {"priority":"normal"}`。
- 方法：同一台机器，旧 9001 / 新 8216；客户端对每个服务复用 HTTP/1.1 持久连接，nearest-rank 取 P95
  （`sorted[ceil(0.95*n)-1]`）。采样：`GET /api/tickets`、`GET /api/customers`、`GET /api/stats/overview`
  各 20 预热 + 100 次；`GET /api/health`、`GET /api/tickets/{id}`、`GET /api/tickets/batch`、
  `GET /api/tickets/{id}/comments`、`GET /api/customers/{id}` 各 20 预热 + 250 次；
  `PATCH /api/tickets/{id}` 采用 5 轮独立样本 ×（10 预热 + 40 次），取 5 轮 P95 的中位数以抑制单次系统抖动。
  记录的原始文件含 old/new 的 status、p50/p95/mean/min/max、轮次 P95（PATCH）与逐端点比值。
- 硬性断言：**每个端点 new_p95 / old_p95 ≤ 1.2**；不是查询条数，也不能用查询条数替代。
- 连接策略与判分口径：旧服务 `HTTP/1.0` 每响应关闭，新服务 `HTTP/1.1` keep-alive 复用连接；
  新服务启动时对每个已接受连接设置 `TCP_NODELAY=1`（`ticketnew/server_tuning.py`，由 `manage.py runserver`
  启动路径调用），避免 Linux Nagle + 延迟 ACK 让响应头/响应体的分段写出多等约 40ms。
  判分器仍按上面 9 个端点逐项测 new/old P95 比值并逐项断言 `<=1.2`，端点、采样与阈值都不变；
  连接策略属于交付服务启动方式，不能用降低判分标准、放宽阈值或改成查询条数来替代。
- 性能/回归组另含：50 并发（独立连接、真实线程）请求全部 200 且分页结构正确、健康检查 200、
  旧管理页 `/admin` → 表单登录 → `/admin/dashboard` 200 且含“旧管理后台 / 工单”。

## 9. 基线缺陷（`main` 半成品，恰好 5 处 → 6 个用例红）

| 编号 | 位置 | 缺陷 | 红的用例 |
|---|---|---|---|
| B1 | `tickets/views.py` `BaseAPIView.http_method_not_allowed` | 405 文案为英文 `Method Not Allowed` | K7 |
| B2 | `tickets/views.py` `TicketBatchView.get` | 批量结果按 id 升序、missing 也排序，未保持请求顺序 | K8 |
| B3 | `tickets/migration.py` | 迁移前不清空目标表，二次执行主键冲突 | M6 |
| B4 | `tickets/authlib.py` `upgrade_if_needed` | 登录成功不升级旧 Werkzeug 哈希 | A3 |
| B5 | `tickets/views.py` `health` | 健康检查未接线，返回 503 `服务未就绪` | P1（端点自检）、P3 |

基线其余 26 例全部通过：契约 6/8、迁移 5/6、认证 4/5、双跑 5/5、灰度 4/4、性能回归 2/4。

## 10. 判分器与 32 例映射

`verifier/` 共 **10 个文件**：`run.sh`、`harness.py`、`conftest.py`、`tools.py`、6 个测试文件。
判分只走 `manage.py`、HTTP 与 psycopg 直查，**不 import 被测应用模块**。

| 组 | 文件 | 用例数 | 用例 |
|---|---|---|---|
| m 迁移 | `test_01_migration.py` | 6 | m1 逐表全量行数；m2 主键集合全量相等+金额求和；m3 软删全量保留；m4 时间 UTC 全表逐行；m5 金额整数分全表逐行；m6 二次执行幂等（报告+全表指纹+序列）+ 坏父行例外级联逐条解释（不因外键崩溃、每表 source=imported+exceptions、迁移可完成） |
| d 双跑 | `test_02_dualrun.py` | 5 | d1 列表类 12 条（含只读 stats/customers 等）；d2 详情类 12 条（含详情/评论/客户详情）；d3 写操作类 8 条（6 创建+PATCH+DELETE）；d4 错误类 16 条+比对器字段差异辨别力；d5 分页 12 条 |
| a 认证 | `test_03_auth.py` | 5 | a1 旧 token 通过；a2 新 token 通过；a3 旧哈希透明升级（并回滚可验）；a4 过期/撤销/篡改/畸形拒绝；a5 登出失效（含四种跨服务登出组合） |
| g 灰度 | `test_04_gray.py` | 4 | g1 按接口切新；g2 切回旧不丢数据；g3 双写期间两侧一致；g4 切换后会话不断 |
| k 契约 | `test_05_contract.py` | 8 | k1 列表分页结构；k2 详情 14 键；k3 创建 201+Location 及 PATCH/DELETE 成功路径；k4 422 结构与伪数字 422；k5 403；k6 404；k7 405；k8 批量参数、顺序与伪数字 422 |
| p 性能回归 | `test_06_perf_regression.py` | 4 | p1 9 端点 P95≤1.2；p2 50 并发无错；p3 健康检查 200；p4 旧管理页可登录 |

固定执行顺序：`test_01_migration` → `test_02_dualrun` → `test_03_auth` → `test_04_gray` → `test_05_contract` → `test_06_perf_regression`
（迁移组先跑保证干净库绝对数；双跑组在写入前保持两库序列同步；灰度组在契约写入前完成）。

## 11. 验收判据（对应工单 5 条 AC 与竞标 12 项交付物）

1. **题包完整**：TASK.md、trajectory.md（3 轮）、migratekit（旧 Flask 工程 + 新 Django 工程 + golden 60 夹具 +
   迁移脚本 + 双跑比对器 + 灰度网关）、solution/fix.patch、alt/fix.patch、verifier 10 文件 32 例、run.sh、
   SOURCES.md、EVIDENCE.md、SELF-CHECK.md、MANIFEST.sha256。
2. **环境独立启动稳定复现**：`verifier/run.sh` 一键重建库、起三服务、跑 32 例；`.venv` 按 `requirements.txt` 可重建。
3. **verifier 独立设计**：覆盖功能、迁移、认证、双跑、灰度、性能与回归，含正确性、P95 性能与并发；
   P95 断言写进判分器，不拿查询条数替代。两轮独立 AI 复核属于技术复核，不等于独立工程师设计复核；
   AC3 要求的独立工程师设计复核需由真人工程师对修订版提交完成，脱敏角色、日期、范围、发现与结论见
   `REVIEW.md` 的 AC3 状态说明（未取得前如实标记为待完成，不伪造人工复核）。
4. **区分度**：基线与三类规避样本不通过；两套机制不同的正确实现均 32/32 且 60 条夹具响应逐字段一致。
5. **来源与授权**：SOURCES.md 列许可证、合成数据与授权范围；LICENSE 为 MIT（版权人 vivo21）。

## 12. 已知取舍与边界

- 无前端页面（本题是后端迁移题；旧管理页为 Flask 服务端模板，工单未点名页面/截图）。
- `auth_tokens` 迁移后 6 行；旧服务在迁移后新签发的 `old.` 令牌、新服务新签发的 `new.` 令牌在对方库中可能没有行，
  按 §4.3 的灰度会话规则以签名+过期放行；已在源库存在的同 `jti` 行仍按撤销状态校验；
  登出通过两端共享的撤销表（`var/revoked_jti.txt`）保证跨服务立即失效（同一台机器/同一灰度环境）。
- 迁移例外：坏父行被跳过时，引用它的子行不导入但逐条记 `missing_parent_*` 原因；不会静默丢行，也不会在给定种子产生例外。
- 旧服务列表/统计/客户接口保留历史 N+1 与 Python 排序（这是旧实现），新实现通过
  `select_related`/`annotate`/聚合与 `CONN_MAX_AGE=None` 持久连接达到 P95 要求。
- 双写只发生在网关 `dual` 模式；`old`/`new` 直连不做双写（题面范围内）。
- 判分器端口固定 9001/8216/8217 与 PostgreSQL 5433；端口占用会在 setup 阶段明确报错。

## 13. 来源、授权与偏差声明

- 数据全部为程序合成（`SEED=20261227`），客户名、工单号、评论、邮箱、令牌均为虚构；不含真实个人信息、
  生产数据或有效凭证。`config.py`/`authlib.py` 内的 HMAC 密钥、演示口令、本地 PostgreSQL 口令 `clawhunt123`
  都是本地合成常量，不是任何真实系统的凭据。
- 场景、代码、判分器为本题原创；授权覆盖 AI 模型训练与评测并允许改写加工；许可全文见根目录 `LICENSE`
  （MIT，版权人 `vivo21`）。第三方依赖许可证见 `SOURCES.md`。
- 偏差与规模：旧库表名 `auth_tokens` 在报告中键名为 `tokens`；`sqlite3` 旧库与 `legacy_tokens.json` 不进 git，由 `seed.py` 重建；
  新工程源文件 32 个（alt-ref 因不含 `serializers.py` 为 31），旧工程 20 个，参考解分支共 59 个源文件（≥竞标写的 36）。
  Node 22.23.4 为官方 win-x64 二进制，仅用于可选 Playwright 旧管理页冒烟（`evidence/auth_playwright.txt`）；32 例判分全部是 Python。
- 独立复核：第 1 轮独立 AI 复核（非人工签字）判 fail 并给出 2 high / 2 medium / 4 low；本轮已修复并纳入原 32 例
  （见 `REVIEW.md` 与 `evidence/review/`）。第 1 轮发现与修复：迁移坏父行级联（`missing_parent_*` 逐条记录、不崩溃）、
  跨服务登出共享撤销表、A5/M6/K3/K4/K8 补强、502 的 `X-Served-By` 收口为 `old|new`、伪数字 422、性能采样抗抖动、
  文档与 MANIFEST 刷新。第 2 轮复审结论：**pass**（独立 AI 会话复跑 main 6F/26P、solution-ref/alt-ref 32P、
  evade-1/2/3 红集一致、P1 重跑通过、自建 10 组 115/115 检查通过、8 项缺陷全部关闭；详见 `REVIEW.md`）。
  独立工程师设计复核（AC3）：截至订单消息 #6258，两轮独立 AI 复核已完成，但真人独立工程师对修订版提交的
  设计复核尚未取得；该项需要真人工程师完成，AI 不以自审冒充，状态如实记为待人工复核。
- 订单消息 #6258 的 P1 连接策略修复：新服务启动入口 `manage.py` 在 `runserver` 前调用
  `ticketnew.server_tuning.enable_tcp_nodelay()`，对每个已接受连接设置 `TCP_NODELAY=1`；保留 Django
  runserver 的 HTTP/1.1 keep-alive，旧服务、判分器、原 9 端点逐项判分与 `<=1.2` 阈值均未改动。
  六个分支（main、solution-ref、alt-ref、evade-1、evade-2、evade-3）同步该修复；全新环境双解、三反例、
  P95 实测与运行时 socket 证据见 `EVIDENCE.md`。
