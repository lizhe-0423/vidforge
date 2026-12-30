"""视频生产业务门面（Facade 模式）。

将模板工厂、创作策略、生图与视频模型路由、装饰器增强链、并发执行引擎与 FFmpeg 合成封装为
统一的领域用例入口，供前台路由、后台管理路由以及未来的开放集成接口共同调用。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

# 确保内置工厂注册表自动加载
import vidforge.providers  # noqa: F401
import vidforge.strategies  # noqa: F401
import vidforge.templates  # noqa: F401
from vidforge.composer.base import RenderContext
from vidforge.composer.ffmpeg_composer import BaseFFmpegComposer, extract_last_frame
from vidforge.core.events import event_bus
from vidforge.core.storage import MediaStorage
from vidforge.db.repository import (
    AssetRepository,
    ProjectRepository,
    RecipeRepository,
    RuntimeConfigRepository,
)
from vidforge.decorators.composer_decorators import build_composer_chain
from vidforge.decorators.provider_decorators import build_provider_chain
from vidforge.domain.schemas import (
    AddShotRequest,
    AssetItem,
    ComposeProjectRequest,
    ComposeResult,
    CreateProjectRequest,
    DictionaryConfig,
    EnhancePromptRequest,
    EnhancePromptResponse,
    GenerateTtsRequest,
    ImageProviderMeta,
    MetricsOverview,
    PolishScriptRequest,
    ProviderMeta,
    ProviderTestResult,
    RedrawKeyframeRequest,
    RedrawShotRequest,
    RuntimeModelConfig,
    RuntimeModelConfigUpdate,
    ShotSourceType,
    ShotSpec,
    StrategyMeta,
    TemplateConfigOverride,
    TemplateMeta,
    UpdateScriptRequest,
    UpdateShotRequest,
    VideoProject,
    ViralRecipe,
    VoiceMeta,
)
from vidforge.providers.base import ProviderRegistry
from vidforge.providers.gemini_director import (
    GeminiDirectorProvider,
    build_initial_script_from_storyboard,
    compile_director_prompt,
)
from vidforge.providers.image_base import ImageProviderRegistry, KeyframeRequest
from vidforge.providers.tts_base import TtsProviderRegistry, TtsRequest
from vidforge.strategies.base import ShotExecutionContext, StrategyRegistry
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
        self.config_repo = RuntimeConfigRepository(session)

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
                raw.get("enabled_image_provider_ids") or ["local_image", "nano_banana", "seedream_45"]
            ),
            gemini_api_key_set=bool(str(raw.get("gemini_api_key") or "").strip()),
            volc_api_key_set=bool(str(raw.get("volc_api_key") or "").strip()),
            volc_seedance_endpoint=str(raw.get("volc_seedance_endpoint") or ""),
            volc_seedream_endpoint=str(raw.get("volc_seedream_endpoint") or ""),
            kling_access_key_set=bool(str(raw.get("kling_access_key") or "").strip()),
            enable_vlm_qa=bool(raw.get("enable_vlm_qa", True)),
            max_qa_retries=int(raw.get("max_qa_retries", 1)),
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

    async def list_assets(self) -> list[AssetItem]:
        return await self.assets_repo.list_all()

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
    ) -> AssetItem:
        clean_handle = tag_handle if tag_handle.startswith("@") else f"@{tag_handle}"
        item = AssetItem(
            id=f"ast_{uuid.uuid4().hex[:10]}",
            group_name=group_name,
            tag_handle=clean_handle,
            title=title,
            kind=kind,  # type: ignore[arg-type]
            file_url=file_url,
            file_path=str(file_path),
            metadata={"category": category} if category else {},
            created_at=datetime.now(UTC),
        )
        return await self.assets_repo.create(item)

    async def delete_asset(self, asset_id: str) -> bool:
        return await self.assets_repo.delete(asset_id)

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
        assets = (
            await self.assets_repo.get_by_ids(req.asset_ids)
            if req.asset_ids
            else await self.assets_repo.list_all()
        )
        recipe = await self.recipes_repo.get(req.recipe_id) if req.recipe_id else None
        template = TemplateRegistry.create(req.template_id)

        overrides = await self.config_repo.get_template_overrides()
        tpl_override = overrides.get(req.template_id, {})
        system_prompt = str(tpl_override.get("system_prompt") or "").strip()
        effective_brief = f"{system_prompt}\n{req.brief}".strip() if system_prompt else req.brief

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
        )
        artifact = await composer.render(render_ctx)
        elapsed = round(time.perf_counter() - started, 2)

        export_manifest = {
            "protocol_version": "1.0",
            "project_id": project.id,
            "template_id": project.template_id,
            "aspect_ratio": project.aspect_ratio,
            "language": project.language,
            "master_video_url": artifact.master_url,
            "duration_sec": artifact.duration_sec,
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
