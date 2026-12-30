"""内置通用视频母版实现，全部支持 15 秒短片至 5 分钟长片的动态分幕扩镜。"""

from __future__ import annotations

import uuid

from vidforge.domain.schemas import (
    AspectRatio,
    AssetItem,
    ShotSourceType,
    ShotSpec,
    Storyboard,
    ViralRecipe,
)
from vidforge.templates.base import TemplateRegistry, VideoTemplate


def _pick_assets(assets: list[AssetItem]) -> tuple[list[str], list[str]]:
    image_ids = [a.id for a in assets if a.kind == "product_image"][:3]
    clip_ids = [a.id for a in assets if a.kind == "real_clip"]
    return image_ids, clip_ids


def _shot_id(index: int) -> str:
    return f"shot_{index}_{uuid.uuid4().hex[:6]}"


def _expand_long_form_shots(
    *,
    base_shots: list[ShotSpec],
    target_duration_sec: int,
    brief: str,
    language: str,
    image_ids: list[str],
    clip_ids: list[str],
    middle_source: ShotSourceType,
    middle_strategy: str,
) -> list[ShotSpec]:
    """当目标时长超过基础骨架时，自动在中段按多幕节奏扩展连贯分镜，撑起 1 至 5 分钟长片。"""

    current_total = sum(s.duration_sec for s in base_shots)
    if target_duration_sec <= current_total + 4:
        return base_shots

    is_zh = language == "中文"
    closing = base_shots[-1]
    expanded = list(base_shots[:-1])
    remaining = target_duration_sec - current_total
    extra_idx = 0

    while remaining >= 4.0 and len(expanded) < 35:
        extra_idx += 1
        dur = 6.0 if remaining >= 6.0 else max(4.0, round(remaining, 1))
        remaining -= dur
        act_label = "高潮" if remaining <= 12.0 else "展开"
        clip_id = (
            clip_ids[(extra_idx) % len(clip_ids)]
            if clip_ids and middle_source in ("real_clip", "template_shell")
            else None
        )
        use_ai = middle_source == "ai_i2v" or (
            middle_source == "real_clip" and extra_idx % 2 == 1 and not clip_ids
        )
        src: ShotSourceType = "ai_i2v" if use_ai else middle_source
        strat = "reference_i2v" if use_ai else middle_strategy

        expanded.append(
            ShotSpec(
                id=_shot_id(len(expanded) + 1),
                index=len(expanded) + 1,
                act=act_label,
                title=f"{act_label}演进镜头 {extra_idx}" if is_zh else f"{act_label} Beat {extra_idx}",
                role=f"{act_label}推进",
                source_type=src,
                strategy_id=strat,
                duration_sec=dur,
                prompt=(
                    f"Continuation shot #{extra_idx} maintaining identical visual identity, "
                    f"lighting, and smooth pacing. Context: {brief}. Zero embedded text."
                ),
                narration=(
                    f"进一步展开核心细节第 {extra_idx} 幕，强化节奏与画面沉浸感。"
                    if is_zh
                    else f"Advance visual storytelling in beat {extra_idx} with continuous motion."
                ),
                subtitle_text=f"核心细节展开 {extra_idx}" if is_zh else f"DETAIL BEAT {extra_idx}",
                reference_image_ids=image_ids if src != "code_cta" else [],
                real_clip_asset_id=clip_id,
                chain_from_previous=src == "ai_i2v",
            )
        )

    expanded.append(closing)
    for idx, shot in enumerate(expanded, start=1):
        shot.index = idx
    return expanded


