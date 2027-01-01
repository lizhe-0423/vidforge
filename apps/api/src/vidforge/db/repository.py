"""PostgreSQL 异步数据仓储层。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from vidforge.core.config import get_settings
from vidforge.db.models import (
    AgentSessionORM,
    AssetORM,
    BrandKitORM,
    CanvasBoardORM,
    OpenApiJobORM,
    ProviderJobORM,
    RuntimeConfigORM,
    VideoProjectORM,
    ViralRecipeORM,
    utc_now,
)
from vidforge.domain.schemas import (
    AssetItem,
    BrandKitItem,
    CanvasBoardItem,
    CanvasNodeItem,
    ComposeResult,
    FlowChatMessage,
    FlowDefaultSettings,
    FlowProjectMemory,
    FlowSession,
    MetricsOverview,
    MoneyShot,
    OpenApiJobRecord,
    ProviderJobRecord,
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

    async def rename_group(self, old_name: str, new_name: str) -> int:
        result = await self.session.execute(select(AssetORM).where(AssetORM.group_name == old_name))
        rows = list(result.scalars().all())
        for row in rows:
            row.group_name = new_name
        await self.session.commit()
        return len(rows)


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
                "omni_12_flash",
                "veo_31_fast",
                "seedance_25",
                "seedance_26",
                "openrouter_omni_12",
                "openrouter_veo_31_lite",
            ],
            "default_image_provider_id": "local_image",
            "enabled_image_provider_ids": [
                "local_image",
                "nano_banana_3",
                "seedream_55",
                "seedream_45",
                "openrouter_nano_banana_3",
            ],
            "gemini_api_key": settings.gemini_api_key,
            "volc_api_key": settings.volc_api_key,
            "volc_seedance_endpoint": settings.volc_seedance_endpoint,
            "volc_seedance26_endpoint": settings.volc_seedance26_endpoint,
            "volc_seedream_endpoint": settings.volc_seedream_endpoint,
            "volc_seedream55_endpoint": settings.volc_seedream55_endpoint,
            "kling_access_key": settings.kling_access_key,
            "kling_secret_key": settings.kling_secret_key,
            "openrouter_api_key": settings.openrouter_api_key,
            "open_api_key": settings.open_api_key,
            "comfyui_base_url": settings.comfyui_base_url,
            "enable_vlm_qa": True,
            "max_qa_retries": 1,
            "enable_best_of_n_keyframes": False,
            "enable_content_hash_cache": True,
        }
        stored = await self._get_doc(self.CONFIG_KEY)
        for k, v in stored.items():
            if k in (
                "enable_vlm_qa",
                "max_qa_retries",
                "enable_best_of_n_keyframes",
                "enable_content_hash_cache",
                "enabled_provider_ids",
                "enabled_image_provider_ids",
                "comfyui_base_url",
                "volc_seedance_endpoint",
                "volc_seedance26_endpoint",
                "volc_seedream_endpoint",
                "volc_seedream55_endpoint",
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


def _session_to_domain(row: AgentSessionORM) -> FlowSession:
    return FlowSession(
        id=row.id,
        title=row.title,
        settings=FlowDefaultSettings.model_validate(row.settings_json or {}),
        memory=FlowProjectMemory.model_validate(row.memory_json or {}),
        linked_project_id=row.linked_project_id,
        messages=[FlowChatMessage.model_validate(m) for m in (row.messages_json or [])],
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class FlowSessionRepository:
    """Flow 模式多轮对话制片会话仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(self, flow_session: FlowSession) -> FlowSession:
        existing = await self.session.get(AgentSessionORM, flow_session.id)
        settings_data = flow_session.settings.model_dump(mode="json")
        memory_data = flow_session.memory.model_dump(mode="json")
        messages_data = [m.model_dump(mode="json") for m in flow_session.messages]

        if existing is None:
            existing = AgentSessionORM(
                id=flow_session.id,
                title=flow_session.title,
                settings_json=settings_data,
                memory_json=memory_data,
                linked_project_id=flow_session.linked_project_id,
                messages_json=messages_data,
                created_at=flow_session.created_at,
                updated_at=utc_now(),
            )
            self.session.add(existing)
        else:
            existing.title = flow_session.title
            existing.settings_json = settings_data
            existing.memory_json = memory_data
            existing.linked_project_id = flow_session.linked_project_id
            existing.messages_json = messages_data
            existing.updated_at = utc_now()

        await self.session.commit()
        await self.session.refresh(existing)
        return _session_to_domain(existing)

    async def get(self, session_id: str) -> FlowSession | None:
        row = await self.session.get(AgentSessionORM, session_id)
        return _session_to_domain(row) if row else None

    async def list_all(self) -> list[FlowSession]:
        result = await self.session.execute(
            select(AgentSessionORM).order_by(desc(AgentSessionORM.updated_at))
        )
        return [_session_to_domain(row) for row in result.scalars().all()]

    async def delete(self, session_id: str) -> bool:
        row = await self.session.get(AgentSessionORM, session_id)
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True


