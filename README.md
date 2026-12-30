# vidforge

通用母版驱动的 AI 短视频生产基础引擎，采用前后台分离架构。

## 站点与端口

- 前台创作台：`apps/web`（`http://127.0.0.1:5173`）
- 后台管理台：`apps/admin`（`http://127.0.0.1:5174`）
- 统一后端服务：`apps/api`（`http://127.0.0.1:8000`）

## 快速启动

```bash
# 1. 启动 PostgreSQL 17 与 Redis 7
make up

# 2. 启动后端服务
make api

# 3. 启动前台创作台
make web

# 4. 启动后台管理台
make admin
```