@TemplateRegistry.register
class HookMixTemplate(VideoTemplate):
    """通用奇观混剪母版：前段强视觉吸睛，中段衔接实拍或连续镜头，结尾代码引导。"""

    template_id = "hook_mix"
    name = "奇观混剪"
    category = "混剪类"
    tag = "强吸睛"
    summary = "前五秒视觉奇观吸引停留，中段按目标时长自动编排实拍或连贯镜头，结尾字幕收口。"
    rhythm_label = "吸睛开头 + 动态中段 + 引导收口"
    default_duration_sec = 30
    default_aspect_ratio = "9:16"
    estimated_cost_cny = 4.6
    accent_gradient = "from-[#1E1B4B] via-[#4338CA] to-[#F97316]"
    supports_hud_shell = False

    def build_storyboard(
        self,
        *,
        brief: str,
        aspect_ratio: AspectRatio,
        language: str,
        assets: list[AssetItem],
        target_duration_sec: int | None = None,
        recipe: ViralRecipe | None = None,
    ) -> Storyboard:
        target = target_duration_sec or self.default_duration_sec
        image_ids, clip_ids = _pick_assets(assets)
        is_zh = language == "中文"
        shots = [
            ShotSpec(
                id=_shot_id(1),
                index=1,
                act="开场",
                title="视觉奇观开场",
                role="黄金开头",
                source_type="ai_i2v",
                strategy_id="reference_i2v",
                duration_sec=5.0,
                prompt=(
                    "Cinematic visual hook shot grounded on reference images. "
                    f"Dynamic studio lighting and motion, zero embedded text. Brief: {brief}"
                ),
                narration="开场三秒抓住视线，呈现核心视觉亮点。"
                if is_zh
                else "Grab attention in the first three seconds.",
                subtitle_text="视觉奇观开场" if is_zh else "VISUAL HOOK",
                reference_image_ids=image_ids,
            ),
            ShotSpec(
                id=_shot_id(2),
                index=2,
                act="展开",
                title="核心细节特写",
                role="核心展示",
                source_type="real_clip" if clip_ids else "ai_i2v",
                strategy_id="real_clip" if clip_ids else "reference_i2v",
                duration_sec=6.0,
                prompt=f"Close-up visual detail shot showcasing craftsmanship and texture. Context: {brief}",
                narration="切换近景画面，清晰展现真实细节与质感。"
                if is_zh
                else "Cut to close-up view showcasing authentic detail.",
                subtitle_text="核心细节展示" if is_zh else "REAL DETAIL",
                reference_image_ids=image_ids,
                real_clip_asset_id=clip_ids[0] if clip_ids else None,
                chain_from_previous=not bool(clip_ids),
            ),
            ShotSpec(
                id=_shot_id(3),
                index=3,
                act="高潮",
                title="使用场景演示",
                role="场景呈现",
                source_type="real_clip" if clip_ids else "ai_i2v",
                strategy_id="real_clip" if clip_ids else "reference_i2v",
                duration_sec=6.0,
                prompt=f"Dynamic real-world usage demonstration shot with cinematic camera movement. Context: {brief}",
                narration="还原真实使用场景，直观传递核心价值。"
                if is_zh
                else "Show real-world usage with clear impact.",
                subtitle_text="真实场景演示" if is_zh else "IN ACTION",
                reference_image_ids=image_ids,
                real_clip_asset_id=(
                    clip_ids[1] if len(clip_ids) > 1 else (clip_ids[0] if clip_ids else None)
                ),
                chain_from_previous=not bool(clip_ids),
            ),
            ShotSpec(
                id=_shot_id(4),
                index=4,
                act="收口",
                title="引导尾帧收口",
                role="行动尾帧",
                source_type="code_cta",
                strategy_id="code_cta",
                duration_sec=3.0,
                prompt="Programmatic high-contrast call to action end card.",
                narration="关注或留言了解更多详情。" if is_zh else "Follow or comment to learn more.",
                subtitle_text="点击了解更多" if is_zh else "LEARN MORE",
            ),
        ]
        shots = _expand_long_form_shots(
            base_shots=shots,
            target_duration_sec=target,
            brief=brief,
            language=language,
            image_ids=image_ids,
            clip_ids=clip_ids,
            middle_source="real_clip" if clip_ids else "ai_i2v",
            middle_strategy="real_clip" if clip_ids else "reference_i2v",
        )
        return Storyboard(
            template_id=self.template_id,
            aspect_ratio=aspect_ratio,
            language=language,
            target_duration_sec=target,
            total_duration_sec=round(sum(s.duration_sec for s in shots), 1),
            shots=shots,
        )


