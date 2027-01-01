"""PostgreSQL 异步 ORM 表结构定义（SQLAlchemy 2.0 + JSONB）。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonColumn = JSON().with_variant(JSONB(), "postgresql")


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class AssetORM(Base):
    __tablename__ = "assets"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    group_name: Mapped[str] = mapped_column(String(120), index=True)
    tag_handle: Mapped[str] = mapped_column(String(80), index=True)
    title: Mapped[str] = mapped_column(String(180))
    kind: Mapped[str] = mapped_column(String(32), index=True)
    file_url: Mapped[str] = mapped_column(String(512))
    file_path: Mapped[str] = mapped_column(String(512))
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ViralRecipeORM(Base):
    __tablename__ = "viral_recipes"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(String(512), default="")
    hook_type: Mapped[str] = mapped_column(String(120))
    pacing_summary: Mapped[str] = mapped_column(String(240))
    emotion_curve: Mapped[str] = mapped_column(String(240))
    estimated_duration_sec: Mapped[int] = mapped_column(Integer, default=30)
    beats_json: Mapped[list[dict[str, Any]]] = mapped_column(JsonColumn, default=list)
    extra_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class VideoProjectORM(Base):
    __tablename__ = "video_projects"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    brief: Mapped[str] = mapped_column(Text)
    template_id: Mapped[str] = mapped_column(String(64), index=True)
    provider_id: Mapped[str] = mapped_column(String(64))
    image_provider_id: Mapped[str] = mapped_column(String(64), default="local_image")
    aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16")
    language: Mapped[str] = mapped_column(String(32), default="中文")
    target_duration_sec: Mapped[int] = mapped_column(Integer, default=30)
    variant_count: Mapped[int] = mapped_column(Integer, default=3)
    recipe_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    asset_ids_json: Mapped[list[str]] = mapped_column(JsonColumn, default=list)
    status: Mapped[str] = mapped_column(String(32), default="draft", index=True)
    voice_id: Mapped[str] = mapped_column(String(80), default="zh-CN-YunxiNeural")
    bgm_mood: Mapped[str] = mapped_column(String(32), default="upbeat")
    script_json: Mapped[dict[str, Any] | None] = mapped_column(JsonColumn, nullable=True)
    storyboard_json: Mapped[dict[str, Any] | None] = mapped_column(JsonColumn, nullable=True)
    compose_result_json: Mapped[dict[str, Any] | None] = mapped_column(JsonColumn, nullable=True)
    total_cost_cny: Mapped[float] = mapped_column(Float, default=0.0)
    total_elapsed_sec: Mapped[float] = mapped_column(Float, default=0.0)
    redraw_count: Mapped[int] = mapped_column(Integer, default=0)
    approved: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class RuntimeConfigORM(Base):
    __tablename__ = "runtime_configs"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AgentSessionORM(Base):
    """Flow 模式多轮对话制片会话表，持久化默认引擎设置、跨轮视觉记忆与工具轨迹。"""

    __tablename__ = "agent_sessions"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    settings_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    memory_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    linked_project_id: Mapped[str | None] = mapped_column(String(48), nullable=True)
    messages_json: Mapped[list[dict[str, Any]]] = mapped_column(JsonColumn, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class ProviderJobORM(Base):
    """远端计费模型任务账本与内容指纹缓存表：防重复扣费并支持断点续查。"""

    __tablename__ = "provider_jobs"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(48), default="", index=True)
    shot_id: Mapped[str] = mapped_column(String(64), default="", index=True)
    provider_id: Mapped[str] = mapped_column(String(64), index=True)
    kind: Mapped[str] = mapped_column(String(24), default="video", index=True)
    external_job_id: Mapped[str] = mapped_column(String(180), default="", index=True)
    status: Mapped[str] = mapped_column(String(32), default="submitting", index=True)
    input_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    output_url: Mapped[str] = mapped_column(String(512), default="")
    output_path: Mapped[str] = mapped_column(String(512), default="")
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    cost_cny: Mapped[float] = mapped_column(Float, default=0.0)
    is_draft: Mapped[bool] = mapped_column(Boolean, default=False)
    error_message: Mapped[str] = mapped_column(Text, default="")
    request_snapshot_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class OpenApiJobORM(Base):
    """企业开放接口（/api/open/v1）异步任务与 Webhook 投递审计表。"""

    __tablename__ = "open_api_jobs"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    job_type: Mapped[str] = mapped_column(String(32), index=True)
    project_id: Mapped[str | None] = mapped_column(String(48), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    webhook_url: Mapped[str] = mapped_column(String(512), default="")
    webhook_secret: Mapped[str] = mapped_column(String(128), default="")
    webhook_status: Mapped[str] = mapped_column(String(32), default="none")
    webhook_attempts: Mapped[int] = mapped_column(Integer, default=0)
    webhook_last_status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    request_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    result_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    error_message: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class BrandKitORM(Base):
    """主体定妆与品牌风格卡表（借鉴 Loomic / Toonflow，一次定妆全工坊复用）。"""

    __tablename__ = "brand_kits"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    visual_style: Mapped[str] = mapped_column(String(240), default="影棚商业写实风格")
    color_palette_json: Mapped[list[str]] = mapped_column(JsonColumn, default=list)
    selling_points_json: Mapped[list[str]] = mapped_column(JsonColumn, default=list)
    forbidden_words_json: Mapped[list[str]] = mapped_column(JsonColumn, default=list)
    anchor_asset_ids_json: Mapped[list[str]] = mapped_column(JsonColumn, default=list)
    default_aspect_ratio: Mapped[str] = mapped_column(String(16), default="9:16")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class CanvasBoardORM(Base):
    """持久化 AI 灵感画布表：支持多块命名画布与节点衍生连线自动保存，刷新不丢失。"""

    __tablename__ = "canvas_boards"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    title: Mapped[str] = mapped_column(String(160), default="默认灵感画布")
    nodes_json: Mapped[list[dict[str, Any]]] = mapped_column(JsonColumn, default=list)
    viewport_json: Mapped[dict[str, Any]] = mapped_column(JsonColumn, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
