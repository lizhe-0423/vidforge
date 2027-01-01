from __future__ import annotations

from pathlib import Path

import pytest

import vidforge.providers  # noqa: F401
import vidforge.strategies  # noqa: F401
import vidforge.templates  # noqa: F401
from vidforge.composer.base import RenderContext
from vidforge.composer.ffmpeg_composer import BaseFFmpegComposer
from vidforge.core.storage import MediaStorage
from vidforge.decorators.composer_decorators import build_composer_chain
from vidforge.decorators.provider_decorators import build_provider_chain
from vidforge.providers.base import ProviderRegistry
from vidforge.providers.gemini_director import GeminiDirectorProvider
from vidforge.strategies.base import ShotExecutionContext, StrategyRegistry
from vidforge.templates.base import TemplateRegistry


def test_registries_expose_extensible_modules() -> None:
    from vidforge.providers.image_base import ImageProviderRegistry

    templates = TemplateRegistry.list_metadata()
    strategies = StrategyRegistry.list_metadata()
    providers = ProviderRegistry.list_metadata(storage=MediaStorage(), credentials={})
    image_providers = ImageProviderRegistry.list_metadata(storage=MediaStorage(), credentials={})

    assert {t.id for t in templates} >= {
        "hook_mix",
        "interactive_shell",
        "viral_remake",
        "part_explainer",
    }
    assert {s.id for s in strategies} >= {
        "reference_i2v",
        "first_last_frame",
        "real_clip",
        "interactive_shell",
        "code_cta",
    }
    assert {p.id for p in providers} >= {
        "local_studio",
        "omni_12_flash",
        "veo_31_fast",
        "veo_31_lite",
        "seedance_25",
        "seedance_26",
        "kling_40",
        "openrouter_omni_12",
        "openrouter_veo_31_lite",
        "openrouter_seedance_20",
        "openrouter_hailuo_3_max",
        "openrouter_happywan",
    }
    assert {ip.id for ip in image_providers} >= {
        "local_image",
        "nano_banana_3",
        "nano_banana",
        "seedream_45",
        "seedream_55",
        "openrouter_nano_banana_3",
        "openrouter_gpt_image_2",
    }


@pytest.mark.asyncio
async def test_end_to_end_template_strategy_decorator_and_ffmpeg_compose(tmp_path: Path) -> None:
    storage = MediaStorage(base_dir=tmp_path)
    director = GeminiDirectorProvider({})
    raw_provider = ProviderRegistry.create("local_studio", storage=storage, credentials={})
    provider = build_provider_chain(raw_provider, director=director, enable_vlm_qa=True)

    template = TemplateRegistry.create("hook_mix")
    storyboard = template.build_storyboard(
        brief="磁吸发光积木海外宣传",
        aspect_ratio="9:16",
        language="中文",
        assets=[],
    )
    # Keep clip durations short for fast automated test execution
    for shot in storyboard.shots:
        shot.duration_sec = 2.0

    for shot in storyboard.shots:
        strategy = StrategyRegistry.create(shot.strategy_id)
        result = await strategy.execute(
            ShotExecutionContext(
                shot=shot,
                aspect_ratio="9:16",
                language="中文",
                storage=storage,
                provider=provider,
                assets_by_id={},
            )
        )
        assert result.video_path.exists()
        assert result.video_path.stat().st_size > 1000
        shot.video_path = str(result.video_path)
        shot.video_url = result.video_url
        shot.status = "ready"

    composer = build_composer_chain(BaseFFmpegComposer())
    artifact = await composer.render(
        RenderContext(
            project_id="test_prj",
            title="端到端验证",
            aspect_ratio="9:16",
            shots=storyboard.shots,
            storage=storage,
            variant_count=2,
            burn_subtitles=True,
            enable_hud_shell=False,
        )
    )

    assert artifact.master_path.exists()
    assert artifact.master_path.stat().st_size > 2000
    assert len(artifact.variants) == 2
    for variant in artifact.variants:
        assert Path(variant.file_path).exists()
        assert Path(variant.file_path).stat().st_size > 2000


