"""视频生产业务门面（Facade 模式）。

将模板工厂、创作策略、生图与视频模型路由、装饰器增强链、并发执行引擎与 FFmpeg 合成封装为
统一的领域用例入口，供前台路由、后台管理路由以及未来的开放集成接口共同调用。
"""

from __future__ import annotations

import asyncio
import io
import json
import time
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

# 确保内置工厂注册表自动加载
import vidforge.providers  # noqa: F401
import vidforge.strategies  # noqa: F401
import vidforge.templates  # noqa: F401
from vidforge.agent.consistency import BestImageSelector, ReferenceImageSelector
from vidforge.agent.flow_agent import FlowDirectorAgent
from vidforge.composer.base import RenderContext
from vidforge.composer.ffmpeg_composer import (
    BaseFFmpegComposer,
    build_srt_content,
    concat_two_videos,
    extract_last_frame,
    probe_video_qa,
    upscale_video_ffmpeg,
)
from vidforge.composer.graphics import render_carousel_slide_card
from vidforge.composer.subtitle_engine import build_karaoke_ass_content
from vidforge.core.events import event_bus
from vidforge.core.storage import MediaStorage
from vidforge.db.repository import (
    AssetRepository,
    BrandKitRepository,
    CanvasBoardRepository,
    FlowSessionRepository,
    OpenApiJobRepository,
    ProjectRepository,
    ProviderJobRepository,
    RecipeRepository,
    RuntimeConfigRepository,
)
from vidforge.decorators.composer_decorators import build_composer_chain
from vidforge.decorators.provider_decorators import build_provider_chain
from vidforge.domain.schemas import (
    AddShotRequest,
    AssetItem,
    BrandKitItem,
    CanvasBoardItem,
    CarouselDeckResponse,
    CarouselSlideOutput,
    ComfyUiStatusResponse,
    ComfyUiTaskRequest,
    ComfyUiTaskResult,
    ComposeProjectRequest,
    ComposeResult,
    CreateBrandKitRequest,
    CreateCanvasBoardRequest,
    CreateFlowSessionRequest,
    CreateProjectRequest,
    DictionaryConfig,
    EngineRecommendation,
    EnhancePromptRequest,
    EnhancePromptResponse,
    ExtendShotRequest,
    FlowChatMessage,
    FlowDefaultSettings,
    FlowProjectMemory,
    FlowSession,
    GenerateCarouselRequest,
    GenerateStudioImagesRequest,
    GenerateTtsRequest,
    ImageProviderMeta,
    MetricsOverview,
    OpenApiJobRecord,
    PolishScriptRequest,
    PromoteDraftShotRequest,
    PromoteFlowSessionRequest,
    ProviderJobRecord,
    ProviderMeta,
    ProviderTestResult,
    RedrawCarouselSlideRequest,
    RedrawKeyframeRequest,
    RedrawShotRequest,
    RuntimeModelConfig,
    RuntimeModelConfigUpdate,
    SendFlowMessageRequest,
    ShotSourceType,
    ShotSpec,
    SocialCopyBundle,
    SocialCopyItem,
    Storyboard,
    StrategyMeta,
    StudioImageBatchResponse,
    TemplateConfigOverride,
    TemplateMeta,
    UpdateBrandKitRequest,
    UpdateCanvasBoardRequest,
    UpdateFlowSettingsRequest,
    UpdateScriptRequest,
    UpdateShotRequest,
    UpscaleShotRequest,
    VideoProject,
    ViralRecipe,
    VoiceMeta,
)
from vidforge.providers.base import ProviderRegistry, VideoGenerationRequest
from vidforge.providers.comfyui_worker import ComfyUIWorkerClient
from vidforge.providers.gemini_director import (
    GeminiDirectorProvider,
    build_initial_script_from_storyboard,
    compile_director_prompt,
)
from vidforge.providers.image_base import ImageProviderRegistry, KeyframeRequest
from vidforge.providers.tts_base import TtsProviderRegistry, TtsRequest
from vidforge.strategies.base import ShotExecutionContext, StrategyRegistry
from vidforge.studio.creative_tools import (
    IMAGE_STYLE_PRESETS,
    compile_studio_image_prompt,
    plan_carousel_slides,
)
from vidforge.templates.base import TemplateRegistry
from vidforge.workflows.execution import _resolve_ref_paths, execution_engine

SOURCE_TO_STRATEGY: dict[ShotSourceType, str] = {
    "ai_i2v": "reference_i2v",
    "real_clip": "real_clip",
    "template_shell": "interactive_shell",
    "code_cta": "code_cta",
}