@TemplateRegistry.register
class InteractiveShellTemplate(VideoTemplate):
    """通用交互画中画母版：固定界面外壳 + 中心画中画，支持任意时长分步演示。"""

    template_id = "interactive_shell"
    name = "交互画中画"
    category = "画中画"
    tag = "高稳定"
    summary = "固定程序化界面外壳，在中心窗口播放真实视频素材与结构化分步提示。"
    rhythm_label = "固定界面外壳 + 中心画中画"
    default_duration_sec = 30
    default_aspect_ratio = "9:16"
    estimated_cost_cny = 1.4
    accent_gradient = "from-[#0F172A] via-[#1E293B] to-[#0F766E]"
    supports_hud_shell = True

    def build_storyboard(
        self,
        *,
        brief: str,
        aspect_ratio: AspectRatio,
        language: str,
        assets: list[AssetItem],
        target_duration_sec: int | None = None,
        recipe: ViralRecipe | None = None,
    ) -> Storyboard:
        target = target_duration_sec or self.default_duration_sec
        image_ids, clip_ids = _pick_assets(assets)
        is_zh = language == "中文"
        shots = [
            ShotSpec(
                id=_shot_id(1),
                index=1,
                act="开场",
                title="界面主题导入",
                role="主题切入",
                source_type="template_shell",
                strategy_id="interactive_shell",
                duration_sec=5.0,
                prompt=f"Interactive interface frame introducing subject: {brief}",
                narration="进入交互视图，快速定位核心展示对象。"
                if is_zh
                else "Enter interactive view to spotlight the main subject.",
                subtitle_text="主题视图载入" if is_zh else "LOADING VIEW",
                reference_image_ids=image_ids,
                real_clip_asset_id=clip_ids[0] if clip_ids else None,
                hud_config={"header": "REC STUDIO VIEW"},
            ),
            ShotSpec(
                id=_shot_id(2),
                index=2,
                act="展开",
                title="中心画中画展示",
                role="细节呈现",
                source_type="template_shell",
                strategy_id="interactive_shell",
                duration_sec=7.0,
                prompt="Picture-in-picture interactive frame showing authentic clip.",
                narration="在中心画中画窗口呈现真实画面细节。"
                if is_zh
                else "Present authentic visual details inside the focal frame.",
                subtitle_text="核心画面细节" if is_zh else "FOCAL DETAILS",
                reference_image_ids=image_ids,
                real_clip_asset_id=clip_ids[0] if clip_ids else None,
                hud_config={"header": "REC DETAIL MODE"},
            ),
            ShotSpec(
                id=_shot_id(3),
                index=3,
                act="高潮",
                title="分步要点演示",
                role="步骤说明",
                source_type="template_shell",
                strategy_id="interactive_shell",
                duration_sec=7.0,
                prompt="Step-by-step interactive overlay around authentic footage.",
                narration="按步骤拆解关键要点，信息清晰直观。"
                if is_zh
                else "Break down key steps with clear structure.",
                subtitle_text="关键步骤演示" if is_zh else "STEP BY STEP",
                reference_image_ids=image_ids,
                real_clip_asset_id=(
                    clip_ids[1] if len(clip_ids) > 1 else (clip_ids[0] if clip_ids else None)
                ),
                hud_config={"header": "REC STEP VIEW"},
            ),
            ShotSpec(
                id=_shot_id(4),
                index=4,
                act="收口",
                title="总结收口尾帧",
                role="行动尾帧",
                source_type="code_cta",
                strategy_id="code_cta",
                duration_sec=3.0,
                prompt="Programmatic end card summary.",
                narration="保存当前内容，随时查阅完整信息。"
                if is_zh
                else "Save this clip for quick reference.",
                subtitle_text="收藏查看完整内容" if is_zh else "SAVE FOR LATER",
            ),
        ]
        shots = _expand_long_form_shots(
            base_shots=shots,
            target_duration_sec=target,
            brief=brief,
            language=language,
            image_ids=image_ids,
            clip_ids=clip_ids,
            middle_source="template_shell",
            middle_strategy="interactive_shell",
        )
        return Storyboard(
            template_id=self.template_id,
            aspect_ratio=aspect_ratio,
            language=language,
            target_duration_sec=target,
            total_duration_sec=round(sum(s.duration_sec for s in shots), 1),
            shots=shots,
        )


