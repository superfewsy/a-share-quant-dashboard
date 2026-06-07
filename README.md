# A股量化交易看板系统

本项目是面向 **A股市场** 的数据看板与系统化观察工具，与美股交易系统相互独立。

## 项目用途

- A股基础数据与行情看板
- 量价分析、财务指标与因子评分
- 自选股观察、排行与批量分析
- 风险提示与数据同步状态检查
- 为后续版本管理、部署和维护提供统一代码仓库

## 技术栈

- Python 3.11+
- FastAPI、Uvicorn、Gunicorn
- SQLAlchemy、Alembic、PostgreSQL
- Celery、Redis
- Tushare Pro、Pandas
- 原生 HTML、CSS、JavaScript
- Docker、Docker Compose
- Pytest

## 主要目录

```text
app/                 应用主体、API、服务、模型和前端静态页面
alembic/             数据库迁移
docs/                部署与维护文档
tests/               自动化测试
docker-compose.yml   Docker Compose 配置
Dockerfile           应用镜像配置
requirements.txt     Python 依赖
```

数据库备份、日志、缓存、真实环境变量、用户数据、充值码和交易记录不会提交到 GitHub。

## 本地运行

1. 安装 Docker Desktop，确保 Docker Compose 可用。
2. 从示例文件创建本机环境变量文件：

   ```powershell
   Copy-Item .env.example .env
   ```

3. 在 `.env` 中填写本机所需配置和真实密钥。不要提交 `.env`。
4. 构建并启动服务：

   ```powershell
   docker compose up -d --build
   docker compose exec web alembic upgrade head
   ```

5. 初始化 A股股票列表：

   ```powershell
   docker compose exec web python -m app.tasks.sync_stock_basic
   ```

6. 浏览器访问 `http://127.0.0.1:8000`。

运行测试：

```powershell
python -m pytest
```

## 服务器部署

服务器部署流程、域名、HTTPS、备份策略和发布回滚方案将在正式上线前补充。现有参考说明见 `docs/DEPLOYMENT.md`。

上线前必须：

- 使用独立的生产环境变量和强随机密钥
- 配置 PostgreSQL、Redis、Celery 和 HTTPS
- 确认日志、数据库备份、用户数据均保存在 Git 仓库之外
- 执行数据库迁移和自动化测试

## 环境变量

复制 `.env.example` 为 `.env` 后按需填写。主要字段包括：

| 类别 | 字段 |
| --- | --- |
| 数据源 | `TUSHARE_TOKEN`、`TUSHARE_TIMEOUT_SECONDS` |
| 数据库 | `DATABASE_URL`、`POSTGRES_DB`、`POSTGRES_USER`、`POSTGRES_PASSWORD` |
| 缓存与任务 | `REDIS_URL`、`CELERY_BROKER_URL`、`CELERY_RESULT_BACKEND` |
| 登录安全 | `JWT_SECRET_KEY`、`ADMIN_SECRET`、`RECHARGE_CODE_SECRET` |
| 管理员 | `ADMIN_EMAIL`、`ADMIN_USERNAME`、`ADMIN_PASSWORD` |

`.env.example` 只保留字段名，不包含真实 Token、密码或密钥。

## 数据源说明

当前主要 A股数据源为 Tushare Pro。使用前需要自行申请 Token，并将其仅保存在本机或服务器的 `.env` 中。行情数据、用户数据、持仓数据和数据库导出文件不应上传到代码仓库。

## 安全与版本管理

- GitHub 仓库应始终保持为 Private 私有仓库。
- 提交前先执行 `git status`，确认没有 `.env`、日志、数据库、备份或导出数据。
- 密钥一旦疑似泄露，应立即在对应服务中撤销并重新生成。
- 本仓库仅用于 A股系统，禁止混入美股系统代码或数据。

## 风险提示

本系统仅用于数据分析和学习参考，不构成任何投资建议。市场有风险，投资决策和交易结果由使用者自行承担。

## 版本更新记录

- 2026-06-07：建立 A股系统安全版本库基线，补充忽略规则、环境变量示例和维护文档。