class VideoForgeFacade:
    """统一业务门面：协调四闸门视频制片流与前后台配置能力。"""

    def __init__(self, session: AsyncSession, storage: MediaStorage | None = None) -> None:
        self.session = session
        self.storage = storage or MediaStorage()
        self.assets_repo = AssetRepository(session)
        self.recipes_repo = RecipeRepository(session)
        self.projects_repo = ProjectRepository(session)
        self.flow_repo = FlowSessionRepository(session)
        self.config_repo = RuntimeConfigRepository(session)
        self.provider_jobs_repo = ProviderJobRepository(session)
        self.open_jobs_repo = OpenApiJobRepository(session)
        self.brand_kits_repo = BrandKitRepository(session)
        self.canvas_boards_repo = CanvasBoardRepository(session)

    async def list_templates(self, *, include_disabled: bool = False) -> list[TemplateMeta]:
        overrides = await self.config_repo.get_template_overrides()
        result: list[TemplateMeta] = []
        for meta in TemplateRegistry.list_metadata():
            ov = overrides.get(meta.id, {})
            merged = meta.model_copy(update={k: v for k, v in ov.items() if v is not None})
            if include_disabled or merged.enabled:
                result.append(merged)
        return result

    async def update_template_config(
        self, template_id: str, payload: TemplateConfigOverride
    ) -> list[TemplateMeta]:
        TemplateRegistry.create(template_id)
        await self.config_repo.update_template_override(template_id, payload.model_dump(exclude_none=True))
        return await self.list_templates(include_disabled=True)

    async def list_strategies(self) -> list[StrategyMeta]:
        return StrategyRegistry.list_metadata()

    async def list_providers(self, *, include_disabled: bool = False) -> list[ProviderMeta]:
        creds = await self.config_repo.get_raw()
        enabled_ids = set(creds.get("enabled_provider_ids") or ["local_studio"])
        items: list[ProviderMeta] = []
        for meta in ProviderRegistry.list_metadata(storage=self.storage, credentials=creds):
            is_enabled = meta.id in enabled_ids
            updated = meta.model_copy(update={"enabled": is_enabled})
            if include_disabled or is_enabled:
                items.append(updated)
        return items

    async def list_image_providers(self, *, include_disabled: bool = False) -> list[ImageProviderMeta]:
        creds = await self.config_repo.get_raw()
        enabled_ids = set(creds.get("enabled_image_provider_ids") or ["local_image"])
        items: list[ImageProviderMeta] = []
        for meta in ImageProviderRegistry.list_metadata(storage=self.storage, credentials=creds):
            is_enabled = meta.id in enabled_ids
            updated = meta.model_copy(update={"enabled": is_enabled})
            if include_disabled or is_enabled:
                items.append(updated)
        return items

    async def list_voices(self) -> list[VoiceMeta]:
        creds = await self.config_repo.get_raw()
        return TtsProviderRegistry.list_all_voices(storage=self.storage, credentials=creds)

    async def test_provider(self, provider_id: str) -> ProviderTestResult:
        creds = await self.config_repo.get_raw()
        if provider_id in {m.id for m in ImageProviderRegistry.list_metadata(self.storage, creds)}:
            img_provider = ImageProviderRegistry.create(provider_id, storage=self.storage, credentials=creds)
            ok = img_provider.is_configured()
            return ProviderTestResult(
                provider_id=provider_id,
                ok=ok,
                message="凭证格式校验通过，已就绪" if ok else "尚未配置对应厂商密钥",
            )

        provider = ProviderRegistry.create(provider_id, storage=self.storage, credentials=creds)
        ok = provider.is_configured()
        return ProviderTestResult(
            provider_id=provider_id,
            ok=ok,
            message="凭证格式校验通过，已就绪" if ok else "尚未配置对应厂商密钥",
        )

    async def get_runtime_config(self) -> RuntimeModelConfig:
        raw = await self.config_repo.get_raw()
        return RuntimeModelConfig(
            default_provider_id=str(raw.get("default_provider_id") or "local_studio"),
            enabled_provider_ids=list(raw.get("enabled_provider_ids") or ["local_studio"]),
            default_image_provider_id=str(raw.get("default_image_provider_id") or "local_image"),
            enabled_image_provider_ids=list(
                raw.get("enabled_image_provider_ids") or ["local_image", "nano_banana_3", "seedream_55"]
            ),
            gemini_api_key_set=bool(str(raw.get("gemini_api_key") or "").strip()),
            volc_api_key_set=bool(str(raw.get("volc_api_key") or "").strip()),
            volc_seedance_endpoint=str(raw.get("volc_seedance_endpoint") or ""),
            volc_seedance26_endpoint=str(raw.get("volc_seedance26_endpoint") or ""),
            volc_seedream_endpoint=str(raw.get("volc_seedream_endpoint") or ""),
            volc_seedream55_endpoint=str(raw.get("volc_seedream55_endpoint") or ""),
            kling_access_key_set=bool(str(raw.get("kling_access_key") or "").strip()),
            openrouter_api_key_set=bool(str(raw.get("openrouter_api_key") or "").strip()),
            open_api_key_set=bool(str(raw.get("open_api_key") or "").strip()),
            comfyui_base_url=str(raw.get("comfyui_base_url") or ""),
            enable_vlm_qa=bool(raw.get("enable_vlm_qa", True)),
            max_qa_retries=int(raw.get("max_qa_retries", 1)),
            enable_best_of_n_keyframes=bool(raw.get("enable_best_of_n_keyframes", False)),
            enable_content_hash_cache=bool(raw.get("enable_content_hash_cache", True)),
        )

    async def update_runtime_config(self, payload: RuntimeModelConfigUpdate) -> RuntimeModelConfig:
        await self.config_repo.update_raw(payload.model_dump(exclude_none=True))
        return await self.get_runtime_config()

    async def get_dictionaries(self) -> DictionaryConfig:
        raw = await self.config_repo.get_dictionaries()
        return DictionaryConfig.model_validate(raw)

    async def update_dictionaries(self, payload: DictionaryConfig) -> DictionaryConfig:
        saved = await self.config_repo.save_dictionaries(payload.model_dump())
        return DictionaryConfig.model_validate(saved)

    async def list_assets(self, *, session_id: str | None = None) -> list[AssetItem]:
        items = await self.assets_repo.list_all()
        if session_id:
            return [item for item in items if item.metadata.get("session_id") == session_id]
        return items

    async def register_asset(
        self,
        *,
        group_name: str,
        tag_handle: str,
        title: str,
        kind: str,
        file_path: Path,
        file_url: str,
        category: str = "",
        duration_sec: float = 0.0,
        session_id: str = "",
        metadata: dict[str, str | int | float | bool] | None = None,
    ) -> AssetItem:
        clean_handle = tag_handle if tag_handle.startswith("@") else f"@{tag_handle}"
        merged_meta: dict[str, str | int | float | bool] = dict(metadata or {})
        if category:
            merged_meta["category"] = category
        if session_id:
            merged_meta["session_id"] = session_id
        item = AssetItem(
            id=f"ast_{uuid.uuid4().hex[:10]}",
            group_name=group_name,
            tag_handle=clean_handle,
            title=title,
            kind=kind,  # type: ignore[arg-type]
            file_url=file_url,
            file_path=str(file_path),
            duration_sec=duration_sec,
            metadata=merged_meta,
            created_at=datetime.now(UTC),
        )
        return await self.assets_repo.create(item)

    async def delete_asset(self, asset_id: str) -> bool:
        return await self.assets_repo.delete(asset_id)

    async def rename_asset_group(self, old_name: str, new_name: str) -> int:
        return await self.assets_repo.rename_group(old_name.strip(), new_name.strip())

    async def analyze_reference_video(
        self,
        *,
        title: str,
        video_path: Path | None,
        source_url: str = "",
        source_video_url: str = "",
        target_duration_hint: int = 30,
        asset_id: str = "",
    ) -> ViralRecipe:
        resolved_path = video_path
        resolved_video_url = source_video_url
        resolved_title = title
        if asset_id and resolved_path is None:
            asset = await self.assets_repo.get(asset_id)
            if asset is not None:
                resolved_path = Path(asset.file_path)
                resolved_video_url = asset.file_url
                if not resolved_title or resolved_title == "热点参考结构":
                    resolved_title = asset.title

        creds = await self.config_repo.get_raw()
        director = GeminiDirectorProvider(creds)
        recipe = await director.analyze_reference_video(
            title=resolved_title,
            video_path=resolved_path,
            source_url=source_url,
            target_duration_hint=target_duration_hint,
            source_video_url=resolved_video_url,
        )
        return await self.recipes_repo.create(recipe)

    async def enhance_prompt(self, req: EnhancePromptRequest) -> EnhancePromptResponse:
        creds = await self.config_repo.get_raw()
        director = GeminiDirectorProvider(creds)
        template_name = req.template_id
        try:
            template_name = TemplateRegistry.create(req.template_id).name
        except ValueError:
            pass
        return await director.enhance_prompt(
            raw_prompt=req.raw_prompt,
            template_name=template_name,
            aspect_ratio=req.aspect_ratio,
            language=req.language,
            asset_handles=req.asset_handles,
        )

    async def list_recipes(self) -> list[ViralRecipe]:
        return await self.recipes_repo.list_all()

    async def delete_recipe(self, recipe_id: str) -> bool:
        return await self.recipes_repo.delete(recipe_id)

    async def create_and_plan_project(self, req: CreateProjectRequest) -> VideoProject:
        kit = await self.brand_kits_repo.get(req.brand_kit_id) if req.brand_kit_id else None
        raw_asset_ids: list[str] = list(req.asset_ids)
        if kit is not None:
            raw_asset_ids.extend(kit.anchor_asset_ids)
        merged_asset_ids = list(dict.fromkeys(raw_asset_ids))
        assets = (
            await self.assets_repo.get_by_ids(merged_asset_ids)
            if merged_asset_ids
            else await self.assets_repo.list_all()
        )
        recipe = await self.recipes_repo.get(req.recipe_id) if req.recipe_id else None
        template = TemplateRegistry.create(req.template_id)

        overrides = await self.config_repo.get_template_overrides()
        tpl_override = overrides.get(req.template_id, {})
        system_prompt = str(tpl_override.get("system_prompt") or "").strip()
        kit_clause = ""
        if kit is not None:
            pts = "、".join(kit.selling_points[:5])
            ban = "、".join(kit.forbidden_words[:5])
            kit_clause = f"视觉风格锁定：{kit.visual_style}。"
            if pts:
                kit_clause += f"核心卖点：{pts}。"
            if ban:
                kit_clause += f"严禁出现词汇：{ban}。"
        effective_brief = "\n".join(x for x in (system_prompt, kit_clause, req.brief) if x).strip()

        storyboard = template.build_storyboard(
            brief=effective_brief,
            aspect_ratio=req.aspect_ratio,
            language=req.language,
            assets=assets,
            target_duration_sec=req.target_duration_sec,
            recipe=recipe,
        )
        creds = await self.config_repo.get_raw()
        director = GeminiDirectorProvider(creds)
        storyboard = await director.refine_storyboard(
            brief=effective_brief,
            base_storyboard=storyboard,
            recipe=recipe,
        )

        selected_provider = req.provider_id or str(creds.get("default_provider_id") or "local_studio")
        selected_image_provider = req.image_provider_id or str(
            creds.get("default_image_provider_id") or "local_image"
        )
        display_tpl_name = str(tpl_override.get("name") or template.name)

        now = datetime.now(UTC)
        derived_title = req.title or f"{display_tpl_name} · {req.brief.strip()[:16]}"
        default_voice = req.voice_id or (
            "en-US-AndrewMultilingualNeural"
            if req.language == "English"
            else ("es-ES-AlvaroNeural" if req.language == "Español" else "zh-CN-YunxiNeural")
        )
        script_draft = build_initial_script_from_storyboard(
            title=derived_title,
            brief=req.brief,
            storyboard=storyboard,
            recipe=recipe,
        )
        project = VideoProject(
            id=f"prj_{uuid.uuid4().hex[:10]}",
            title=derived_title,
            brief=req.brief,
            template_id=req.template_id,
            provider_id=selected_provider,
            image_provider_id=selected_image_provider,
            aspect_ratio=req.aspect_ratio,
            language=req.language,
            voice_id=default_voice,
            bgm_mood=req.bgm_mood,
            target_duration_sec=req.target_duration_sec,
            variant_count=req.variant_count,
            recipe_id=req.recipe_id,
            asset_ids=[a.id for a in assets],
            status="planned",
            script_draft=script_draft,
            storyboard=storyboard,
            created_at=now,
            updated_at=now,
        )
        saved = await self.projects_repo.save(project)

        if req.auto_generate:
            saved = await self.trigger_all_shots_generation(saved.id, background=True)
        return saved

    async def polish_project_script(self, project_id: str, req: PolishScriptRequest) -> VideoProject:
        """AI 编剧多轮打磨前置商业剧本。"""

        project = await self.projects_repo.get(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")
        if project.script_draft is None:
            if project.storyboard is None:
                raise ValueError("当前任务缺少剧本与分镜基础数据")
            project.script_draft = build_initial_script_from_storyboard(
                title=project.title,
                brief=project.brief,
                storyboard=project.storyboard,
            )

        creds = await self.config_repo.get_raw()
        director = GeminiDirectorProvider(creds)
        project.script_draft = await director.polish_script(
            script=project.script_draft,
            instruction=req.instruction,
            quick_action=req.quick_action,
            language=project.language,
        )
        project.target_duration_sec = project.script_draft.target_duration_sec
        return await self.projects_repo.save(project)

    async def update_project_script(self, project_id: str, req: UpdateScriptRequest) -> VideoProject:
        """保存手动微调后的剧本内容、配音音色与定妆资产绑定。"""

        project = await self.projects_repo.get(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")
        if project.script_draft is None and project.storyboard is not None:
            project.script_draft = build_initial_script_from_storyboard(
                title=project.title,
                brief=project.brief,
                storyboard=project.storyboard,
            )

        if req.voice_id is not None:
            project.voice_id = req.voice_id
        if req.bgm_mood is not None:
            project.bgm_mood = req.bgm_mood
        if req.asset_ids is not None:
            project.asset_ids = list(req.asset_ids)

        if project.script_draft is not None:
            if req.title is not None:
                project.script_draft.title = req.title
                project.title = req.title
            if req.logline is not None:
                project.script_draft.logline = req.logline
            if req.tone is not None:
                project.script_draft.tone = req.tone
            if req.hook_strategy is not None:
                project.script_draft.hook_strategy = req.hook_strategy
            if req.scenes is not None:
                for idx, sc in enumerate(req.scenes, start=1):
                    sc.index = idx
                project.script_draft.scenes = req.scenes
                project.script_draft.target_duration_sec = int(round(sum(s.duration_sec for s in req.scenes)))
                project.target_duration_sec = project.script_draft.target_duration_sec

        return await self.projects_repo.save(project)

    async def compile_script_to_storyboard(self, project_id: str) -> VideoProject:
        """将定稿剧本无缝编译为结构化多幕分镜，并自动生成专业控镜提示词。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project not found: {project_id}")
        if project.script_draft is None:
            return project

        assets = await self.assets_repo.get_by_ids(project.asset_ids)
        image_ids = [a.id for a in assets if a.kind == "product_image"][:3]
        clip_ids = [a.id for a in assets if a.kind == "real_clip"]
        old_shots = project.storyboard.shots

        compiled_shots: list[ShotSpec] = []
        for idx, scene in enumerate(project.script_draft.scenes, start=1):
            prev = old_shots[idx - 1] if idx - 1 < len(old_shots) else None
            shot_id = prev.id if prev else f"shot_{idx}_{uuid.uuid4().hex[:6]}"
            compiled_prompt = compile_director_prompt(
                visual_summary=scene.visual_summary or scene.narration or scene.heading,
                camera_shot=scene.camera_shot,
                camera_motion=scene.camera_motion,
                lighting_mood=scene.lighting_mood,
                aspect_ratio=project.aspect_ratio,
            )
            clip_id = (
                prev.real_clip_asset_id
                if prev and prev.real_clip_asset_id
                else (
                    clip_ids[(idx - 1) % len(clip_ids)]
                    if clip_ids and scene.source_type in ("real_clip", "template_shell")
                    else None
                )
            )
            compiled_shots.append(
                ShotSpec(
                    id=shot_id,
                    index=idx,
                    act=scene.act,
                    title=scene.heading,
                    role=scene.act,
                    source_type=scene.source_type,
                    strategy_id=SOURCE_TO_STRATEGY[scene.source_type],
                    duration_sec=scene.duration_sec,
                    prompt=compiled_prompt,
                    narration=scene.narration,
                    subtitle_text=scene.subtitle_text or scene.heading,
                    reference_image_ids=image_ids if scene.source_type != "code_cta" else [],
                    real_clip_asset_id=clip_id,
                    hud_config=prev.hud_config if prev else {"header": "REC STUDIO VIEW"},
                    camera_shot=scene.camera_shot,
                    camera_motion=scene.camera_motion,
                    lighting_mood=scene.lighting_mood,
                    chain_from_previous=scene.chain_from_previous and idx > 1,
                    keyframe_status=prev.keyframe_status if prev else "idle",
                    keyframe_version=prev.keyframe_version if prev else 0,
                    keyframe_url=prev.keyframe_url if prev else None,
                    keyframe_path=prev.keyframe_path if prev else None,
                    audio_url=prev.audio_url if prev else None,
                    audio_path=prev.audio_path if prev else None,
                    voice_id=prev.voice_id if prev else None,
                    status=prev.status if prev else "planned",
                    version=prev.version if prev else 1,
                    video_url=prev.video_url if prev else None,
                    video_path=prev.video_path if prev else None,
                    provider_id=prev.provider_id if prev else None,
                )
            )

        project.storyboard.shots = compiled_shots
        project.storyboard.total_duration_sec = round(sum(s.duration_sec for s in compiled_shots), 1)
        project.storyboard.target_duration_sec = int(round(project.storyboard.total_duration_sec))
        project.target_duration_sec = project.storyboard.target_duration_sec
        return await self.projects_repo.save(project)

    async def generate_project_tts(self, project_id: str, req: GenerateTtsRequest) -> VideoProject:
        """并发为全部镜头或指定单镜合成真实多语种配音音轨。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        voice_id = req.voice_id or project.voice_id or "zh-CN-YunxiNeural"
        project.voice_id = voice_id
        creds = await self.config_repo.get_raw()
        tts = TtsProviderRegistry.create("edge_tts", storage=self.storage, credentials=creds)

        targets = [
            s
            for s in project.storyboard.shots
            if (req.shot_id is None or s.id == req.shot_id) and (s.narration or s.subtitle_text)
        ]
        sem = asyncio.Semaphore(4)

        async def _synth_one(shot: ShotSpec) -> None:
            async with sem:
                res = await tts.synthesize(
                    TtsRequest(
                        shot_id=shot.id,
                        text=shot.narration or shot.subtitle_text or shot.title,
                        voice_id=voice_id,
                        language=project.language,
                        version=shot.version,
                    )
                )
                shot.audio_path = str(res.audio_path)
                shot.audio_url = res.audio_url
                shot.voice_id = res.voice_id

        await asyncio.gather(*(_synth_one(s) for s in targets))
        return await self.projects_repo.save(project)

    async def add_shot(self, project_id: str, req: AddShotRequest) -> VideoProject:
        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        next_index = len(project.storyboard.shots) + 1
        new_shot = ShotSpec(
            id=f"shot_{next_index}_{uuid.uuid4().hex[:6]}",
            index=next_index,
            act=req.act,
            title=req.title,
            role=req.act,
            source_type=req.source_type,
            strategy_id=SOURCE_TO_STRATEGY[req.source_type],
            duration_sec=req.duration_sec,
            prompt=req.prompt or f"Cinematic continuation shot: {project.brief}",
            narration=req.narration or req.title,
            subtitle_text=req.subtitle_text or req.title,
            chain_from_previous=req.chain_from_previous and next_index > 1,
        )
        project.storyboard.shots.append(new_shot)
        project.storyboard.total_duration_sec = round(
            sum(s.duration_sec for s in project.storyboard.shots), 1
        )
        project.target_duration_sec = int(round(project.storyboard.total_duration_sec))
        return await self.projects_repo.save(project)

    async def delete_shot(self, project_id: str, shot_id: str) -> VideoProject:
        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")
        if len(project.storyboard.shots) <= 1:
            raise ValueError("分镜蓝图至少需要保留一个镜头")

        remaining = [s for s in project.storyboard.shots if s.id != shot_id]
        if len(remaining) == len(project.storyboard.shots):
            raise ValueError(f"Shot not found: {shot_id}")
        for idx, shot in enumerate(remaining, start=1):
            shot.index = idx
        project.storyboard.shots = remaining
        project.storyboard.total_duration_sec = round(sum(s.duration_sec for s in remaining), 1)
        project.target_duration_sec = int(round(project.storyboard.total_duration_sec))
        return await self.projects_repo.save(project)

    async def update_single_shot(
        self,
        project_id: str,
        shot_id: str,
        req: UpdateShotRequest,
    ) -> VideoProject:
        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        target = next((s for s in project.storyboard.shots if s.id == shot_id), None)
        if target is None:
            raise ValueError(f"Shot not found: {shot_id}")

        if req.act is not None:
            target.act = req.act
        if req.title is not None:
            target.title = req.title
        if req.source_type is not None:
            target.source_type = req.source_type
            target.strategy_id = SOURCE_TO_STRATEGY[req.source_type]
        if req.duration_sec is not None:
            target.duration_sec = req.duration_sec
        if req.prompt is not None:
            target.prompt = req.prompt
        if req.narration is not None:
            target.narration = req.narration
        if req.subtitle_text is not None:
            target.subtitle_text = req.subtitle_text
        director_changed = False
        if req.camera_shot is not None:
            target.camera_shot = req.camera_shot
            director_changed = True
        if req.camera_motion is not None:
            target.camera_motion = req.camera_motion
            director_changed = True
        if req.lighting_mood is not None:
            target.lighting_mood = req.lighting_mood
            director_changed = True
        if director_changed and req.prompt is None:
            target.prompt = compile_director_prompt(
                visual_summary=target.narration or target.title,
                camera_shot=target.camera_shot,
                camera_motion=target.camera_motion,
                lighting_mood=target.lighting_mood,
                aspect_ratio=project.aspect_ratio,
            )
        if req.real_clip_asset_id is not None:
            target.real_clip_asset_id = req.real_clip_asset_id or None
        if req.chain_from_previous is not None:
            target.chain_from_previous = req.chain_from_previous

        project.storyboard.total_duration_sec = round(
            sum(s.duration_sec for s in project.storyboard.shots), 1
        )
        return await self.projects_repo.save(project)

    async def trigger_all_keyframes(self, project_id: str, *, background: bool = True) -> VideoProject:
        """批量并发生成全部分镜的高清首帧画板，支持后台非阻塞执行。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        project.status = "keyframes_generating"
        for shot in project.storyboard.shots:
            if shot.source_type != "code_cta":
                shot.keyframe_status = "generating"
        saved = await self.projects_repo.save(project)

        if background:
            execution_engine.dispatch_keyframes(project_id)
            return saved

        await execution_engine.run_keyframes(project_id)
        updated = await self.projects_repo.get(project_id)
        assert updated is not None
        return updated

    async def redraw_single_keyframe(
        self,
        project_id: str,
        shot_id: str,
        req: RedrawKeyframeRequest,
    ) -> VideoProject:
        """单独重画某一镜的高清首帧图，极低成本确认画质与构图。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        target = next((s for s in project.storyboard.shots if s.id == shot_id), None)
        if target is None:
            raise ValueError(f"Shot not found: {shot_id}")

        if req.prompt:
            target.prompt = req.prompt
        if req.image_provider_id:
            project.image_provider_id = req.image_provider_id

        assets = await self.assets_repo.get_by_ids(project.asset_ids)
        creds = await self.config_repo.get_raw()
        image_provider = ImageProviderRegistry.create(
            project.image_provider_id or str(creds.get("default_image_provider_id") or "local_image"),
            storage=self.storage,
            credentials=creds,
        )
        next_ver = target.keyframe_version + 1
        res = await image_provider.generate_keyframe(
            KeyframeRequest(
                shot_id=target.id,
                prompt=target.prompt,
                aspect_ratio=project.aspect_ratio,
                reference_image_paths=_resolve_ref_paths(target, {a.id: a for a in assets}),
                version=next_ver,
                title=target.title,
                act=target.act,
            )
        )
        target.keyframe_version = next_ver
        target.keyframe_url = res.image_url
        target.keyframe_path = str(res.image_path)
        target.keyframe_status = "ready"
        target.cost_cny = round(target.cost_cny + res.cost_cny, 2)
        project.total_cost_cny = round(sum(s.cost_cny for s in project.storyboard.shots), 2)
        return await self.projects_repo.save(project)

    async def trigger_all_shots_generation(self, project_id: str, *, background: bool = True) -> VideoProject:
        """触发多镜并发扇出与尾帧接力视频生成，长片不阻塞 HTTP。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        project.status = "generating"
        for shot in project.storyboard.shots:
            if shot.status != "ready" or not shot.video_path:
                shot.status = "generating"
        saved = await self.projects_repo.save(project)

        if background:
            execution_engine.dispatch_videos(project_id)
            return saved

        await execution_engine.run_videos(project_id)
        updated = await self.projects_repo.get(project_id)
        assert updated is not None
        return updated

    async def redraw_single_shot(
        self,
        project_id: str,
        shot_id: str,
        req: RedrawShotRequest,
    ) -> VideoProject:
        """对单个镜头执行定向重抽，自动沿用锁定首帧或上一镜末帧。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        shots = project.storyboard.shots
        target_pos = next((i for i, s in enumerate(shots) if s.id == shot_id), None)
        if target_pos is None:
            raise ValueError(f"Shot not found: {shot_id}")
        target = shots[target_pos]

        if req.prompt:
            target.prompt = req.prompt
        if req.real_clip_asset_id is not None:
            target.real_clip_asset_id = req.real_clip_asset_id
        if req.provider_id:
            project.provider_id = req.provider_id

        target.version += 1
        target.status = "generating"
        project.redraw_count += 1
        await self.projects_repo.save(project)

        first_frame_override: Path | None = None
        if target.chain_from_previous and target_pos > 0:
            prev = shots[target_pos - 1]
            if prev.video_path and Path(prev.video_path).exists():
                tail_png = self.storage.allocate_path("frames", ".png", prefix=f"{target.id}_chain_in")
                first_frame_override = await extract_last_frame(Path(prev.video_path), tail_png)

        assets = await self.assets_repo.get_by_ids(project.asset_ids)
        creds = await self.config_repo.get_raw()
        director = GeminiDirectorProvider(creds)
        raw_provider = ProviderRegistry.create(project.provider_id, storage=self.storage, credentials=creds)
        provider = build_provider_chain(
            raw_provider,
            director=director,
            enable_vlm_qa=bool(creds.get("enable_vlm_qa", True)),
            max_qa_retries=int(creds.get("max_qa_retries", 1)),
            enable_ledger=True,
            enable_cache=False,
        )
        started = time.perf_counter()
        strategy = StrategyRegistry.create(target.strategy_id)
        res = await strategy.execute(
            ShotExecutionContext(
                shot=target,
                aspect_ratio=project.aspect_ratio,
                language=project.language,
                storage=self.storage,
                provider=provider,
                assets_by_id={a.id: a for a in assets},
                first_frame_override=first_frame_override,
                project_id=project.id,
            )
        )
        target.video_path = str(res.video_path)
        target.video_url = res.video_url
        target.provider_id = res.provider_id
        target.cost_cny = round(target.cost_cny + res.cost_cny, 2)
        target.elapsed_sec = res.elapsed_sec
        target.qa = res.qa
        target.status = "ready"
        target.error_message = None
        if res.external_job_id:
            target.external_job_id = res.external_job_id
        target.is_draft = res.is_draft

        project.total_cost_cny = round(sum(s.cost_cny for s in shots), 2)
        project.total_elapsed_sec = round(project.total_elapsed_sec + (time.perf_counter() - started), 1)
        project.status = "ready" if all(s.status == "ready" for s in shots) else "failed"
        return await self.projects_repo.save(project)

    async def compose_project(
        self,
        project_id: str,
        req: ComposeProjectRequest,
    ) -> VideoProject:
        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"Project storyboard not found: {project_id}")

        if not all(s.status == "ready" and s.video_path for s in project.storyboard.shots):
            project = await self.trigger_all_shots_generation(project_id, background=False)
            assert project.storyboard is not None

        template = TemplateRegistry.create(project.template_id)
        variant_count = req.variant_count or project.variant_count
        project.variant_count = variant_count
        if req.bgm_mood is not None:
            project.bgm_mood = req.bgm_mood

        enable_hud = req.enable_hud_shell if req.enable_hud_shell is not None else template.supports_hud_shell

        started = time.perf_counter()
        composer = build_composer_chain(BaseFFmpegComposer())
        render_ctx = RenderContext(
            project_id=project.id,
            title=project.title,
            aspect_ratio=project.aspect_ratio,
            shots=project.storyboard.shots,
            storage=self.storage,
            variant_count=variant_count,
            burn_subtitles=req.burn_subtitles,
            enable_hud_shell=enable_hud,
            bgm_mood=project.bgm_mood,
            use_tts_audio=req.use_tts_audio,
            audio_mix_mode=req.audio_mix_mode,
            subtitle_style=req.subtitle_style,
            hud_theme=req.hud_theme,
        )
        artifact = await composer.render(render_ctx)
        render_qa = await probe_video_qa(artifact.master_path)
        elapsed = round(time.perf_counter() - started, 2)

        export_manifest = {
            "protocol_version": "1.0",
            "project_id": project.id,
            "template_id": project.template_id,
            "aspect_ratio": project.aspect_ratio,
            "language": project.language,
            "master_video_url": artifact.master_url,
            "duration_sec": artifact.duration_sec,
            "render_qa": render_qa,
            "captions": [s.subtitle_text for s in project.storyboard.shots],
            "variants": [
                {
                    "index": v.variant_index,
                    "label": v.label,
                    "video_url": v.video_url,
                    "fingerprint_note": v.fingerprint_note,
                }
                for v in artifact.variants
            ],
        }

        project.compose_result = ComposeResult(
            master_video_url=artifact.master_url,
            master_file_path=str(artifact.master_path),
            duration_sec=artifact.duration_sec,
            compose_elapsed_sec=elapsed,
            variants=artifact.variants,
            export_manifest=export_manifest,
        )
        project.total_elapsed_sec = round(project.total_elapsed_sec + elapsed, 1)
        project.status = "composed"
        saved = await self.projects_repo.save(project)
        await event_bus.publish(
            project.id,
            {
                "type": "composed",
                "master_video_url": artifact.master_url,
                "variant_count": len(artifact.variants),
            },
        )
        return saved

    async def list_projects(self) -> list[VideoProject]:
        return await self.projects_repo.list_all()

    async def get_project(self, project_id: str) -> VideoProject | None:
        return await self.projects_repo.get(project_id)

    async def delete_project(self, project_id: str) -> bool:
        return await self.projects_repo.delete(project_id)

    async def update_approval(self, project_id: str, approved: bool) -> VideoProject:
        project = await self.projects_repo.get(project_id)
        if project is None:
            raise ValueError(f"Project not found: {project_id}")
        project.approved = approved
        return await self.projects_repo.save(project)

    async def get_metrics(self) -> MetricsOverview:
        return await self.projects_repo.metrics()

    # ------------------------------------------------------------------
    # Flow 模式对话制片 Agent 与统一项目媒体空间用例
    # ------------------------------------------------------------------

    async def list_flow_sessions(self) -> list[FlowSession]:
        sessions = await self.flow_repo.list_all()
        all_assets = await self.assets_repo.list_all()
        counts: dict[str, int] = {}
        for asset in all_assets:
            sid = str(asset.metadata.get("session_id") or "")
            if sid:
                counts[sid] = counts.get(sid, 0) + 1
        return [s.model_copy(update={"asset_count": counts.get(s.id, 0)}) for s in sessions]

    async def get_flow_session(self, session_id: str) -> FlowSession | None:
        session = await self.flow_repo.get(session_id)
        if session is None:
            return None
        session_assets = await self.list_assets(session_id=session_id)
        return session.model_copy(update={"asset_count": len(session_assets)})

    async def create_flow_session(self, req: CreateFlowSessionRequest) -> FlowSession:
        creds = await self.config_repo.get_raw()
        now = datetime.now(UTC)
        default_title = (
            req.title.strip() if req.title and req.title.strip() else now.strftime("%m月%d日 %H:%M")
        )

        if req.settings is not None:
            settings = req.settings
        else:
            default_img = str(creds.get("default_image_provider_id") or "local_image")
            default_vid = str(creds.get("default_provider_id") or "local_studio")
            settings = FlowDefaultSettings(
                image_provider_id=default_img,
                video_provider_id=default_vid,
            )

        session = FlowSession(
            id=f"flw_{uuid.uuid4().hex[:10]}",
            title=default_title,
            settings=settings,
            memory=FlowProjectMemory(knowledge_notes=req.knowledge_notes.strip()),
            messages=[],
            asset_count=0,
            created_at=now,
            updated_at=now,
        )
        return await self.flow_repo.save(session)

    async def update_flow_settings(
        self,
        session_id: str,
        req: UpdateFlowSettingsRequest,
    ) -> FlowSession:
        session = await self.flow_repo.get(session_id)
        if session is None:
            raise ValueError(f"对话项目不存在: {session_id}")

        if req.title is not None and req.title.strip():
            session.title = req.title.strip()
        if req.knowledge_notes is not None:
            session.memory.knowledge_notes = req.knowledge_notes.strip()

        settings_patch = req.model_dump(
            include={
                "image_provider_id",
                "image_aspect_ratio",
                "image_count",
                "video_provider_id",
                "video_aspect_ratio",
                "video_duration_sec",
                "video_count",
                "voice_id",
                "deep_thinking",
                "best_of_n",
                "brand_kit_id",
            },
            exclude_none=True,
        )
        if "brand_kit_id" in settings_patch and not settings_patch["brand_kit_id"]:
            settings_patch["brand_kit_id"] = None
        if settings_patch:
            session.settings = session.settings.model_copy(update=settings_patch)
        if session.settings.brand_kit_id:
            kit = await self.brand_kits_repo.get(session.settings.brand_kit_id)
            if kit is not None:
                session.memory.subject_name = kit.name
                session.memory.visual_style = kit.visual_style
                if kit.selling_points:
                    session.memory.knowledge_notes = "；".join(kit.selling_points)

        saved = await self.flow_repo.save(session)
        session_assets = await self.list_assets(session_id=session_id)
        return saved.model_copy(update={"asset_count": len(session_assets)})

    async def delete_flow_session(self, session_id: str) -> bool:
        return await self.flow_repo.delete(session_id)

    async def send_flow_message(
        self,
        session_id: str,
        req: SendFlowMessageRequest,
        *,
        on_event=None,
    ) -> tuple[FlowSession, FlowChatMessage]:
        """执行一轮 Flow 对话制片任务，实时产出多视角图、视频与语音并自动回写资产池。"""

        session = await self.flow_repo.get(session_id)
        if session is None:
            raise ValueError(f"对话项目不存在: {session_id}")

        all_assets = await self.assets_repo.list_all()
        assets_by_id = {a.id: a for a in all_assets}
        session_assets = [a for a in all_assets if a.metadata.get("session_id") == session_id]

        # 合并显式附带的资产 ID、绑定定妆卡锚点图以及在输入文本中通过 @ 引用的资产
        attached_ids = list(dict.fromkeys(req.attached_asset_ids))
        if session.settings.brand_kit_id:
            kit = await self.brand_kits_repo.get(session.settings.brand_kit_id)
            if kit is not None:
                for aid in kit.anchor_asset_ids:
                    if aid not in attached_ids:
                        attached_ids.append(aid)
        for asset in all_assets:
            if asset.tag_handle and asset.tag_handle in req.text and asset.id not in attached_ids:
                attached_ids.append(asset.id)
        attached_assets = [assets_by_id[aid] for aid in attached_ids if aid in assets_by_id]

        creds = await self.config_repo.get_raw()
        agent = FlowDirectorAgent(
            storage=self.storage,
            credentials=creds,
            register_asset=self.register_asset,
        )
        user_msg, assistant_msg = await agent.run_turn(
            session=session,
            user_text=req.text,
            attached_assets=attached_assets,
            session_assets=session_assets,
            deep_thinking=req.deep_thinking,
            on_event=on_event,
        )

        # 首轮消息自动提炼更具辨识度的项目标题
        if not session.messages and session.memory.subject_name:
            session.title = f"{session.memory.subject_name} 创作空间"[:40]
        elif not session.messages:
            session.title = req.text.strip()[:22]

        session.messages.extend([user_msg, assistant_msg])
        saved = await self.flow_repo.save(session)
        latest_assets = await self.list_assets(session_id=session_id)
        saved = saved.model_copy(update={"asset_count": len(latest_assets)})
        return saved, assistant_msg

    async def promote_flow_session_to_project(
        self,
        session_id: str,
        req: PromoteFlowSessionRequest,
    ) -> VideoProject:
        """将对话创作中沉淀的图视资产一键转入四步制片工作台，进入精剪字幕与矩阵裂变。"""

        session = await self.flow_repo.get(session_id)
        if session is None:
            raise ValueError(f"对话项目不存在: {session_id}")

        session_assets = list(reversed(await self.list_assets(session_id=session_id)))
        gen_videos = [a for a in session_assets if a.kind == "generated_video"]
        gen_images = [a for a in session_assets if a.kind == "generated_image"]
        gen_audios = [a for a in session_assets if a.kind == "generated_audio"]
        uploaded_images = [a for a in session_assets if a.kind == "product_image"]

        if not gen_videos and not gen_images:
            raise ValueError("当前对话项目尚未生成任何图片或视频资产，请先通过对话生成内容")

        now = datetime.now(UTC)
        shots: list[ShotSpec] = []
        ref_ids = [a.id for a in (gen_images or uploaded_images)[:3]]

        if gen_videos:
            for idx, vid in enumerate(gen_videos, start=1):
                matched_img = (
                    gen_images[idx - 1]
                    if idx - 1 < len(gen_images)
                    else (gen_images[0] if gen_images else None)
                )
                matched_audio = (
                    gen_audios[idx - 1]
                    if idx - 1 < len(gen_audios)
                    else (gen_audios[0] if idx == 1 and gen_audios else None)
                )
                dur = max(2.0, min(15.0, float(vid.duration_sec or session.settings.video_duration_sec)))
                shots.append(
                    ShotSpec(
                        id=f"shot_{idx}_{uuid.uuid4().hex[:6]}",
                        index=idx,
                        act="展示" if idx == 1 else "深化",
                        title=vid.title[:28],
                        role="对话直出镜头",
                        source_type="ai_i2v",
                        strategy_id="reference_i2v",
                        duration_sec=dur,
                        prompt=f"Promoted from Flow session: {vid.title}",
                        narration=session.memory.knowledge_notes[:80] or vid.title,
                        subtitle_text=vid.title[:22],
                        reference_image_ids=ref_ids,
                        keyframe_status="ready" if matched_img else "idle",
                        keyframe_version=1 if matched_img else 0,
                        keyframe_url=matched_img.file_url if matched_img else None,
                        keyframe_path=matched_img.file_path if matched_img else None,
                        audio_url=matched_audio.file_url if matched_audio else None,
                        audio_path=matched_audio.file_path if matched_audio else None,
                        voice_id=session.settings.voice_id if matched_audio else None,
                        status="ready",
                        version=1,
                        video_url=vid.file_url,
                        video_path=vid.file_path,
                        provider_id=str(
                            vid.metadata.get("provider_id") or session.settings.video_provider_id
                        ),
                    )
                )
        else:
            for idx, img in enumerate(gen_images, start=1):
                dur = max(4.0, min(10.0, float(session.settings.video_duration_sec)))
                shots.append(
                    ShotSpec(
                        id=f"shot_{idx}_{uuid.uuid4().hex[:6]}",
                        index=idx,
                        act="展示",
                        title=img.title[:28],
                        role="建模首帧",
                        source_type="ai_i2v",
                        strategy_id="reference_i2v",
                        duration_sec=dur,
                        prompt=f"Animate locked studio render {img.title} with smooth commercial camera orbit",
                        narration=img.title,
                        subtitle_text=img.title[:22],
                        reference_image_ids=[img.id],
                        keyframe_status="ready",
                        keyframe_version=1,
                        keyframe_url=img.file_url,
                        keyframe_path=img.file_path,
                        status="planned",
                        version=1,
                    )
                )

        total_dur = round(sum(s.duration_sec for s in shots), 1)
        aspect = session.settings.video_aspect_ratio
        storyboard = Storyboard(
            template_id="hook_mix",
            aspect_ratio=aspect,
            language=req.language,
            target_duration_sec=max(8, min(300, int(round(total_dur)))),
            total_duration_sec=total_dur,
            shots=shots,
        )
        proj_title = req.title.strip() if req.title and req.title.strip() else f"{session.title} · 精剪成片"
        brief_text = session.memory.knowledge_notes or (
            session.messages[0].text if session.messages else session.title
        )
        script_draft = build_initial_script_from_storyboard(
            title=proj_title,
            brief=brief_text,
            storyboard=storyboard,
        )
        project = VideoProject(
            id=f"prj_{uuid.uuid4().hex[:10]}",
            title=proj_title,
            brief=brief_text,
            template_id="hook_mix",
            provider_id=session.settings.video_provider_id,
            image_provider_id=session.settings.image_provider_id,
            aspect_ratio=aspect,
            language=req.language,
            voice_id=session.settings.voice_id,
            bgm_mood="none",
            target_duration_sec=storyboard.target_duration_sec,
            variant_count=req.variant_count,
            asset_ids=[a.id for a in session_assets],
            status="ready" if gen_videos else "keyframes_ready",
            script_draft=script_draft,
            storyboard=storyboard,
            created_at=now,
            updated_at=now,
        )
        saved_proj = await self.projects_repo.save(project)
        session.linked_project_id = saved_proj.id
        await self.flow_repo.save(session)
        return saved_proj

    # ------------------------------------------------------------------
    # 应用层创作工坊：商业图片批量生成 & 多页轮播图文创作
    # ------------------------------------------------------------------

    async def generate_studio_images(
        self,
        req: GenerateStudioImagesRequest,
        *,
        transparent_background: bool = False,
        best_of_n: bool = False,
    ) -> StudioImageBatchResponse:
        """调用所选生图引擎并发生成商业主图或场景图（支持参考精选、画幅守卫与 Best-of-2 选优）。"""

        started = time.perf_counter()
        creds = await self.config_repo.get_raw()
        provider = ImageProviderRegistry.create(
            req.image_provider_id or str(creds.get("default_image_provider_id") or "local_image"),
            storage=self.storage,
            credentials=creds,
        )
        kit = await self.brand_kits_repo.get(req.brand_kit_id) if req.brand_kit_id else None
        raw_ref_ids: list[str] = list(req.reference_asset_ids)
        if kit is not None:
            raw_ref_ids.extend(kit.anchor_asset_ids)
        merged_ref_ids = list(dict.fromkeys(raw_ref_ids))
        ref_assets = await self.assets_repo.get_by_ids(merged_ref_ids)
        ref_selector = ReferenceImageSelector(creds)
        best_selector = BestImageSelector(creds)
        use_transparent = transparent_background or req.transparent_background
        use_best = best_of_n or req.best_of_n or bool(creds.get("enable_best_of_n_keyframes", False))
        num_candidates = 2 if use_best else 1
        enriched_prompt = (
            f"{req.prompt}。视觉风格严格遵循：{kit.visual_style}" if kit else req.prompt
        )
        sel = await ref_selector.select(assets=ref_assets, prompt=enriched_prompt, max_refs=4)
        ref_paths = sel.selected_paths or [Path(a.file_path) for a in ref_assets if Path(a.file_path).exists()][:6]
        style_label = IMAGE_STYLE_PRESETS.get(req.style_preset, ("", ""))[0]
        group_name = req.project_group.strip() or (kit.name if kit else "图片创作")

        async def _gen_one(idx: int):
            compiled = compile_studio_image_prompt(sel.compiled_prompt or enriched_prompt, req.style_preset, idx)
            res = await best_selector.generate_best(
                provider=provider,
                request=KeyframeRequest(
                    shot_id=f"img_{uuid.uuid4().hex[:8]}_{idx}",
                    prompt=compiled,
                    aspect_ratio=req.aspect_ratio,
                    reference_image_paths=ref_paths,
                    version=idx,
                    title=style_label or req.prompt.strip()[:16],
                    act=style_label,
                    transparent_background=use_transparent,
                    num_candidates=num_candidates,
                ),
                num_candidates=num_candidates,
            )
            return idx, res

        generated = await asyncio.gather(*(_gen_one(i) for i in range(1, req.count + 1)))
        saved_assets: list[AssetItem] = []
        base_title = style_label or req.prompt.strip()[:14] or "商业图片"
        for idx, res in generated:
            asset = await self.register_asset(
                group_name=group_name,
                tag_handle=f"@{base_title[:8]}_{idx}",
                title=f"{base_title} {idx}",
                kind="generated_image",
                file_path=res.image_path,
                file_url=res.image_url,
                metadata={
                    "source": "image_studio",
                    "style_preset": req.style_preset,
                    "provider_id": res.provider_id,
                    "aspect_ratio": req.aspect_ratio,
                },
            )
            saved_assets.append(asset)

        return StudioImageBatchResponse(
            style_preset=req.style_preset,
            elapsed_sec=round(time.perf_counter() - started, 1),
            assets=saved_assets,
        )

    async def generate_carousel(self, req: GenerateCarouselRequest) -> CarouselDeckResponse:
        """多页图文创作：策划多页叙事 -> 并发生成底图 -> 程序化排版 -> 按项目自动入库。"""

        started = time.perf_counter()
        creds = await self.config_repo.get_raw()
        plan = await plan_carousel_slides(
            topic=req.topic,
            template_id=req.template_id,
            page_count=req.page_count,
            language=req.language,
            credentials=creds,
        )
        provider = ImageProviderRegistry.create(
            req.image_provider_id or str(creds.get("default_image_provider_id") or "local_image"),
            storage=self.storage,
            credentials=creds,
        )
        ref_assets = await self.assets_repo.get_by_ids(req.reference_asset_ids)
        ref_paths = [Path(a.file_path) for a in ref_assets if Path(a.file_path).exists()][:6]
        group_name = req.project_group.strip() or plan.title[:24] or "图文创作"

        sem = asyncio.Semaphore(4)

        async def _render_slide(slide):
            async with sem:
                raw_res = await provider.generate_keyframe(
                    KeyframeRequest(
                        shot_id=f"car_{uuid.uuid4().hex[:6]}_p{slide.index}",
                        prompt=slide.prompt,
                        aspect_ratio=req.aspect_ratio,
                        reference_image_paths=ref_paths,
                        version=slide.index,
                        title=slide.headline,
                        act=slide.role,
                    )
                )
                final_path = raw_res.image_path
                final_url = raw_res.image_url
                if req.overlay_text:
                    card_path = self.storage.allocate_path(
                        "frames", ".png", prefix=f"carousel_p{slide.index}"
                    )
                    await asyncio.to_thread(
                        render_carousel_slide_card,
                        raw_res.image_path,
                        card_path,
                        page_index=slide.index,
                        total_pages=len(plan.slides),
                        role=slide.role,
                        headline=slide.headline,
                        body=slide.body,
                    )
                    final_path = card_path
                    final_url = self.storage.to_public_url(card_path)
                return slide, final_path, final_url, raw_res.provider_id

        rendered = await asyncio.gather(*(_render_slide(s) for s in plan.slides))
        outputs: list[CarouselSlideOutput] = []
        for slide, final_path, final_url, prov_id in rendered:
            asset = await self.register_asset(
                group_name=group_name,
                tag_handle=f"@图文_P{slide.index}",
                title=f"P{slide.index} {slide.headline[:18]}",
                kind="generated_image",
                file_path=final_path,
                file_url=final_url,
                metadata={
                    "source": "carousel_studio",
                    "slide_index": slide.index,
                    "provider_id": prov_id,
                    "aspect_ratio": req.aspect_ratio,
                },
            )
            outputs.append(
                CarouselSlideOutput(
                    index=slide.index,
                    role=slide.role,
                    headline=slide.headline,
                    body=slide.body,
                    prompt=slide.prompt,
                    image_url=asset.file_url,
                    asset_id=asset.id,
                )
            )

        return CarouselDeckResponse(
            title=plan.title,
            template_id=req.template_id,
            caption=plan.caption,
            hashtags=plan.hashtags,
            elapsed_sec=round(time.perf_counter() - started, 1),
            slides=outputs,
        )

    async def redraw_carousel_slide(
        self,
        req: RedrawCarouselSlideRequest,
    ) -> CarouselSlideOutput:
        """单独重绘或改字刷新图文合集中的某一页并归档。"""

        creds = await self.config_repo.get_raw()
        provider = ImageProviderRegistry.create(
            req.image_provider_id or str(creds.get("default_image_provider_id") or "local_image"),
            storage=self.storage,
            credentials=creds,
        )
        ref_assets = await self.assets_repo.get_by_ids(req.reference_asset_ids)
        ref_paths = [Path(a.file_path) for a in ref_assets if Path(a.file_path).exists()][:6]
        raw_res = await provider.generate_keyframe(
            KeyframeRequest(
                shot_id=f"car_re_{uuid.uuid4().hex[:6]}_p{req.index}",
                prompt=req.prompt,
                aspect_ratio=req.aspect_ratio,
                reference_image_paths=ref_paths,
                version=req.index + 1,
                title=req.headline,
                act=req.role,
            )
        )
        final_path = raw_res.image_path
        final_url = raw_res.image_url
        if req.overlay_text:
            card_path = self.storage.allocate_path("frames", ".png", prefix=f"carousel_re_p{req.index}")
            await asyncio.to_thread(
                render_carousel_slide_card,
                raw_res.image_path,
                card_path,
                page_index=req.index,
                total_pages=req.total_pages,
                role=req.role,
                headline=req.headline,
                body=req.body,
            )
            final_path = card_path
            final_url = self.storage.to_public_url(card_path)

        asset = await self.register_asset(
            group_name=req.project_group.strip() or "图文创作",
            tag_handle=f"@图文_P{req.index}",
            title=f"P{req.index} {req.headline[:18]}",
            kind="generated_image",
            file_path=final_path,
            file_url=final_url,
            metadata={
                "source": "carousel_studio",
                "slide_index": req.index,
                "provider_id": raw_res.provider_id,
                "aspect_ratio": req.aspect_ratio,
            },
        )
        return CarouselSlideOutput(
            index=req.index,
            role=req.role,
            headline=req.headline,
            body=req.body,
            prompt=req.prompt,
            image_url=asset.file_url,
            asset_id=asset.id,
        )

    # ------------------------------------------------------------------
    # P0/P1/P2 高阶能力：任务账本断点续查、Draft 升格、开放接口记录、ComfyUI 隔离扩展
    # ------------------------------------------------------------------

    async def list_provider_jobs(self, limit: int = 100) -> list[ProviderJobRecord]:
        return await self.provider_jobs_repo.list_recent(limit=limit)

    async def list_open_api_jobs(self, limit: int = 100) -> list[OpenApiJobRecord]:
        return await self.open_jobs_repo.list_recent(limit=limit)

    async def resume_provider_job(self, job_id: str) -> ProviderJobRecord:
        """基于已持久化的 external_job_id 零重复扣费断点续查，并自动回填目标分镜。"""

        record = await self.provider_jobs_repo.get(job_id)
        if record is None:
            raise ValueError(f"任务账本记录不存在: {job_id}")
        if not record.external_job_id:
            raise ValueError("该记录尚未获得远端任务 ID，无法断点续查")

        creds = await self.config_repo.get_raw()
        provider = ProviderRegistry.create(record.provider_id, storage=self.storage, credentials=creds)
        snap = record.request_snapshot or {}
        raw_dur = snap.get("duration_sec")
        dur_val = float(raw_dur) if isinstance(raw_dur, (int, float, str)) else (record.duration_sec or 8.0)
        req = VideoGenerationRequest(
            shot_id=str(snap.get("shot_id") or record.shot_id or job_id),
            prompt=str(snap.get("prompt") or ""),
            duration_sec=dur_val,
            aspect_ratio=str(snap.get("aspect_ratio") or "9:16"),  # type: ignore[arg-type]
            resolution=str(snap.get("resolution") or "720p"),
            draft_mode=bool(snap.get("draft_mode", record.is_draft)),
            project_id=record.project_id,
        )
        res = await provider.resume(record.external_job_id, req)
        updated = await self.provider_jobs_repo.mark_completed(
            record.id,
            external_job_id=res.external_job_id or record.external_job_id,
            output_url=res.video_url,
            output_path=str(res.video_path),
            duration_sec=res.duration_sec,
            cost_cny=res.cost_cny,
            is_draft=res.is_draft,
        )

        # 若该任务关联某个制片项目的镜头，自动把恢复下来的成片写回分镜
        if record.project_id and record.shot_id:
            project = await self.projects_repo.get(record.project_id)
            if project and project.storyboard:
                target = next((s for s in project.storyboard.shots if s.id == record.shot_id), None)
                if target is not None:
                    target.video_url = res.video_url
                    target.video_path = str(res.video_path)
                    target.status = "ready"
                    target.error_message = None
                    target.external_job_id = res.external_job_id or record.external_job_id
                    project.status = (
                        "ready"
                        if all(s.status == "ready" for s in project.storyboard.shots)
                        else project.status
                    )
                    await self.projects_repo.save(project)

        assert updated is not None
        return updated

    async def promote_draft_shot(
        self,
        project_id: str,
        shot_id: str,
        req: PromoteDraftShotRequest,
    ) -> VideoProject:
        """将 Seedance 480p Draft 镜头按已锁定的 draft_task_id 升格渲染为 1080p 或 4K 成片。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"项目不存在: {project_id}")
        target = next((s for s in project.storyboard.shots if s.id == shot_id), None)
        if target is None:
            raise ValueError(f"镜头不存在: {shot_id}")
        if not target.external_job_id:
            raise ValueError("该镜头缺少可用的预演草稿任务 ID")

        creds = await self.config_repo.get_raw()
        provider_id = target.provider_id or project.provider_id
        raw_provider = ProviderRegistry.create(provider_id, storage=self.storage, credentials=creds)
        director = GeminiDirectorProvider(creds)
        provider = build_provider_chain(
            raw_provider,
            director=director,
            enable_vlm_qa=False,
            enable_ledger=True,
            enable_cache=False,
        )
        res = await provider.generate(
            VideoGenerationRequest(
                shot_id=target.id,
                prompt=target.prompt,
                duration_sec=target.duration_sec,
                aspect_ratio=project.aspect_ratio,
                resolution=req.resolution,
                draft_mode=False,
                draft_task_id=target.external_job_id,
                project_id=project.id,
                version=target.version + 1,
                title=target.title,
            )
        )
        target.version += 1
        target.video_path = str(res.video_path)
        target.video_url = res.video_url
        target.is_draft = False
        if res.external_job_id:
            target.external_job_id = res.external_job_id
        target.cost_cny = round(target.cost_cny + res.cost_cny, 2)
        target.status = "ready"
        project.total_cost_cny = round(sum(s.cost_cny for s in project.storyboard.shots), 2)
        return await self.projects_repo.save(project)

    async def get_comfyui_status(self) -> ComfyUiStatusResponse:
        raw = await self.config_repo.get_raw()
        client = ComfyUIWorkerClient(str(raw.get("comfyui_base_url") or ""), self.storage)
        return await client.check_health()

    async def run_comfyui_task(self, req: ComfyUiTaskRequest) -> ComfyUiTaskResult:
        source_asset = await self.assets_repo.get(req.source_asset_id)
        if source_asset is None or not Path(source_asset.file_path).exists():
            raise ValueError("源素材不存在或本地文件缺失")
        raw = await self.config_repo.get_raw()
        client = ComfyUIWorkerClient(str(raw.get("comfyui_base_url") or ""), self.storage)
        out_path, prompt_id, mode, note = await client.run_workflow(
            workflow_type=req.workflow_type,
            source_path=Path(source_asset.file_path),
            prompt=req.prompt,
        )
        label_map = {
            "remove_background": "透明去背",
            "depth_control_render": "结构重绘",
            "image_to_3d_turntable": "多视角图板",
        }
        suffix = label_map.get(req.workflow_type, "增强")
        saved_asset = await self.register_asset(
            group_name=req.project_group.strip() or source_asset.group_name,
            tag_handle=f"@{source_asset.title[:8]}_{suffix}",
            title=f"{source_asset.title} {suffix}",
            kind="generated_image",
            file_path=out_path,
            file_url=self.storage.to_public_url(out_path),
            metadata={
                "source": "comfyui_worker",
                "workflow_type": req.workflow_type,
                "mode": mode,
                "source_asset_id": source_asset.id,
            },
        )
        return ComfyUiTaskResult(
            workflow_type=req.workflow_type,
            prompt_id=prompt_id,
            mode=mode,
            output_asset=saved_asset,
            note=note,
        )

    # ------------------------------------------------------------------
    # 主体定妆与品牌风格卡（Brand Kits）及智能引擎推荐（借鉴 Loomic / OpenMontage）
    # ------------------------------------------------------------------

    async def list_brand_kits(self) -> list[BrandKitItem]:
        return await self.brand_kits_repo.list_all()

    async def create_brand_kit(self, req: CreateBrandKitRequest) -> BrandKitItem:
        now = datetime.now(UTC)
        kit = BrandKitItem(
            id=f"kit_{uuid.uuid4().hex[:10]}",
            name=req.name.strip(),
            visual_style=req.visual_style.strip() or "影棚商业写实风格",
            color_palette=[c.strip() for c in req.color_palette if c.strip()][:5]
            or ["#1D1D1F", "#F97316", "#F6F5FC"],
            selling_points=[s.strip() for s in req.selling_points if s.strip()][:10],
            forbidden_words=[w.strip() for w in req.forbidden_words if w.strip()][:10],
            anchor_asset_ids=list(dict.fromkeys(req.anchor_asset_ids)),
            default_aspect_ratio=req.default_aspect_ratio,
            created_at=now,
            updated_at=now,
        )
        return await self.brand_kits_repo.save(kit)

    async def update_brand_kit(self, kit_id: str, req: UpdateBrandKitRequest) -> BrandKitItem:
        existing = await self.brand_kits_repo.get(kit_id)
        if existing is None:
            raise ValueError(f"定妆风格卡不存在: {kit_id}")
        patch = req.model_dump(exclude_none=True)
        updated = existing.model_copy(update=patch)
        return await self.brand_kits_repo.save(updated)

    async def delete_brand_kit(self, kit_id: str) -> bool:
        return await self.brand_kits_repo.delete(kit_id)

    async def recommend_engines(self, intent: str = "matrix_batch") -> EngineRecommendation:
        """基于任务意图与已就绪凭证的多维评分推荐器（借鉴 OpenMontage 路由矩阵）。"""

        img_providers = await self.list_image_providers(include_disabled=False)
        vid_providers = await self.list_providers(include_disabled=False)
        img_map = {p.id: p for p in img_providers}
        vid_map = {p.id: p for p in vid_providers}

        preference: dict[str, tuple[list[str], list[str], str]] = {
            "ecommerce_cutout": (
                ["seedream_55", "nano_banana_3", "openrouter_nano_banana_3", "local_image"],
                ["seedance_25", "omni_12_flash", "veo_31_fast", "local_studio"],
                "电商透明底与主体还原优先选择 Seedream 5.5 与多图锁定视频引擎",
            ),
            "long_cinematic": (
                ["nano_banana_3", "openrouter_nano_banana_3", "seedream_55", "local_image"],
                ["seedance_26", "omni_12_flash", "openrouter_happywan", "openrouter_omni_12", "local_studio"],
                "长镜头连贯叙事优先选择支持 15 至 30 秒原生长镜头的视频引擎",
            ),
            "matrix_batch": (
                ["seedream_45", "seedream_55", "nano_banana", "local_image"],
                ["veo_31_lite", "openrouter_veo_31_lite", "seedance_25", "local_studio"],
                "矩阵大批量铺量优先平衡单条成本与出片稳定性",
            ),
            "multi_angle_3d": (
                ["nano_banana_3", "openrouter_nano_banana_3", "seedream_55", "local_image"],
                ["omni_12_flash", "openrouter_omni_12", "seedance_25", "local_studio"],
                "工业件与多视角 360 度环绕优先选择支持 14 图参考与高物理一致性的组合",
            ),
            "english_infographic": (
                ["openrouter_gpt_image_2", "nano_banana_3", "seedream_55", "local_image"],
                ["veo_31_fast", "omni_12_flash", "local_studio"],
                "海外英文图文与信息图优先选择英文文字排版表现突出的图像引擎",
            ),
        }
        img_prefs, vid_prefs, reason = preference.get(intent, preference["matrix_batch"])

        def _pick_img() -> ImageProviderMeta:
            for pid in img_prefs:
                if pid in img_map and img_map[pid].configured:
                    return img_map[pid]
            for pid in img_prefs:
                if pid in img_map:
                    return img_map[pid]
            return img_providers[0]

        def _pick_vid() -> ProviderMeta:
            for pid in vid_prefs:
                if pid in vid_map and vid_map[pid].configured:
                    return vid_map[pid]
            for pid in vid_prefs:
                if pid in vid_map:
                    return vid_map[pid]
            return vid_providers[0]

        chosen_img = _pick_img()
        chosen_vid = _pick_vid()
        return EngineRecommendation(
            intent=intent,
            image_provider_id=chosen_img.id,
            image_provider_name=chosen_img.name,
            video_provider_id=chosen_vid.id,
            video_provider_name=chosen_vid.name,
            reason=reason,
        )

    # ------------------------------------------------------------------
    # 产品级扩展：持久化多画布、一键复制项目、镜头续写/超分放大、多平台文案与 ZIP 交付包
    # ------------------------------------------------------------------

    async def list_canvas_boards(self) -> list[CanvasBoardItem]:
        return await self.canvas_boards_repo.list_all()

    async def create_canvas_board(self, req: CreateCanvasBoardRequest) -> CanvasBoardItem:
        now = datetime.now(UTC)
        board = CanvasBoardItem(
            id=f"cvs_{uuid.uuid4().hex[:10]}",
            title=req.title.strip() or "新建灵感画布",
            nodes=list(req.nodes),
            viewport=dict(req.viewport),
            created_at=now,
            updated_at=now,
        )
        return await self.canvas_boards_repo.save(board)

    async def update_canvas_board(
        self, board_id: str, req: UpdateCanvasBoardRequest
    ) -> CanvasBoardItem:
        existing = await self.canvas_boards_repo.get(board_id)
        if existing is None:
            raise ValueError(f"画布不存在: {board_id}")
        updated = existing.model_copy(
            update={
                "title": req.title.strip() if req.title is not None and req.title.strip() else existing.title,
                "nodes": list(req.nodes) if req.nodes is not None else existing.nodes,
                "viewport": dict(req.viewport) if req.viewport is not None else existing.viewport,
            }
        )
        return await self.canvas_boards_repo.save(updated)

    async def delete_canvas_board(self, board_id: str) -> bool:
        return await self.canvas_boards_repo.delete(board_id)

    async def duplicate_project(self, project_id: str) -> VideoProject:
        """一键复用已有项目为新草稿，保留母版、剧本、分镜结构与绑定资产，清空旧渲染文件。"""

        source = await self.projects_repo.get(project_id)
        if source is None:
            raise ValueError(f"项目不存在: {project_id}")
        now = datetime.now(UTC)
        cloned_sb = source.storyboard.model_copy(deep=True) if source.storyboard else None
        if cloned_sb is not None:
            for s in cloned_sb.shots:
                s.id = f"sh_{uuid.uuid4().hex[:8]}"
                s.status = "planned"
                s.video_url = None
                s.video_path = None
                s.external_job_id = None
                s.is_draft = False
                s.version = 1
                s.cost_cny = 0.0
                s.elapsed_sec = 0.0
                s.error_message = None
        cloned = source.model_copy(
            update={
                "id": f"prj_{uuid.uuid4().hex[:10]}",
                "title": f"{source.title} 副本",
                "status": "planned",
                "storyboard": cloned_sb,
                "compose_result": None,
                "total_cost_cny": 0.0,
                "total_elapsed_sec": 0.0,
                "redraw_count": 0,
                "created_at": now,
                "updated_at": now,
            }
        )
        return await self.projects_repo.save(cloned)

    async def generate_social_copy(self, project_id: str) -> SocialCopyBundle:
        """为成片一键生成小红书、TikTok、Instagram、Facebook 四平台高转化发布文案与标签。"""

        project = await self.projects_repo.get(project_id)
        if project is None:
            raise ValueError(f"项目不存在: {project_id}")
        highlights = [
            (s.subtitle_text or s.title).strip()
            for s in (project.storyboard.shots if project.storyboard else [])
            if (s.subtitle_text or s.title).strip()
        ][:4]
        bullet_cn = "\n".join(f"• {h}" for h in highlights) if highlights else f"• {project.brief[:48]}"
        core = project.title.split("·")[-1].strip() or project.title
        items = [
            SocialCopyItem(
                platform="xiaohongshu",
                platform_label="小红书",
                headline=f"这波真香！{core} 细节实测完全超出预期",
                caption=(
                    f"最近被问爆的「{core}」直接上手实拍给你们看👇\n\n"
                    f"{bullet_cn}\n\n"
                    "全程无滤镜实测，细节和质感真能打。想看哪部分特写评论区告诉我！"
                ),
                hashtags=["好物分享", "细节控", "沉浸式体验", "真实测评", "必入清单"],
            ),
            SocialCopyItem(
                platform="tiktok",
                platform_label="TikTok",
                headline=f"Wait until you see the detail on {core}",
                caption=(
                    f"Most people miss this on the first look 👀\n"
                    f"{project.brief[:90]}\n"
                    "Drop a comment if you want the full breakdown!"
                ),
                hashtags=["fyp", "satisfying", "productreview", "unboxing", "musthave"],
            ),
            SocialCopyItem(
                platform="instagram",
                platform_label="Instagram",
                headline=f"Craftsmanship up close · {core}",
                caption=(
                    f"Designed for people who care about real texture and build quality.\n\n"
                    f"{project.brief[:110]}\n\n"
                    "Save this reel for inspiration & tap the link in bio for full specs."
                ),
                hashtags=["reels", "design", "industrialdesign", "studio", "creative"],
            ),
            SocialCopyItem(
                platform="facebook",
                platform_label="Facebook",
                headline=f"为什么越来越多团队都在选 {core}？30 秒实拍看懂核心差别",
                caption=(
                    f"不用听纸面参数，直接看实拍拆解：\n{bullet_cn}\n\n"
                    "需要完整规格资料或样品体验，欢迎直接私信获取详情。"
                ),
                hashtags=["品质优选", "产品实拍", "新品推荐", "海外精选"],
            ),
        ]
        return SocialCopyBundle(project_id=project.id, items=items)

    async def build_project_export_zip(self, project_id: str) -> tuple[bytes, str]:
        """打包导出完整商业发布包 ZIP（主片 + 全部矩阵变体 + ASS/SRT 字幕 + 多平台文案 + 协议清单）。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.compose_result is None:
            raise ValueError("该项目尚未合成主成片，请先完成合成再导出发布包")

        social = await self.generate_social_copy(project_id)
        shots = project.storyboard.shots if project.storyboard else []
        from vidforge.providers.local_studio import _dimensions

        w, h = _dimensions(project.aspect_ratio)
        ass_text = build_karaoke_ass_content(shots, w, h, style="karaoke_ass")
        srt_text = build_srt_content(shots)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            master_p = Path(project.compose_result.master_file_path)
            if master_p.exists():
                zf.write(master_p, arcname="master.mp4")
            for v in project.compose_result.variants:
                vp = Path(v.file_path)
                if vp.exists():
                    zf.write(vp, arcname=f"variants/variant_{v.variant_index}.mp4")
            zf.writestr("subtitles/subtitles.ass", ass_text.encode("utf-8"))
            zf.writestr("subtitles/subtitles.srt", srt_text.encode("utf-8"))
            zf.writestr(
                "social_copy.json",
                json.dumps(social.model_dump(mode="json"), ensure_ascii=False, indent=2).encode("utf-8"),
            )
            zf.writestr(
                "manifest.json",
                json.dumps(project.compose_result.export_manifest, ensure_ascii=False, indent=2).encode(
                    "utf-8"
                ),
            )

        safe_name = f"vidforge_{project.id}_delivery.zip"
        return buf.getvalue(), safe_name

    async def extend_shot(
        self,
        project_id: str,
        shot_id: str,
        req: ExtendShotRequest,
    ) -> VideoProject:
        """镜头无缝续写：抽取当前镜头尾帧生成后续延长片段，并无缝拼接为更长连贯单镜。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"项目不存在: {project_id}")
        target = next((s for s in project.storyboard.shots if s.id == shot_id), None)
        if target is None or not target.video_path or not Path(target.video_path).exists():
            raise ValueError("该镜头尚未生成基础视频，无法执行续写")

        tail_png = self.storage.allocate_path("frames", ".png", prefix=f"{target.id}_ext_tail")
        extracted = await extract_last_frame(Path(target.video_path), tail_png)

        creds = await self.config_repo.get_raw()
        provider_id = target.provider_id or project.provider_id
        raw_provider = ProviderRegistry.create(provider_id, storage=self.storage, credentials=creds)
        director = GeminiDirectorProvider(creds)
        provider = build_provider_chain(
            raw_provider,
            director=director,
            enable_vlm_qa=False,
            enable_ledger=True,
            enable_cache=False,
        )
        ext_prompt = (
            f"Seamless continuous extension of the previous shot. {req.prompt or target.prompt}"
        ).strip()
        ext_res = await provider.generate(
            VideoGenerationRequest(
                shot_id=f"{target.id}_ext",
                prompt=ext_prompt,
                duration_sec=float(req.extra_sec),
                aspect_ratio=project.aspect_ratio,
                language=project.language,
                first_frame_path=extracted,
                reference_image_paths=[extracted] if extracted else [],
                project_id=project.id,
                version=target.version + 1,
                title=f"{target.title} 续写",
            )
        )

        merged_path = self.storage.allocate_path("shots", ".mp4", prefix=f"{target.id}_merged")
        await concat_two_videos(
            Path(target.video_path),
            ext_res.video_path,
            merged_path,
            aspect_ratio=project.aspect_ratio,
        )
        target.version += 1
        target.video_path = str(merged_path)
        target.video_url = self.storage.to_public_url(merged_path)
        target.duration_sec = min(15.0, round(target.duration_sec + ext_res.duration_sec, 1))
        target.cost_cny = round(target.cost_cny + ext_res.cost_cny, 2)
        project.storyboard.total_duration_sec = round(
            sum(s.duration_sec for s in project.storyboard.shots), 1
        )
        project.total_cost_cny = round(sum(s.cost_cny for s in project.storyboard.shots), 2)
        return await self.projects_repo.save(project)

    async def upscale_shot(
        self,
        project_id: str,
        shot_id: str,
        req: UpscaleShotRequest,
    ) -> VideoProject:
        """镜头高清放大：将已生成的 720p 镜头超分锐化提升至 1080p 或 4K 成片。"""

        project = await self.projects_repo.get(project_id)
        if project is None or project.storyboard is None:
            raise ValueError(f"项目不存在: {project_id}")
        target = next((s for s in project.storyboard.shots if s.id == shot_id), None)
        if target is None or not target.video_path or not Path(target.video_path).exists():
            raise ValueError("该镜头尚未生成视频，无法高清放大")

        out_path = self.storage.allocate_path("shots", ".mp4", prefix=f"{target.id}_{req.resolution}")
        await upscale_video_ffmpeg(
            Path(target.video_path),
            out_path,
            resolution=req.resolution,
            aspect_ratio=project.aspect_ratio,
        )
        target.version += 1
        target.video_path = str(out_path)
        target.video_url = self.storage.to_public_url(out_path)
        target.is_draft = False
        return await self.projects_repo.save(project)
