"""PostgreSQL 异步数据仓储层。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from vidforge.core.config import get_settings
from vidforge.db.models import AssetORM, RuntimeConfigORM, VideoProjectORM, ViralRecipeORM, utc_now
from vidforge.domain.schemas import (
    AssetItem,
    ComposeResult,
    MetricsOverview,
    MoneyShot,
    RecipeBeat,
    ScriptDraft,
    Storyboard,
    VideoProject,
    ViralRecipe,
)


def _asset_to_domain(row: AssetORM) -> AssetItem:
    return AssetItem(
        id=row.id,
        group_name=row.group_name,
        tag_handle=row.tag_handle,
        title=row.title,
        kind=row.kind,  # type: ignore[arg-type]
        file_url=row.file_url,
        file_path=row.file_path,
        duration_sec=row.duration_sec,
        metadata=row.metadata_json or {},
        created_at=row.created_at,
    )


def _recipe_to_domain(row: ViralRecipeORM) -> ViralRecipe:
    extra = row.extra_json or {}
    return ViralRecipe(
        id=row.id,
        title=row.title,
        source_url=row.source_url,
        source_video_url=str(extra.get("source_video_url") or ""),
        style_tag=str(extra.get("style_tag") or "综合叙事"),
        hook_type=row.hook_type,
        hook_analysis=str(extra.get("hook_analysis") or ""),
        angle_summary=str(extra.get("angle_summary") or ""),
        selling_angles=list(extra.get("selling_angles") or []),
        script_formula=str(extra.get("script_formula") or ""),
        pacing_summary=row.pacing_summary,
        emotion_curve=row.emotion_curve,
        estimated_duration_sec=row.estimated_duration_sec,
        beats=[RecipeBeat.model_validate(item) for item in (row.beats_json or [])],
        money_shots=[MoneyShot.model_validate(item) for item in (extra.get("money_shots") or [])],
        created_at=row.created_at,
    )


def _project_to_domain(row: VideoProjectORM) -> VideoProject:
    return VideoProject(
        id=row.id,
        title=row.title,
        brief=row.brief,
        template_id=row.template_id,
        provider_id=row.provider_id,
        image_provider_id=row.image_provider_id or "local_image",
        aspect_ratio=row.aspect_ratio,  # type: ignore[arg-type]
        language=row.language,
        voice_id=row.voice_id or "zh-CN-YunxiNeural",
        bgm_mood=row.bgm_mood or "upbeat",
        target_duration_sec=row.target_duration_sec or 30,
        variant_count=row.variant_count,
        recipe_id=row.recipe_id,
        asset_ids=list(row.asset_ids_json or []),
        status=row.status,  # type: ignore[arg-type]
        script_draft=ScriptDraft.model_validate(row.script_json) if row.script_json else None,
        storyboard=Storyboard.model_validate(row.storyboard_json) if row.storyboard_json else None,
        compose_result=(
            ComposeResult.model_validate(row.compose_result_json) if row.compose_result_json else None
        ),
        total_cost_cny=row.total_cost_cny,
        total_elapsed_sec=row.total_elapsed_sec,
        redraw_count=row.redraw_count,
        approved=row.approved,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class AssetRepository:
    """素材库数据访问仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, item: AssetItem) -> AssetItem:
        row = AssetORM(
            id=item.id,
            group_name=item.group_name,
            tag_handle=item.tag_handle,
            title=item.title,
            kind=item.kind,
            file_url=item.file_url,
            file_path=item.file_path,
            duration_sec=item.duration_sec,
            metadata_json=dict(item.metadata),
            created_at=item.created_at,
        )
        self.session.add(row)
        await self.session.commit()
        return _asset_to_domain(row)

    async def list_all(self) -> list[AssetItem]:
        result = await self.session.execute(select(AssetORM).order_by(desc(AssetORM.created_at)))
        return [_asset_to_domain(row) for row in result.scalars().all()]

    async def get_by_ids(self, ids: list[str]) -> list[AssetItem]:
        if not ids:
            return []
        result = await self.session.execute(select(AssetORM).where(AssetORM.id.in_(ids)))
        return [_asset_to_domain(row) for row in result.scalars().all()]

    async def get(self, asset_id: str) -> AssetItem | None:
        row = await self.session.get(AssetORM, asset_id)
        return _asset_to_domain(row) if row else None

    async def delete(self, asset_id: str) -> bool:
        row = await self.session.get(AssetORM, asset_id)
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True


