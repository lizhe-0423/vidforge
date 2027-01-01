"""FastAPI 应用入口：装配前后台路由、CORS 策略、静态媒体挂载与数据库生命周期。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from vidforge.api.admin_routes import admin_router
from vidforge.api.open_routes import open_router
from vidforge.api.routes import router as api_router
from vidforge.core.storage import MediaStorage
from vidforge.db.session import init_db

OPENAPI_TAGS = [
    {
        "name": "前台创作接口",
        "description": "面向前台创作工作台（apps/web），提供母版查询、素材上传、参考视频拆解、分镜规划、单镜编辑重抽、成片合成与实时进度推送。",
    },
    {
        "name": "后台管理接口",
        "description": "面向独立后台管理站（apps/admin），提供模型引擎凭证配置与上下架、母版规范覆盖、全局动态分类字典维护以及任务审计清理。",
    },
    {
        "name": "企业开放接口",
        "description": "面向企业知识库与海外获客矩阵平台（/api/open/v1），提供鉴权异步视频、商业主图、多页图文生成及 HMAC-SHA256 签名 Webhook 回调。",
    },
]


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """应用启动与关闭生命周期：初始化 PostgreSQL 扩展、数据表及本地媒体存储目录。"""

    await init_db()
    MediaStorage()
    yield


def create_app() -> FastAPI:
    """构建并返回配置完整的 FastAPI 应用实例。"""

    app = FastAPI(
        title="vidforge API",
        version="0.1.0",
        description=(
            "通用母版驱动的 AI 短视频生产基础引擎接口文档。\n\n"
            "- **前台创作接口**（`/api/v1`）：仅暴露已上架母版、引擎与创作生命周期，屏蔽密钥与运维细节。\n"
            "- **后台管理接口**（`/api/admin/v1`）：集中管理模型凭证、母版上下架、动态分类字典与全局任务。"
        ),
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
            "http://localhost:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    app.include_router(admin_router)
    app.include_router(open_router)

    storage = MediaStorage()
    app.mount("/storage", StaticFiles(directory=str(storage.base_dir)), name="storage")
    return app


app = create_app()