@TemplateRegistry.register
class ViralRemakeTemplate(VideoTemplate):
    """爆款结构复刻母版：按参考视频拆解的全部时间轴拍点逐镜重演。"""

    template_id = "viral_remake"
    name = "爆款复刻"
    category = "复刻类"
    tag = "结构复用"
    summary = "读取四维拆解后的参考视频节奏配方，不限原片时长逐镜替换重拍。"
    rhythm_label = "按拆解配方动态编排"
    default_duration_sec = 30
    default_aspect_ratio = "9:16"
    estimated_cost_cny = 5.2
    accent_gradient = "from-[#3B0764] via-[#7E22CE] to-[#EC4899]"
    supports_hud_shell = False

    def build_storyboard(
        self,
        *,
        brief: str,
        aspect_ratio: AspectRatio,
        language: str,
        assets: list[AssetItem],
        target_duration_sec: int | None = None,
        recipe: ViralRecipe | None = None,
    ) -> Storyboard:
        image_ids, clip_ids = _pick_assets(assets)
        if recipe and recipe.beats:
            target = target_duration_sec or recipe.estimated_duration_sec
            shots: list[ShotSpec] = []
            clip_cursor = 0
            for idx, beat in enumerate(recipe.beats, start=1):
                if beat.source_suggestion == "real_clip":
                    strategy_id = "real_clip"
                    clip_id = clip_ids[clip_cursor % len(clip_ids)] if clip_ids else None
                    clip_cursor += 1
                elif beat.source_suggestion == "template_shell":
                    strategy_id = "interactive_shell"
                    clip_id = clip_ids[0] if clip_ids else None
                elif beat.source_suggestion == "code_cta":
                    strategy_id = "code_cta"
                    clip_id = None
                else:
                    strategy_id = "reference_i2v"
                    clip_id = None

                shots.append(
                    ShotSpec(
                        id=_shot_id(idx),
                        index=idx,
                        act=beat.act,
                        title=beat.role,
                        role=beat.role,
                        source_type=beat.source_suggestion,
                        strategy_id=strategy_id,
                        duration_sec=beat.duration_sec,
                        prompt=(
                            f"Camera: {beat.camera_shot}. Visual pattern: {beat.visual_pattern}. "
                            f"Context: {brief}. Zero embedded text."
                        ),
                        narration=beat.copy_formula,
                        subtitle_text=beat.role,
                        reference_image_ids=image_ids if strategy_id != "code_cta" else [],
                        real_clip_asset_id=clip_id,
                        chain_from_previous=idx > 1 and beat.source_suggestion == "ai_i2v",
                    )
                )
            shots = _expand_long_form_shots(
                base_shots=shots,
                target_duration_sec=target,
                brief=brief,
                language=language,
                image_ids=image_ids,
                clip_ids=clip_ids,
                middle_source="ai_i2v",
                middle_strategy="reference_i2v",
            )
            return Storyboard(
                template_id=self.template_id,
                aspect_ratio=aspect_ratio,
                language=language,
                target_duration_sec=target,
                total_duration_sec=round(sum(s.duration_sec for s in shots), 1),
                shots=shots,
            )

        base = HookMixTemplate().build_storyboard(
            brief=brief,
            aspect_ratio=aspect_ratio,
            language=language,
            assets=assets,
            target_duration_sec=target_duration_sec,
            recipe=None,
        )
        base.template_id = self.template_id
        return base