class RecipeRepository:
    """参考视频四维拆解配方仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, recipe: ViralRecipe) -> ViralRecipe:
        row = ViralRecipeORM(
            id=recipe.id,
            title=recipe.title,
            source_url=recipe.source_url,
            hook_type=recipe.hook_type,
            pacing_summary=recipe.pacing_summary,
            emotion_curve=recipe.emotion_curve,
            estimated_duration_sec=recipe.estimated_duration_sec,
            beats_json=[beat.model_dump(mode="json") for beat in recipe.beats],
            extra_json={
                "source_video_url": recipe.source_video_url,
                "style_tag": recipe.style_tag,
                "hook_analysis": recipe.hook_analysis,
                "angle_summary": recipe.angle_summary,
                "selling_angles": recipe.selling_angles,
                "script_formula": recipe.script_formula,
                "money_shots": [m.model_dump(mode="json") for m in recipe.money_shots],
            },
            created_at=recipe.created_at,
        )
        self.session.add(row)
        await self.session.commit()
        return _recipe_to_domain(row)

    async def list_all(self) -> list[ViralRecipe]:
        result = await self.session.execute(select(ViralRecipeORM).order_by(desc(ViralRecipeORM.created_at)))
        return [_recipe_to_domain(row) for row in result.scalars().all()]

    async def get(self, recipe_id: str) -> ViralRecipe | None:
        row = await self.session.get(ViralRecipeORM, recipe_id)
        return _recipe_to_domain(row) if row else None

    async def delete(self, recipe_id: str) -> bool:
        row = await self.session.get(ViralRecipeORM, recipe_id)
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True


class ProjectRepository:
    """视频生成任务与分镜蓝图仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(self, project: VideoProject) -> VideoProject:
        existing = await self.session.get(VideoProjectORM, project.id)
        script_data = project.script_draft.model_dump(mode="json") if project.script_draft else None
        storyboard_data = project.storyboard.model_dump(mode="json") if project.storyboard else None
        compose_data = project.compose_result.model_dump(mode="json") if project.compose_result else None
        if existing is None:
            existing = VideoProjectORM(
                id=project.id,
                title=project.title,
                brief=project.brief,
                template_id=project.template_id,
                provider_id=project.provider_id,
                image_provider_id=project.image_provider_id,
                aspect_ratio=project.aspect_ratio,
                language=project.language,
                voice_id=project.voice_id,
                bgm_mood=project.bgm_mood,
                target_duration_sec=project.target_duration_sec,
                variant_count=project.variant_count,
                recipe_id=project.recipe_id,
                asset_ids_json=list(project.asset_ids),
                status=project.status,
                script_json=script_data,
                storyboard_json=storyboard_data,
                compose_result_json=compose_data,
                total_cost_cny=project.total_cost_cny,
                total_elapsed_sec=project.total_elapsed_sec,
                redraw_count=project.redraw_count,
                approved=project.approved,
                created_at=project.created_at,
                updated_at=utc_now(),
            )
            self.session.add(existing)
        else:
            existing.title = project.title
            existing.brief = project.brief
            existing.template_id = project.template_id
            existing.provider_id = project.provider_id
            existing.image_provider_id = project.image_provider_id
            existing.aspect_ratio = project.aspect_ratio
            existing.language = project.language
            existing.voice_id = project.voice_id
            existing.bgm_mood = project.bgm_mood
            existing.target_duration_sec = project.target_duration_sec
            existing.variant_count = project.variant_count
            existing.recipe_id = project.recipe_id
            existing.asset_ids_json = list(project.asset_ids)
            existing.status = project.status
            existing.script_json = script_data
            existing.storyboard_json = storyboard_data
            existing.compose_result_json = compose_data
            existing.total_cost_cny = project.total_cost_cny
            existing.total_elapsed_sec = project.total_elapsed_sec
            existing.redraw_count = project.redraw_count
            existing.approved = project.approved
            existing.updated_at = utc_now()

        await self.session.commit()
        await self.session.refresh(existing)
        return _project_to_domain(existing)

    async def get(self, project_id: str) -> VideoProject | None:
        row = await self.session.get(VideoProjectORM, project_id)
        return _project_to_domain(row) if row else None

    async def list_all(self) -> list[VideoProject]:
        result = await self.session.execute(
            select(VideoProjectORM).order_by(desc(VideoProjectORM.created_at))
        )
        return [_project_to_domain(row) for row in result.scalars().all()]

    async def delete(self, project_id: str) -> bool:
        row = await self.session.get(VideoProjectORM, project_id)
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True

    async def metrics(self) -> MetricsOverview:
        projects = await self.list_all()
        total = len(projects)
        composed = [p for p in projects if p.status == "composed"]
        usable = [p for p in composed if p.approved]
        usable_rate = round((len(usable) / len(composed)) * 100.0, 1) if composed else 0.0
        avg_cost = round(sum(p.total_cost_cny for p in composed) / len(composed), 2) if composed else 0.0
        avg_elapsed = (
            round(sum(p.total_elapsed_sec for p in composed) / len(composed), 1) if composed else 0.0
        )
        redraws = sum(p.redraw_count for p in projects)
        return MetricsOverview(
            total_projects=total,
            composed_projects=len(composed),
            usable_rate_pct=usable_rate,
            avg_cost_cny=avg_cost,
            avg_elapsed_sec=avg_elapsed,
            total_redraws=redraws,
        )