def _provider_job_to_domain(row: ProviderJobORM) -> ProviderJobRecord:
    return ProviderJobRecord(
        id=row.id,
        project_id=row.project_id,
        shot_id=row.shot_id,
        provider_id=row.provider_id,
        kind=row.kind,  # type: ignore[arg-type]
        external_job_id=row.external_job_id,
        status=row.status,  # type: ignore[arg-type]
        input_hash=row.input_hash,
        output_url=row.output_url,
        output_path=row.output_path,
        duration_sec=row.duration_sec,
        cost_cny=row.cost_cny,
        is_draft=row.is_draft,
        error_message=row.error_message,
        request_snapshot=dict(row.request_snapshot_json or {}),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class ProviderJobRepository:
    """计费模型任务账本与内容指纹缓存仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, record: ProviderJobRecord) -> ProviderJobRecord:
        row = ProviderJobORM(
            id=record.id,
            project_id=record.project_id,
            shot_id=record.shot_id,
            provider_id=record.provider_id,
            kind=record.kind,
            external_job_id=record.external_job_id,
            status=record.status,
            input_hash=record.input_hash,
            output_url=record.output_url,
            output_path=record.output_path,
            duration_sec=record.duration_sec,
            cost_cny=record.cost_cny,
            is_draft=record.is_draft,
            error_message=record.error_message,
            request_snapshot_json=dict(record.request_snapshot),
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return _provider_job_to_domain(row)

    async def mark_submitted(self, job_id: str, external_job_id: str) -> None:
        row = await self.session.get(ProviderJobORM, job_id)
        if row is None:
            return
        row.external_job_id = external_job_id
        row.status = "polling"
        row.updated_at = utc_now()
        await self.session.commit()

    async def mark_completed(
        self,
        job_id: str,
        *,
        external_job_id: str = "",
        output_url: str,
        output_path: str,
        duration_sec: float,
        cost_cny: float,
        is_draft: bool = False,
    ) -> ProviderJobRecord | None:
        row = await self.session.get(ProviderJobORM, job_id)
        if row is None:
            return None
        if external_job_id:
            row.external_job_id = external_job_id
        row.status = "completed"
        row.output_url = output_url
        row.output_path = output_path
        row.duration_sec = duration_sec
        row.cost_cny = cost_cny
        row.is_draft = is_draft
        row.error_message = ""
        row.updated_at = utc_now()
        await self.session.commit()
        await self.session.refresh(row)
        return _provider_job_to_domain(row)

    async def mark_terminal_error(self, job_id: str, *, status: str, error_message: str) -> None:
        row = await self.session.get(ProviderJobORM, job_id)
        if row is None:
            return
        row.status = status
        row.error_message = error_message[:1500]
        row.updated_at = utc_now()
        await self.session.commit()

    async def find_cached_completed(self, input_hash: str) -> ProviderJobRecord | None:
        if not input_hash:
            return None
        result = await self.session.execute(
            select(ProviderJobORM)
            .where(ProviderJobORM.input_hash == input_hash, ProviderJobORM.status == "completed")
            .order_by(desc(ProviderJobORM.created_at))
            .limit(1)
        )
        row = result.scalar_one_or_none()
        return _provider_job_to_domain(row) if row else None

    async def get(self, job_id: str) -> ProviderJobRecord | None:
        row = await self.session.get(ProviderJobORM, job_id)
        return _provider_job_to_domain(row) if row else None

    async def list_recent(self, limit: int = 100) -> list[ProviderJobRecord]:
        result = await self.session.execute(
            select(ProviderJobORM).order_by(desc(ProviderJobORM.created_at)).limit(limit)
        )
        return [_provider_job_to_domain(row) for row in result.scalars().all()]


def _open_job_to_domain(row: OpenApiJobORM) -> OpenApiJobRecord:
    return OpenApiJobRecord(
        id=row.id,
        job_type=row.job_type,  # type: ignore[arg-type]
        project_id=row.project_id,
        status=row.status,  # type: ignore[arg-type]
        webhook_url=row.webhook_url,
        webhook_status=row.webhook_status,  # type: ignore[arg-type]
        webhook_attempts=row.webhook_attempts,
        webhook_last_status_code=row.webhook_last_status_code,
        result=dict(row.result_json or {}),
        error_message=row.error_message,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class OpenApiJobRepository:
    """企业开放接口异步任务与 Webhook 投递记录仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        job_id: str,
        job_type: str,
        project_id: str | None = None,
        status: str = "queued",
        webhook_url: str = "",
        webhook_secret: str = "",
        request_json: dict[str, Any] | None = None,
        result_json: dict[str, Any] | None = None,
    ) -> OpenApiJobRecord:
        now = utc_now()
        row = OpenApiJobORM(
            id=job_id,
            job_type=job_type,
            project_id=project_id,
            status=status,
            webhook_url=webhook_url,
            webhook_secret=webhook_secret,
            webhook_status="pending" if webhook_url else "none",
            request_json=dict(request_json or {}),
            result_json=dict(result_json or {}),
            created_at=now,
            updated_at=now,
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return _open_job_to_domain(row)

    async def update_status(
        self,
        job_id: str,
        *,
        status: str | None = None,
        project_id: str | None = None,
        result_json: dict[str, Any] | None = None,
        error_message: str | None = None,
        webhook_status: str | None = None,
        webhook_attempts: int | None = None,
        webhook_last_status_code: int | None = None,
    ) -> OpenApiJobRecord | None:
        row = await self.session.get(OpenApiJobORM, job_id)
        if row is None:
            return None
        if status is not None:
            row.status = status
        if project_id is not None:
            row.project_id = project_id
        if result_json is not None:
            row.result_json = dict(result_json)
        if error_message is not None:
            row.error_message = error_message[:1500]
        if webhook_status is not None:
            row.webhook_status = webhook_status
        if webhook_attempts is not None:
            row.webhook_attempts = webhook_attempts
        if webhook_last_status_code is not None:
            row.webhook_last_status_code = webhook_last_status_code
        row.updated_at = utc_now()
        await self.session.commit()
        await self.session.refresh(row)
        return _open_job_to_domain(row)

    async def get_with_secret(self, job_id: str) -> tuple[OpenApiJobRecord | None, str]:
        row = await self.session.get(OpenApiJobORM, job_id)
        if row is None:
            return None, ""
        return _open_job_to_domain(row), row.webhook_secret

    async def get(self, job_id: str) -> OpenApiJobRecord | None:
        row = await self.session.get(OpenApiJobORM, job_id)
        return _open_job_to_domain(row) if row else None

    async def list_recent(self, limit: int = 100) -> list[OpenApiJobRecord]:
        result = await self.session.execute(
            select(OpenApiJobORM).order_by(desc(OpenApiJobORM.created_at)).limit(limit)
        )
        return [_open_job_to_domain(row) for row in result.scalars().all()]


def _brand_kit_to_domain(row: BrandKitORM) -> BrandKitItem:
    return BrandKitItem(
        id=row.id,
        name=row.name,
        visual_style=row.visual_style,
        color_palette=list(row.color_palette_json or ["#1D1D1F", "#F97316", "#F6F5FC"]),
        selling_points=list(row.selling_points_json or []),
        forbidden_words=list(row.forbidden_words_json or []),
        anchor_asset_ids=list(row.anchor_asset_ids_json or []),
        default_aspect_ratio=row.default_aspect_ratio,  # type: ignore[arg-type]
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class BrandKitRepository:
    """主体定妆与品牌风格卡仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(self, kit: BrandKitItem) -> BrandKitItem:
        existing = await self.session.get(BrandKitORM, kit.id)
        if existing is None:
            existing = BrandKitORM(
                id=kit.id,
                name=kit.name,
                visual_style=kit.visual_style,
                color_palette_json=list(kit.color_palette),
                selling_points_json=list(kit.selling_points),
                forbidden_words_json=list(kit.forbidden_words),
                anchor_asset_ids_json=list(kit.anchor_asset_ids),
                default_aspect_ratio=kit.default_aspect_ratio,
                created_at=kit.created_at,
                updated_at=utc_now(),
            )
            self.session.add(existing)
        else:
            existing.name = kit.name
            existing.visual_style = kit.visual_style
            existing.color_palette_json = list(kit.color_palette)
            existing.selling_points_json = list(kit.selling_points)
            existing.forbidden_words_json = list(kit.forbidden_words)
            existing.anchor_asset_ids_json = list(kit.anchor_asset_ids)
            existing.default_aspect_ratio = kit.default_aspect_ratio
            existing.updated_at = utc_now()
        await self.session.commit()
        await self.session.refresh(existing)
        return _brand_kit_to_domain(existing)

    async def list_all(self) -> list[BrandKitItem]:
        result = await self.session.execute(select(BrandKitORM).order_by(desc(BrandKitORM.updated_at)))
        return [_brand_kit_to_domain(row) for row in result.scalars().all()]

    async def get(self, kit_id: str) -> BrandKitItem | None:
        row = await self.session.get(BrandKitORM, kit_id)
        return _brand_kit_to_domain(row) if row else None

    async def delete(self, kit_id: str) -> bool:
        row = await self.session.get(BrandKitORM, kit_id)
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True


def _canvas_board_to_domain(row: CanvasBoardORM) -> CanvasBoardItem:
    vp = row.viewport_json or {}
    return CanvasBoardItem(
        id=row.id,
        title=row.title,
        nodes=[CanvasNodeItem.model_validate(n) for n in (row.nodes_json or [])],
        viewport={
            "x": float(vp.get("x", 32.0)),
            "y": float(vp.get("y", 28.0)),
            "zoom": float(vp.get("zoom", 1.0)),
        },
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class CanvasBoardRepository:
    """持久化灵感画布仓储。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def save(self, board: CanvasBoardItem) -> CanvasBoardItem:
        existing = await self.session.get(CanvasBoardORM, board.id)
        nodes_data = [n.model_dump(mode="json") for n in board.nodes]
        vp_data = dict(board.viewport)
        if existing is None:
            existing = CanvasBoardORM(
                id=board.id,
                title=board.title,
                nodes_json=nodes_data,
                viewport_json=vp_data,
                created_at=board.created_at,
                updated_at=utc_now(),
            )
            self.session.add(existing)
        else:
            existing.title = board.title
            existing.nodes_json = nodes_data
            existing.viewport_json = vp_data
            existing.updated_at = utc_now()
        await self.session.commit()
        await self.session.refresh(existing)
        return _canvas_board_to_domain(existing)

    async def list_all(self) -> list[CanvasBoardItem]:
        result = await self.session.execute(
            select(CanvasBoardORM).order_by(desc(CanvasBoardORM.updated_at))
        )
        return [_canvas_board_to_domain(row) for row in result.scalars().all()]

    async def get(self, board_id: str) -> CanvasBoardItem | None:
        row = await self.session.get(CanvasBoardORM, board_id)
        return _canvas_board_to_domain(row) if row else None

    async def delete(self, board_id: str) -> bool:
        row = await self.session.get(CanvasBoardORM, board_id)
        if row is None:
            return False
        await self.session.delete(row)
        await self.session.commit()
        return True
