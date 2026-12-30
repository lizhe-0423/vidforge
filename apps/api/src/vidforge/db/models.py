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