@TemplateRegistry.register
class PartExplainerTemplate(VideoTemplate):
    """长短片结构讲解母版：支持首尾帧连续运镜与多幕深度演示。"""

    template_id = "part_explainer"
    name = "多幕叙事"
    category = "叙事类"
    tag = "长片连贯"
    summary = "支持关键帧先行与上一镜尾帧接力，适合一至三分钟深度叙事与分步讲解。"
    rhythm_label = "多幕连续运镜 + 尾帧接力"
    default_duration_sec = 60
    default_aspect_ratio = "16:9"
    estimated_cost_cny = 8.0
    accent_gradient = "from-[#0C4A6E] via-[#0284C7] to-[#F59E0B]"
    supports_hud_shell = False

    def build_storyboard(
        self,
        *,
        brief: str,
        aspect_ratio: AspectRatio,
        language: str,
        assets: list[AssetItem],
        target_duration_sec: int | None = None,
        recipe: ViralRecipe | None = None,
    ) -> Storyboard:
        target = target_duration_sec or self.default_duration_sec
        image_ids, clip_ids = _pick_assets(assets)
        is_zh = language == "中文"
        shots = [
            ShotSpec(
                id=_shot_id(1),
                index=1,
                act="开场",
                title="全景建立镜头",
                role="世界观切入",
                source_type="ai_i2v",
                strategy_id="first_last_frame",
                duration_sec=6.0,
                prompt=f"Establishing wide cinematic shot introducing environment and hero subject: {brief}. No text.",
                narration="全景切入，用电影级光影建立整体视觉氛围。"
                if is_zh
                else "Establish the scene with cinematic lighting and scale.",
                subtitle_text="全景视觉建立" if is_zh else "ESTABLISHING SCENE",
                reference_image_ids=image_ids,
            ),
            ShotSpec(
                id=_shot_id(2),
                index=2,
                act="展开",
                title="主体推进特写",
                role="细节解析",
                source_type="ai_i2v",
                strategy_id="reference_i2v",
                duration_sec=6.0,
                prompt=f"Smooth tracking push-in onto the hero subject preserving exact geometry: {brief}. No text.",
                narration="承接上一镜画面顺滑推进，聚焦核心细节。"
                if is_zh
                else "Push in seamlessly from the previous frame to highlight key details.",
                subtitle_text="细节推进特写" if is_zh else "HERO DETAIL",
                reference_image_ids=image_ids,
                chain_from_previous=True,
            ),
            ShotSpec(
                id=_shot_id(3),
                index=3,
                act="高潮",
                title="高光动态演进",
                role="高潮呈现",
                source_type="ai_i2v",
                strategy_id="reference_i2v",
                duration_sec=6.0,
                prompt=f"High-energy climax sequence with dramatic motion and consistent subject styling: {brief}. No text.",
                narration="进入全片视觉高潮，完整展现核心张力。"
                if is_zh
                else "Deliver the visual climax with continuous motion.",
                subtitle_text="核心高潮呈现" if is_zh else "VISUAL CLIMAX",
                reference_image_ids=image_ids,
                chain_from_previous=True,
            ),
            ShotSpec(
                id=_shot_id(4),
                index=4,
                act="收口",
                title="主题收口尾帧",
                role="收口总结",
                source_type="code_cta",
                strategy_id="code_cta",
                duration_sec=4.0,
                prompt="Clean call to action card.",
                narration="点击关注或查看主页获取更多内容。"
                if is_zh
                else "Follow for more chapters and details.",
                subtitle_text="查看更多精彩内容" if is_zh else "EXPLORE MORE",
            ),
        ]
        shots = _expand_long_form_shots(
            base_shots=shots,
            target_duration_sec=target,
            brief=brief,
            language=language,
            image_ids=image_ids,
            clip_ids=clip_ids,
            middle_source="ai_i2v",
            middle_strategy="reference_i2v",
        )
        return Storyboard(
            template_id=self.template_id,
            aspect_ratio=aspect_ratio,
            language=language,
            target_duration_sec=target,
            total_duration_sec=round(sum(s.duration_sec for s in shots), 1),
            shots=shots,
        )
