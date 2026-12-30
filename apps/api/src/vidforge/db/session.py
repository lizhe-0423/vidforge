"""PostgreSQL 异步连接池与幂等建表/列升级初始化。"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from vidforge.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    """初始化 pgvector 扩展、基础表结构及幂等增量列迁移。"""

    from vidforge.db.models import Base

    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
        # 幂等补充增量字段，保障已有开发库平滑升级不丢历史数据
        await conn.execute(
            text(
                "ALTER TABLE video_projects "
                "ADD COLUMN IF NOT EXISTS image_provider_id VARCHAR(64) DEFAULT 'local_image'"
            )
        )
        await conn.execute(
            text("ALTER TABLE video_projects ADD COLUMN IF NOT EXISTS target_duration_sec INTEGER DEFAULT 30")
        )
        await conn.execute(
            text("ALTER TABLE viral_recipes ADD COLUMN IF NOT EXISTS extra_json JSONB DEFAULT '{}'::jsonb")
        )
        await conn.execute(
            text(
                "ALTER TABLE video_projects "
                "ADD COLUMN IF NOT EXISTS voice_id VARCHAR(80) DEFAULT 'zh-CN-YunxiNeural'"
            )
        )
        await conn.execute(
            text("ALTER TABLE video_projects ADD COLUMN IF NOT EXISTS bgm_mood VARCHAR(32) DEFAULT 'upbeat'")
        )
        await conn.execute(text("ALTER TABLE video_projects ADD COLUMN IF NOT EXISTS script_json JSONB"))


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 异步数据库会话依赖。"""

    async with AsyncSessionLocal() as session:
        yield session
