# AshareScore 商用部署与可靠性方案

当前线上域名、Nginx 和 HTTPS 已由服务器配置完成。本项目部署文档只涉及应用代码、Docker Compose、数据库迁移和后台服务，不要求修改 Nginx 或证书配置。

## 对外访问架构

生产环境建议拆成三层：

```text
用户浏览器
  -> CDN / HTTPS
  -> Nginx / 负载均衡
  -> FastAPI 多进程服务
  -> PostgreSQL
```

如果后续有前端页面，建议使用：

- 前端：Next.js / React
- 后端：当前 FastAPI 项目
- 数据库：PostgreSQL 云数据库或自建主从
- 后台任务：Celery / Redis / APScheduler
- 监控：Prometheus + Grafana 或云厂商监控

## 账号、角色和权限

当前后端已经具备：

- 用户注册：`POST /api/v1/auth/register`
- 用户登录：`POST /api/v1/auth/login`
- 当前用户：`GET /api/v1/auth/me`
- 兑换充值码：`POST /api/v1/recharge/redeem`
- 管理员后台：`/admin`
- 管理员生成充值码：`POST /api/v1/admin/recharge-codes`
- 管理员查看充值码：`GET /api/v1/admin/recharge-codes`
- 管理员查看用户：`GET /api/v1/admin/users`

登录后前端保存 JWT，后续请求在请求头中带：

```http
Authorization: Bearer <access_token>
```

股票数据接口已要求会员有效期未过期。

管理员接口必须使用 admin 用户登录态访问，普通用户直接调用会返回 `403`。

## 充值码

生成充值码时可以指定：

- `duration_months`: 1、3、6 或其他月数
- `count`: 批量生成数量
- `batch_no`: 批次号
- `note`: 备注

充值码只会在生成接口返回明文，数据库只保存哈希值。兑换时使用 PostgreSQL 行锁，避免同一个充值码被多人同时兑换。

充值码兑换前，用户必须勾选风险确认：

```json
{
  "code": "XXXX-XXXX-XXXX-XXXX",
  "risk_acknowledged": true
}
```

## 生产环境必须修改

`.env` 中这些值必须换成强随机值：

```text
JWT_SECRET_KEY=
ADMIN_SECRET=
ADMIN_EMAIL=
ADMIN_USERNAME=
ADMIN_PASSWORD=
RECHARGE_CODE_SECRET=
DATABASE_URL=
TUSHARE_TOKEN=
CORS_ORIGINS=["https://asharescore.cn","https://www.asharescore.cn"]
```

不要把 `.env` 提交到代码仓库。

## 多人使用可靠性

建议做到：

- FastAPI 使用 Gunicorn/Uvicorn 多 worker 部署
- PostgreSQL 使用连接池，当前 SQLAlchemy 已开启连接保活
- 充值码兑换使用数据库事务和行锁
- 所有写操作保留流水，比如 `recharge_redemptions` 和 `sync_runs`
- Tushare 同步任务放到后台队列，不要阻塞用户请求
- API 层加限流，防止登录和充值码接口被撞库
- PostgreSQL 每日自动备份
- 日志统一输出 JSON，接入集中日志系统
- 前端和后端全站 HTTPS

## 上线步骤

1. 买云服务器或云容器服务。
2. 创建 PostgreSQL 实例。
3. 配置域名解析到服务器。
4. 部署 FastAPI 服务。
5. 配置 Nginx 和 HTTPS 证书。
6. 执行 `alembic upgrade head`。
7. 执行 `python -m app.tasks.sync_stock_basic` 初始化股票列表。
8. 部署前端页面并接入这些 API。

## Docker 隔离部署

当前项目已内置一套适合“同一台服务器上运行多个业务”的容器化配置：

- 对外只暴露 `web` 服务的 `8080` 端口。
- PostgreSQL 只在 Docker 内部网络使用，不映射宿主机 `5432`。
- Redis 只在 Docker 内部网络使用，不映射宿主机 `6379`。
- 数据库和 Redis 都配置了 Docker volume，容器重启不会丢数据。
- Web 查询只读本地 PostgreSQL，行情同步通过 Celery worker 后台执行。

上线前先创建生产环境变量：

```bash
cp .env.production.example .env
```

然后编辑 `.env`，至少修改：

```text
POSTGRES_PASSWORD=
TUSHARE_TOKEN=
JWT_SECRET_KEY=
ADMIN_SECRET=
ADMIN_EMAIL=
ADMIN_USERNAME=
ADMIN_PASSWORD=
RECHARGE_CODE_SECRET=
```

首次启动时，如果数据库中没有管理员，系统会自动创建 `ADMIN_EMAIL / ADMIN_USERNAME / ADMIN_PASSWORD` 指定的管理员。已有管理员时不会重复创建。

启动：

```bash
docker compose up -d --build
```

执行数据库迁移：

```bash
docker compose exec web alembic upgrade head
```

初始化全 A 股票列表：

```bash
docker compose exec web python -m app.tasks.sync_stock_basic
```

按交易日同步全市场日线快照：

```bash
docker compose exec web python -m app.tasks.sync_daily_bars --trade-date 20260603
```

同步某个账号的自选股行情：

```bash
docker compose exec web python -m app.tasks.sync_daily_bars --watchlist-user owner
```

查看日志：

```bash
docker compose logs -f web
docker compose logs -f celery_worker
```

如果你准备通过 Nginx 和 HTTPS 对外提供正式域名，建议让 Nginx 反向代理到：

```text
http://127.0.0.1:8080
```

并在云服务器安全组中只开放 `80/443`，不要直接开放数据库和 Redis 端口。

## 商用版本升级命令

在服务器 `/opt/ashare-ai` 目录执行：

```bash
cd /opt/ashare-ai
docker compose up -d --build web celery_worker
docker compose exec web alembic upgrade head
docker compose ps
```

如果需要查看运行日志：

```bash
docker compose logs -f web
docker compose logs -f celery_worker
```

## 回滚方案

如果上线后发现应用异常，可以先回滚应用代码并重建服务：

```bash
cd /opt/ashare-ai
git checkout <上一版本>
docker compose up -d --build web celery_worker
```

如果必须回滚本次数据库迁移：

```bash
docker compose exec web alembic downgrade 20260601_0005
```

回滚数据库前建议先备份 PostgreSQL 数据卷或执行数据库备份。

## 合规说明

页面品牌统一为 `AshareScore｜A股数据评分看板`。页面文案避免收益承诺类、交易指令类和诱导性营销表达，统一使用数据参考、模型评分、指标观察、辅助研究、不构成投资建议等表述。