@pytest.mark.asyncio
async def test_langgraph_workflow_and_interactive_shell_hud(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from vidforge.domain.schemas import VideoProject
    from vidforge.workflows.production_graph import build_production_graph

    storage = MediaStorage(base_dir=tmp_path)
    now = datetime.now(UTC)
    project = VideoProject(
        id="prj_hud_test",
        title="交互画中画验证",
        brief="汽车核心组件拆解演示",
        template_id="interactive_shell",
        provider_id="local_studio",
        aspect_ratio="9:16",
        language="中文",
        variant_count=2,
        created_at=now,
        updated_at=now,
    )

    graph = build_production_graph(storage)
    state = await graph.ainvoke(
        {
            "project": project,
            "assets": [],
            "recipe": None,
            "credentials": {"enable_vlm_qa": True, "max_qa_retries": 0},
            "target_shot_id": None,
        }
    )
    storyboard = state["storyboard"]
    assert len(storyboard.shots) >= 4
    assert all(s.status == "ready" and s.video_path for s in storyboard.shots)

    for shot in storyboard.shots:
        shot.duration_sec = 1.5

    composer = build_composer_chain(BaseFFmpegComposer())
    artifact = await composer.render(
        RenderContext(
            project_id=project.id,
            title=project.title,
            aspect_ratio="9:16",
            shots=storyboard.shots,
            storage=storage,
            variant_count=1,
            burn_subtitles=True,
            enable_hud_shell=True,
        )
    )
    assert artifact.master_path.exists()
    assert artifact.master_path.stat().st_size > 2000
    assert len(artifact.variants) == 1


@pytest.mark.asyncio
async def test_long_form_dynamic_duration_keyframe_and_tail_chain(tmp_path: Path) -> None:
    from vidforge.composer.ffmpeg_composer import extract_last_frame
    from vidforge.providers.image_base import ImageProviderRegistry, KeyframeRequest

    storage = MediaStorage(base_dir=tmp_path)
    template = TemplateRegistry.create("part_explainer")
    storyboard = template.build_storyboard(
        brief="三分钟多幕叙事长片测试",
        aspect_ratio="16:9",
        language="中文",
        assets=[],
        target_duration_sec=120,
    )
    assert storyboard.total_duration_sec >= 115.0
    assert len(storyboard.shots) >= 18

    img_provider = ImageProviderRegistry.create("local_image", storage=storage, credentials={})
    first_shot = storyboard.shots[0]
    kf = await img_provider.generate_keyframe(
        KeyframeRequest(
            shot_id=first_shot.id,
            prompt=first_shot.prompt,
            aspect_ratio="16:9",
            title=first_shot.title,
            act=first_shot.act,
        )
    )
    assert kf.image_path.exists()
    first_shot.keyframe_path = str(kf.image_path)
    first_shot.duration_sec = 2.0

    vid_provider = ProviderRegistry.create("local_studio", storage=storage, credentials={})
    strategy = StrategyRegistry.create(first_shot.strategy_id)
    res = await strategy.execute(
        ShotExecutionContext(
            shot=first_shot,
            aspect_ratio="16:9",
            language="中文",
            storage=storage,
            provider=vid_provider,
            assets_by_id={},
        )
    )
    assert res.video_path.exists()
    tail_png = await extract_last_frame(res.video_path, tmp_path / "tail.png")
    assert tail_png is not None and tail_png.exists() and tail_png.stat().st_size > 1000


@pytest.mark.asyncio
async def test_integrated_script_polish_director_compile_and_tts(tmp_path: Path) -> None:
    from vidforge.providers.gemini_director import (
        build_initial_script_from_storyboard,
        compile_director_prompt,
    )
    from vidforge.providers.tts_base import TtsProviderRegistry, TtsRequest

    storage = MediaStorage(base_dir=tmp_path)
    director = GeminiDirectorProvider({})
    template = TemplateRegistry.create("hook_mix")
    sb = template.build_storyboard(
        brief="展示精工机械结构与多角度细节",
        aspect_ratio="9:16",
        language="中文",
        assets=[],
        target_duration_sec=30,
    )
    draft = build_initial_script_from_storyboard(title="剧本测试", brief="精工细节", storyboard=sb)
    assert draft.version == 1
    assert len(draft.scenes) >= 4

    polished = await director.polish_script(
        script=draft,
        instruction="",
        quick_action="add_act",
        language="中文",
    )
    assert polished.version == 2
    assert len(polished.scenes) == len(draft.scenes) + 1

    compiled = compile_director_prompt(
        visual_summary="产品光影旋转特写",
        camera_shot="特写",
        camera_motion="环绕展示",
        lighting_mood="电影逆光",
        aspect_ratio="9:16",
    )
    assert "extreme close-up" in compiled and "orbital" in compiled

    voices = TtsProviderRegistry.list_all_voices(storage=storage, credentials={})
    assert any(v.id == "zh-CN-YunxiNeural" for v in voices)
    tts = TtsProviderRegistry.create("edge_tts", storage=storage, credentials={})
    audio_res = await tts.synthesize(
        TtsRequest(shot_id="shot_tts_1", text="三秒看懂核心工艺亮点", voice_id="zh-CN-YunxiNeural")
    )
    assert audio_res.audio_path.exists() and audio_res.audio_path.stat().st_size > 200


@pytest.mark.asyncio
async def test_flow_agent_auto_writeback_and_dual_track_amix(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from PIL import Image

    from vidforge.agent.flow_agent import FlowDirectorAgent
    from vidforge.domain.schemas import (
        AssetItem,
        FlowDefaultSettings,
        FlowProjectMemory,
        FlowSession,
    )

    storage = MediaStorage(base_dir=tmp_path)
    # 准备 2 张原始产品参考图模拟用户拖入图纸
    ref1 = tmp_path / "manual_front.png"
    ref2 = tmp_path / "manual_rear.png"
    Image.new("RGB", (640, 360), color=(42, 48, 66)).save(ref1)
    Image.new("RGB", (640, 360), color=(64, 52, 44)).save(ref2)

    vault: list[AssetItem] = [
        AssetItem(
            id="ast_manual_1",
            group_name="测试项目",
            tag_handle="@图纸正面",
            title="控制器正面结构图",
            kind="product_image",
            file_url="/storage/manual_front.png",
            file_path=str(ref1),
            metadata={"session_id": "flw_test_1"},
            created_at=datetime.now(UTC),
        ),
        AssetItem(
            id="ast_manual_2",
            group_name="测试项目",
            tag_handle="@图纸背面",
            title="控制器背面接口图",
            kind="product_image",
            file_url="/storage/manual_rear.png",
            file_path=str(ref2),
            metadata={"session_id": "flw_test_1"},
            created_at=datetime.now(UTC),
        ),
    ]

    async def _register_asset(**kwargs) -> AssetItem:
        item = AssetItem(
            id=f"ast_gen_{len(vault) + 1}",
            group_name=kwargs["group_name"],
            tag_handle=kwargs["tag_handle"],
            title=kwargs["title"],
            kind=kwargs["kind"],
            file_url=kwargs["file_url"],
            file_path=str(kwargs["file_path"]),
            duration_sec=float(kwargs.get("duration_sec", 0.0)),
            metadata=dict(kwargs.get("metadata") or {}),
            created_at=datetime.now(UTC),
        )
        vault.append(item)
        return item

    now = datetime.now(UTC)
    session = FlowSession(
        id="flw_test_1",
        title="多合一控制器建模",
        settings=FlowDefaultSettings(
            image_provider_id="local_image",
            image_aspect_ratio="16:9",
            image_count=2,
            video_provider_id="local_studio",
            video_aspect_ratio="16:9",
            video_duration_sec=4,
            video_count=1,
            deep_thinking=True,
        ),
        memory=FlowProjectMemory(),
        created_at=now,
        updated_at=now,
    )

    events: list[str] = []

    async def _collect_event(evt: dict[str, object]) -> None:
        events.append(str(evt.get("type")))

    agent = FlowDirectorAgent(
        storage=storage,
        credentials={},
        register_asset=_register_asset,
    )
    user_msg, assistant_msg = await agent.run_turn(
        session=session,
        user_text="提取图片中信息，帮我生成不同角度 3D 建模图片以及 360° 全景旋转视频，并配一段中文讲解",
        attached_assets=vault[:2],
        session_assets=vault[:2],
        on_event=_collect_event,
    )

    assert user_msg.role == "user"
    assert assistant_msg.generated_image_count == 2
    assert assistant_msg.generated_video_count == 1
    assert assistant_msg.generated_audio_count == 1
    assert "asset_created" in events
    # 验证中间产物已自动回写至资产池
    gen_images = [a for a in vault if a.kind == "generated_image"]
    gen_videos = [a for a in vault if a.kind == "generated_video"]
    gen_audios = [a for a in vault if a.kind == "generated_audio"]
    assert len(gen_images) == 2
    assert len(gen_videos) == 1
    assert len(gen_audios) == 1
    assert Path(gen_videos[0].file_path).exists()
    assert Path(gen_audios[0].file_path).exists()

    # 验证 FFmpeg 双轨混音（原生音轨 + 配音人声 amix）
    from vidforge.domain.schemas import ShotSpec

    shot = ShotSpec(
        id="shot_mix_1",
        index=1,
        title="双轨混音测试",
        role="展示",
        source_type="ai_i2v",
        strategy_id="reference_i2v",
        duration_sec=3.0,
        prompt="test",
        narration="测试双轨混音",
        subtitle_text="双轨混音验证",
        video_path=gen_videos[0].file_path,
        video_url=gen_videos[0].file_url,
        audio_path=gen_audios[0].file_path,
        audio_url=gen_audios[0].file_url,
        status="ready",
    )
    artifact = await BaseFFmpegComposer().render(
        RenderContext(
            project_id="prj_mix_test",
            title="混音验证",
            aspect_ratio="16:9",
            shots=[shot],
            storage=storage,
            variant_count=1,
            burn_subtitles=False,
            use_tts_audio=True,
            audio_mix_mode="mix",
        )
    )
    assert artifact.master_path.exists() and artifact.master_path.stat().st_size > 2000


@pytest.mark.asyncio
async def test_studio_image_presets_and_carousel_card_render(tmp_path: Path) -> None:
    from PIL import Image

    from vidforge.composer.graphics import render_carousel_slide_card
    from vidforge.studio.creative_tools import compile_studio_image_prompt, plan_carousel_slides

    compiled = compile_studio_image_prompt("展示精工结构", "exploded_view", 1)
    assert "exploded view" in compiled.lower()

    deck = await plan_carousel_slides(
        topic="模块化智能设备亮点拆解",
        template_id="pain_solution",
        page_count=5,
        language="中文",
        credentials={},
    )
    assert len(deck.slides) == 5
    assert deck.caption and deck.hashtags

    base_png = tmp_path / "base.png"
    out_png = tmp_path / "slide1.png"
    Image.new("RGB", (720, 720), color=(36, 40, 56)).save(base_png)
    render_carousel_slide_card(
        base_png,
        out_png,
        page_index=1,
        total_pages=5,
        role=deck.slides[0].role,
        headline=deck.slides[0].headline,
        body=deck.slides[0].body,
    )
    assert out_png.exists() and out_png.stat().st_size > 5000


@pytest.mark.asyncio
async def test_p0_omni_seedance_openrouter_contracts_and_orientation_guard(tmp_path: Path) -> None:
    import base64

    from PIL import Image

    from vidforge.decorators.provider_decorators import (
        RetryDecorator,
        compute_video_input_hash,
    )
    from vidforge.providers.base import (
        BillableSubmitAmbiguousError,
        VideoGenerationRequest,
        VideoGenerationResult,
        VideoProvider,
    )
    from vidforge.providers.image_base import OrientationMismatchError, ensure_image_orientation
    from vidforge.providers.openrouter import OpenRouterHappyWanProvider, OpenRouterOmni12Provider
    from vidforge.providers.seedance import (
        Seedance26Provider,
        SeedanceProvider,
        compute_seedance_target_dims,
        prepare_seedance_frame,
    )
    from vidforge.providers.veo31 import (
        build_omni_interaction_payload,
        extract_omni_video_payload,
    )

    # 1. Omni 1.2 Flash 严格契约：双帧上限 10s、字符串时长、3+ 图自动切 reference_to_video、1080p 启用 URI 交付
    imgs: list[Path] = []
    for i in range(3):
        p = tmp_path / f"ref_{i}.png"
        Image.new("RGB", (640, 360), color=(30 + i * 20, 40, 50)).save(p)
        imgs.append(p)

    req_two = VideoGenerationRequest(
        shot_id="s1",
        prompt="360 orbit",
        duration_sec=14,
        aspect_ratio="16:9",
        first_frame_path=imgs[0],
        last_frame_path=imgs[1],
        resolution="1080p",
    )
    payload_two, dur_two = build_omni_interaction_payload(model_name="gemini-omni-1.2-flash", request=req_two)
    assert dur_two == 10
    assert payload_two["response_format"]["duration"] == "10s"
    assert payload_two["response_format"]["delivery"] == "uri"
    assert payload_two["generation_config"]["video_config"]["task"] == "image_to_video"

    req_three = VideoGenerationRequest(
        shot_id="s2",
        prompt="multi ref showcase",
        duration_sec=12,
        aspect_ratio="9:16",
        reference_image_paths=imgs,
    )
    payload_three, dur_three = build_omni_interaction_payload(
        model_name="gemini-omni-1.2-flash", request=req_three
    )
    assert dur_three == 12
    assert payload_three["generation_config"]["video_config"]["task"] == "reference_to_video"

    raw_mp4 = b"\x00\x00\x00\x18ftypmp42"
    extracted_bytes, extracted_uri = extract_omni_video_payload(
        {
            "status": "completed",
            "steps": [
                {
                    "type": "model_output",
                    "content": [{"type": "video", "data": base64.b64encode(raw_mp4).decode("ascii")}],
                }
            ],
        }
    )
    assert extracted_bytes == raw_mp4 and extracted_uri is None

    # 2. Seedance 精确偶数像素预处理 + Draft-to-Final + 2.6 长镜头
    assert compute_seedance_target_dims("1080p", "16:9") == (1920, 1080)
    assert compute_seedance_target_dims("1080p", "9:16") == (1080, 1920)
    cropped_bytes = prepare_seedance_frame(imgs[0], "720p", "9:16")
    assert len(cropped_bytes) > 500

    storage = MediaStorage(base_dir=tmp_path)
    seedance25 = SeedanceProvider(
        storage=storage,
        credentials={"volc_api_key": "k", "volc_seedance_endpoint": "ep-25"},
    )
    draft_payload, _ = seedance25.build_payload(
        VideoGenerationRequest(shot_id="sd1", prompt="p", duration_sec=6, draft_mode=True)
    )
    assert draft_payload["draft"] is True and draft_payload["resolution"] == "480p"
    promote_payload, _ = seedance25.build_payload(
        VideoGenerationRequest(
            shot_id="sd1", prompt="p", duration_sec=6, draft_task_id="cgt-draft-123", resolution="1080p"
        )
    )
    assert promote_payload["content"] == [{"type": "draft_task", "draft_task": {"id": "cgt-draft-123"}}]

    seedance26 = Seedance26Provider(
        storage=storage,
        credentials={"volc_api_key": "k", "volc_seedance26_endpoint": "ep-26"},
    )
    _, dur26 = seedance26.build_payload(VideoGenerationRequest(shot_id="sd26", prompt="p", duration_sec=28))
    assert dur26 == 28

    # 3. OpenRouter 统一网关模型参数与计费安全（禁止对 BillableSubmitAmbiguousError 盲重提）
    or_happy = OpenRouterHappyWanProvider(storage=storage, credentials={"openrouter_api_key": "sk-or"})
    or_payload, or_dur = or_happy.build_payload(
        VideoGenerationRequest(shot_id="hw1", prompt="multi-shot", duration_sec=24, aspect_ratio="16:9")
    )
    assert or_payload["model"] == "alibaba/happywan" and or_dur == 24
    assert OpenRouterOmni12Provider(storage=storage, credentials={"openrouter_api_key": "sk-or"}).is_configured()

    call_count = 0

    class _BillableTimeoutProvider(VideoProvider):
        provider_id = "mock_billable"
        display_name = "Mock"
        vendor = "Mock"
        tagline = "Mock"
        price_per_sec_cny = 0.5

        async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
            nonlocal call_count
            call_count += 1
            raise BillableSubmitAmbiguousError("network timeout after POST")

    retry_wrapped = RetryDecorator(_BillableTimeoutProvider(storage, {}), max_attempts=3)
    with pytest.raises(BillableSubmitAmbiguousError):
        await retry_wrapped.generate(req_two)
    assert call_count == 1

    # 4. 内容指纹缓存哈希稳定性 + 画幅方向守卫
    h1 = compute_video_input_hash("seedance_25", req_two)
    h2 = compute_video_input_hash("seedance_25", req_two)
    assert h1 == h2 and len(h1) == 64

    portrait_img = tmp_path / "wrong_portrait.png"
    Image.new("RGB", (360, 640), color=(40, 80, 120)).save(portrait_img)
    with pytest.raises(OrientationMismatchError):
        ensure_image_orientation(portrait_img, "16:9", strict=True)
    was_clean = ensure_image_orientation(portrait_img, "16:9", strict=False)
    assert was_clean is False
    with Image.open(portrait_img) as fixed:
        assert fixed.size[0] > fixed.size[1]


@pytest.mark.asyncio
async def test_p1_consistency_engine_and_open_api_webhook_hmac(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from PIL import Image

    from vidforge.agent.consistency import (
        BestImageSelector,
        CameraTreePlanner,
        ReferenceImageSelector,
    )
    from vidforge.api.open_routes import sign_webhook_payload
    from vidforge.domain.schemas import AssetItem, ShotSpec
    from vidforge.providers.image_base import ImageProviderRegistry, KeyframeRequest

    storage = MediaStorage(base_dir=tmp_path)
    # 1. CameraTreePlanner 确保宽景/中景锚点先于特写渲染
    shots = [
        ShotSpec(
            id="sh_wide",
            index=1,
            title="全景建立",
            role="开场",
            source_type="ai_i2v",
            strategy_id="reference_i2v",
            duration_sec=5.0,
            prompt="wide establishing studio shot",
            narration="",
            subtitle_text="全景",
            camera_shot="全景",
        ),
        ShotSpec(
            id="sh_close",
            index=2,
            title="接口特写",
            role="细节",
            source_type="ai_i2v",
            strategy_id="reference_i2v",
            duration_sec=4.0,
            prompt="macro close-up connector detail",
            narration="",
            subtitle_text="特写",
            camera_shot="特写",
        ),
    ]
    waves, parent_map = CameraTreePlanner().execution_waves(shots)
    assert len(waves) == 2
    assert waves[0][0].id == "sh_wide"
    assert parent_map["sh_close"] == "sh_wide"

    # 2. 两段式参考图去重精选 + Best-of-2 选优
    assets: list[AssetItem] = []
    now = datetime.now(UTC)
    for idx, label in enumerate(["正面图", "正面重复", "背面视角", "顶视俯拍", "侧面轮廓"]):
        p = tmp_path / f"asset_{idx}.png"
        color = (40, 50, 60) if idx in (0, 1) else (40 + idx * 30, 70, 90)
        Image.new("RGB", (512, 512), color=color).save(p)
        assets.append(
            AssetItem(
                id=f"ast_{idx}",
                group_name="测试",
                tag_handle=f"@{label}",
                title=label,
                kind="product_image",
                file_url=f"/storage/{p.name}",
                file_path=str(p),
                created_at=now,
            )
        )
    sel = await ReferenceImageSelector().select(assets=assets, prompt="多角度展示", max_refs=3)
    assert len(sel.selected_assets) == 3
    assert "@Image1:" in sel.compiled_prompt

    img_provider = ImageProviderRegistry.create("local_image", storage=storage, credentials={})
    best = await BestImageSelector().generate_best(
        provider=img_provider,
        request=KeyframeRequest(
            shot_id="best_1",
            prompt="studio lighting shot",
            aspect_ratio="16:9",
            reference_image_paths=sel.selected_paths,
        ),
        num_candidates=2,
    )
    assert best.image_path.exists() and len(best.candidate_scores) == 2

    # 3. Webhook HMAC-SHA256 签名确定性校验
    sig1 = sign_webhook_payload("secret_key_123", b'{"job_id":"opn_1","status":"completed"}')
    sig2 = sign_webhook_payload("secret_key_123", b'{"job_id":"opn_1","status":"completed"}')
    assert sig1 == sig2 and sig1.startswith("sha256=") and len(sig1) == 71


@pytest.mark.asyncio
async def test_p2_karaoke_ass_hud_themes_and_comfyui_isolated_worker(tmp_path: Path) -> None:
    from PIL import Image

    from vidforge.composer.graphics import render_hud_shell_overlay
    from vidforge.composer.subtitle_engine import build_karaoke_ass_content, tokenize_caption_words
    from vidforge.domain.schemas import ShotSpec
    from vidforge.providers.comfyui_worker import ComfyUIWorkerClient, build_comfyui_workflow_graph

    storage = MediaStorage(base_dir=tmp_path)

    # 1. 中英文词块切分 + ASS 卡拉 OK 字级高亮脚本
    words = tokenize_caption_words("三秒看懂核心工艺 AI 极速出片")
    assert len(words) >= 4
    local_vid = ProviderRegistry.create("local_studio", storage=storage, credentials={})
    from vidforge.providers.base import VideoGenerationRequest

    vid_res = await local_vid.generate(
        VideoGenerationRequest(shot_id="p2_s1", prompt="test", duration_sec=2.0, aspect_ratio="9:16")
    )
    shot = ShotSpec(
        id="p2_s1",
        index=1,
        title="字级字幕",
        role="开场",
        source_type="ai_i2v",
        strategy_id="reference_i2v",
        duration_sec=2.0,
        prompt="test",
        narration="三秒看懂核心亮点",
        subtitle_text="三秒看懂核心亮点",
        video_path=str(vid_res.video_path),
        video_url=vid_res.video_url,
        status="ready",
    )
    ass_text = build_karaoke_ass_content([shot], 720, 1280, style="karaoke_ass")
    assert "[Events]" in ass_text and "\\kf" in ass_text

    # 2. 三套阿维塔/游戏/工业 HUD 主题叠加与字级高亮字幕端到端合成
    for theme in ("parts_shop", "gta_radar", "tech_spec"):
        hud_png = tmp_path / f"hud_{theme}.png"
        render_hud_shell_overlay(hud_png, 720, 1280, header="REC LIVE", title="核心组件拆解", theme=theme)
        assert hud_png.exists() and hud_png.stat().st_size > 2000

    composer = build_composer_chain(BaseFFmpegComposer())
    artifact = await composer.render(
        RenderContext(
            project_id="prj_p2_test",
            title="工业交互壳验证",
            aspect_ratio="9:16",
            shots=[shot],
            storage=storage,
            variant_count=1,
            burn_subtitles=True,
            enable_hud_shell=True,
            subtitle_style="karaoke_ass",
            hud_theme="gta_radar",
        )
    )
    assert artifact.master_path.exists() and artifact.master_path.stat().st_size > 2000

    # 3. ComfyUI HTTP 隔离客户端（无 GPU 节点时自动走确定性本地降级，零 GPL 导入）
    graph = build_comfyui_workflow_graph(workflow_type="remove_background", uploaded_filename="sku.png")
    assert "2" in graph and graph["2"]["class_type"] == "BRIA_RMBG_Zho"

    src_img = tmp_path / "sku.png"
    img = Image.new("RGB", (256, 256), color=(245, 245, 245))
    for y in range(80, 180):
        for x in range(80, 180):
            img.putpixel((x, y), (220, 80, 30))
    img.save(src_img)

    worker = ComfyUIWorkerClient("", storage)
    status = await worker.check_health()
    assert status.configured is False and status.reachable is False

    for wf in ("remove_background", "depth_control_render", "image_to_3d_turntable"):
        out_p, _pid, mode, _note = await worker.run_workflow(
            workflow_type=wf,  # type: ignore[arg-type]
            source_path=src_img,
        )
        assert mode == "local_fallback" and out_p.exists() and out_p.stat().st_size > 500


@pytest.mark.asyncio
async def test_absorbed_sidechain_ducking_ffprobe_qa_and_brand_kit_schema(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from vidforge.composer.ffmpeg_composer import probe_video_qa
    from vidforge.domain.schemas import BrandKitItem, ShotSpec
    from vidforge.providers.base import VideoGenerationRequest

    storage = MediaStorage(base_dir=tmp_path)
    local_vid = ProviderRegistry.create("local_studio", storage=storage, credentials={})
    vid_res = await local_vid.generate(
        VideoGenerationRequest(shot_id="duck_s1", prompt="test", duration_sec=2.5, aspect_ratio="9:16")
    )
    shot = ShotSpec(
        id="duck_s1",
        index=1,
        title="侧链避让验证",
        role="开场",
        source_type="ai_i2v",
        strategy_id="reference_i2v",
        duration_sec=2.5,
        prompt="test",
        narration="人声配音自动压低背景音乐",
        subtitle_text="人声自动避让配乐",
        video_path=str(vid_res.video_path),
        video_url=vid_res.video_url,
        status="ready",
    )

    composer = build_composer_chain(BaseFFmpegComposer())
    artifact = await composer.render(
        RenderContext(
            project_id="prj_duck_test",
            title="侧链避让测试",
            aspect_ratio="9:16",
            shots=[shot],
            storage=storage,
            variant_count=1,
            burn_subtitles=False,
            enable_hud_shell=False,
            bgm_mood="upbeat",
        )
    )
    assert artifact.master_path.exists()

    qa = await probe_video_qa(artifact.master_path)
    assert qa["passed"] is True
    assert qa["has_audio"] is True
    assert qa["resolution"] == "720x1280"

    now = datetime.now(UTC)
    kit = BrandKitItem(
        id="kit_test_1",
        name="STEAM 电子科教积木",
        visual_style="影棚商业写实风格",
        color_palette=["#1D1D1F", "#F97316", "#F6F5FC"],
        selling_points=["磁吸快拼", "声光电路"],
        forbidden_words=["全网最低"],
        anchor_asset_ids=["ast_1", "ast_2"],
        default_aspect_ratio="9:16",
        created_at=now,
        updated_at=now,
    )
    assert kit.name == "STEAM 电子科教积木" and len(kit.color_palette) == 3


@pytest.mark.asyncio
async def test_product_grade_srt_upscale_concat_and_canvas_schemas(tmp_path: Path) -> None:
    from datetime import UTC, datetime

    from vidforge.composer.ffmpeg_composer import (
        build_srt_content,
        concat_two_videos,
        probe_video_qa,
        upscale_video_ffmpeg,
    )
    from vidforge.domain.schemas import (
        CanvasBoardItem,
        CanvasNodeItem,
        ShotSpec,
        SocialCopyBundle,
        SocialCopyItem,
    )
    from vidforge.providers.base import VideoGenerationRequest

    storage = MediaStorage(base_dir=tmp_path)
    local_vid = ProviderRegistry.create("local_studio", storage=storage, credentials={})
    clip_a = await local_vid.generate(
        VideoGenerationRequest(shot_id="ext_a", prompt="part a", duration_sec=2.0, aspect_ratio="16:9")
    )
    clip_b = await local_vid.generate(
        VideoGenerationRequest(shot_id="ext_b", prompt="part b", duration_sec=2.0, aspect_ratio="16:9")
    )

    # 1. SRT 字幕导出格式校验
    shots = [
        ShotSpec(
            id="s_srt_1",
            index=1,
            title="镜头一",
            role="开场",
            source_type="ai_i2v",
            strategy_id="reference_i2v",
            duration_sec=2.0,
            prompt="a",
            narration="第一句旁白",
            subtitle_text="第一句字幕",
            status="ready",
        ),
        ShotSpec(
            id="s_srt_2",
            index=2,
            title="镜头二",
            role="展开",
            source_type="ai_i2v",
            strategy_id="reference_i2v",
            duration_sec=3.0,
            prompt="b",
            narration="第二句旁白",
            subtitle_text="第二句字幕",
            status="ready",
        ),
    ]
    srt = build_srt_content(shots)
    assert "00:00:00,000 --> 00:00:02,000" in srt
    assert "00:00:02,000 --> 00:00:05,000" in srt
    assert "第一句字幕" in srt and "第二句字幕" in srt

    # 2. 视频无缝续写拼接
    extended_path = tmp_path / "extended.mp4"
    await concat_two_videos(clip_a.video_path, clip_b.video_path, extended_path, aspect_ratio="16:9")
    assert extended_path.exists() and extended_path.stat().st_size > 2000
    ext_qa = await probe_video_qa(extended_path)
    assert ext_qa["passed"] is True and float(ext_qa["duration_sec"]) >= 3.5

    # 3. FFmpeg 1080p 高清超分
    upscaled_path = tmp_path / "upscaled_1080p.mp4"
    await upscale_video_ffmpeg(clip_a.video_path, upscaled_path, aspect_ratio="16:9", resolution="1080p")
    assert upscaled_path.exists() and upscaled_path.stat().st_size > 2000
    up_qa = await probe_video_qa(upscaled_path)
    assert up_qa["passed"] is True and up_qa["resolution"] == "1920x1080"

    # 4. 画布与四平台发布文案 Schema 校验
    now = datetime.now(UTC)
    board = CanvasBoardItem(
        id="brd_test",
        title="产品主图探索板",
        nodes=[CanvasNodeItem(id="n1", assetId="ast_1", x=40, y=40, badge="参考图")],
        created_at=now,
        updated_at=now,
    )
    assert board.nodes[0].assetId == "ast_1"

    bundle = SocialCopyBundle(
        project_id="prj_1",
        items=[
            SocialCopyItem(
                platform="xiaohongshu",
                platform_label="小红书",
                headline="爆款种草标题",
                caption="种草正文",
                hashtags=["#好物推荐"],
            )
        ],
    )
    assert bundle.items[0].platform == "xiaohongshu"