class RuntimeConfigRepository:
    """后台动态运行配置、母版覆盖及全局分类字典仓储。"""

    CONFIG_KEY = "model_credentials"
    TEMPLATE_OVERRIDES_KEY = "template_overrides"
    DICTIONARIES_KEY = "dictionaries"

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _get_doc(self, key: str) -> dict[str, Any]:
        row = await self.session.get(RuntimeConfigORM, key)
        return dict(row.value_json) if row and row.value_json else {}

    async def _save_doc(self, key: str, value: dict[str, Any]) -> dict[str, Any]:
        row = await self.session.get(RuntimeConfigORM, key)
        if row is None:
            row = RuntimeConfigORM(key=key, value_json=value, updated_at=utc_now())
            self.session.add(row)
        else:
            row.value_json = value
            row.updated_at = utc_now()
        await self.session.commit()
        return value

    async def get_raw(self) -> dict[str, Any]:
        settings = get_settings()
        base: dict[str, Any] = {
            "default_provider_id": "local_studio",
            "enabled_provider_ids": [
                "local_studio",
                "veo_31_fast",
                "veo_31_lite",
                "seedance_25",
                "kling_40",
            ],
            "default_image_provider_id": "local_image",
            "enabled_image_provider_ids": ["local_image", "nano_banana", "seedream_45"],
            "gemini_api_key": settings.gemini_api_key,
            "volc_api_key": settings.volc_api_key,
            "volc_seedance_endpoint": settings.volc_seedance_endpoint,
            "volc_seedream_endpoint": settings.volc_seedream_endpoint,
            "kling_access_key": settings.kling_access_key,
            "kling_secret_key": settings.kling_secret_key,
            "enable_vlm_qa": True,
            "max_qa_retries": 1,
        }
        stored = await self._get_doc(self.CONFIG_KEY)
        for k, v in stored.items():
            if k in (
                "enable_vlm_qa",
                "max_qa_retries",
                "enabled_provider_ids",
                "enabled_image_provider_ids",
            ):
                base[k] = v
            elif v is not None and v != "":
                base[k] = v
        return base

    async def update_raw(self, patch: dict[str, Any]) -> dict[str, Any]:
        current = await self.get_raw()
        for k, v in patch.items():
            if v is not None:
                current[k] = v
        return await self._save_doc(self.CONFIG_KEY, current)

    async def get_template_overrides(self) -> dict[str, dict[str, Any]]:
        doc = await self._get_doc(self.TEMPLATE_OVERRIDES_KEY)
        return {k: dict(v) for k, v in doc.items() if isinstance(v, dict)}

    async def update_template_override(
        self, template_id: str, patch: dict[str, Any]
    ) -> dict[str, dict[str, Any]]:
        overrides = await self.get_template_overrides()
        entry = dict(overrides.get(template_id, {}))
        for k, v in patch.items():
            if v is not None:
                entry[k] = v
        overrides[template_id] = entry
        await self._save_doc(self.TEMPLATE_OVERRIDES_KEY, overrides)
        return overrides

    async def get_dictionaries(self) -> dict[str, list[str]]:
        stored = await self._get_doc(self.DICTIONARIES_KEY)
        return {
            "asset_categories": list(stored.get("asset_categories", [])),
            "languages": list(stored.get("languages", ["中文", "English", "Español"])),
        }

    async def save_dictionaries(self, data: dict[str, list[str]]) -> dict[str, list[str]]:
        cleaned = {
            "asset_categories": [cat.strip() for cat in data.get("asset_categories", []) if cat.strip()],
            "languages": [lang.strip() for lang in data.get("languages", []) if lang.strip()]
            or ["中文", "English"],
        }
        await self._save_doc(self.DICTIONARIES_KEY, cleaned)
        return cleaned
