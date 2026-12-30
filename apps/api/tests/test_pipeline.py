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
        "veo_31_fast",
        "veo_31_lite",
        "seedance_25",
        "kling_40",
    }
    assert {ip.id for ip in image_providers} >= {
        "local_image",
        "nano_banana",
        "seedream_45",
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
