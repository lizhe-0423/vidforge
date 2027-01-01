"""应用层创作工坊辅助引擎：商业图片风格配方编译与多页轮播图文策划器。"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types

IMAGE_STYLE_PRESETS: dict[str, tuple[str, str]] = {
    "pure_white": (
        "纯白背景",
        "Pure seamless white commercial e-commerce studio backdrop, clean soft even studio lighting, crisp edges, zero clutter",
    ),
    "soft_shadow": (
        "柔阴影",
        "Minimalist light studio tabletop with soft diffused architectural sunlight shadows, airy premium commercial photography",
    ),
    "dark_luxury": (
        "暗黑奢华",
        "Dramatic obsidian dark studio background, subtle golden rim highlight and crisp specular reflections, luxury commercial shot",
    ),
    "macro_front": (
        "正面微距",
        "Ultra-sharp macro front close-up photography revealing fine surface texture, material craftsmanship, shallow depth of field",
    ),
    "angle_45": (
        "45度特写",
        "Hero 45-degree three-quarter commercial product angle on clean studio pedestal, balanced key and fill lighting",
    ),
    "top_down": (
        "俯视正面",
        "Clean flat-lay top-down orthographic studio composition with precise symmetry and crisp crisp shadows",
    ),
    "exploded_view": (
        "分解展示",
        "Precision technical exploded view layout showing internal components cleanly separated in crisp studio space, photorealistic",
    ),
    "hand_held": (
        "手持参考",
        "Authentic natural daylight lifestyle hand-held scale shot showing ergonomic grip and real-world proportions",
    ),
    "multi_angle": (
        "多角度展示",
        "Clean multi-angle studio showcase presenting front, side, and rear perspectives in harmonious balanced composition",
    ),
    "lifestyle_scene": (
        "使用场景",
        "Warm inviting authentic real-world usage environment with natural window light and cinema-grade shallow depth of field",
    ),
}


def compile_studio_image_prompt(raw_prompt: str, style_preset: str, variant_idx: int) -> str:
    """将运营输入的中文画面描述与风格配方编译为高质量生图指令。"""

    style_desc = IMAGE_STYLE_PRESETS.get(style_preset, ("", ""))[1]
    variation_hints = [
        "balanced hero framing",
        "slightly closer dynamic perspective",
        "alternative studio lighting angle",
        "clean detail-focused composition",
    ]
    hint = variation_hints[(variant_idx - 1) % len(variation_hints)]
    parts = [
        "Commercial studio photography, ultra crisp physical realism, strictly preserve reference product appearance, zero overlaid text or watermark.",
    ]
    if style_desc:
        parts.append(f"Visual style: {style_desc}.")
    parts.append(f"Framing: {hint}.")
    parts.append(f"Subject and scene: {raw_prompt.strip()}")
    return " ".join(parts)


@dataclass
class PlannedSlide:
    index: int
    role: str
    headline: str
    body: str
    prompt: str


@dataclass
class PlannedCarousel:
    title: str
    caption: str
    hashtags: list[str]
    slides: list[PlannedSlide]


TEMPLATE_BLUEPRINTS: dict[str, list[tuple[str, str, str]]] = {
    "pain_solution": [
        ("封面钩子", "为什么大家都开始换用这款方案", "一眼看清核心反差与痛点"),
        ("痛点直击", "传统方式最容易踩的 3 个坑", "效率低、细节经不起近看"),
        ("方案登场", "关键结构升级一步到位", "实拍级细节质感清晰呈现"),
        ("细节实证", "近景实测看得见的工艺水准", "高频使用依然稳固可靠"),
        ("场景对比", "前后效果一眼分出高下", "省时省力直接提升体验"),
        ("核心清单", "这 3 处亮点最值得关注", "选对配置少走弯路"),
        ("真实反馈", "上手即用零门槛体验", "新手也能快速掌握要点"),
        ("规格参数", "关键结构与细节全览", "扎实做工经得起放大检验"),
        ("行动收口", "收藏这份实用指南随时回看", "留言获取完整资料与方案"),
    ],
    "step_checklist": [
        ("封面清单", "实用操作步骤一图看懂", "按顺序照做省心高效"),
        ("第 1 步", "先准备好核心主体与配件", "确认外观与接口完好齐全"),
        ("第 2 步", "按正确方向精准对接到位", "细节对齐更稳固安全"),
        ("第 3 步", "开启核心功能快速验证", "第一时间看到直观反馈"),
        ("第 4 步", "进阶玩法与细节调优技巧", "释放更高使用价值"),
        ("避坑提醒", "这 2 个细节千万别忽略", "提前规避常见问题"),
        ("效果总览", "完整成品状态多角度实拍", "结构工整细节清晰"),
        ("保养建议", "日常收纳与维护小贴士", "延长使用寿命保持质感"),
        ("总结收藏", "建议先收藏再跟着实操", "需要同款指南评论区留言"),
    ],
    "review_summary": [
        ("实测封面", "深度上手体验后的真实结论", "优缺点一次说透不绕弯"),
        ("第一印象", "开箱手感与外观工艺实拍", "材质扎实细节处理到位"),
        ("核心亮点", "最让人惊喜的 1 项体验", "解决日常最高频的麻烦"),
        ("细节放大", "微距实拍检验做工与结构", "边角与接口严丝合缝"),
        ("适用场景", "这些人群与场景闭眼入", "匹配度高利用率拉满"),
        ("对比表现", "对比常见方案优势明显", "综合体验更稳定省心"),
        ("使用技巧", "这样搭配效果直接翻倍", "实测最顺手的组合方式"),
        ("注意事项", "入手前先看清这 1 点", "按实际需求理性选择"),
        ("综合评分", "值得收藏参考的实用选择", "有疑问欢迎在评论区交流"),
    ],
    "spec_showcase": [
        ("核心主图", "高精度结构与卖点全图鉴", "一眼锁定产品硬核实力"),
        ("外观轮廓", "黄金 45 度比例与材质质感", "影棚光影勾勒立体线条"),
        ("关键细节", "微距特写呈现精工细节", "每一处接口与纹理清晰可见"),
        ("结构分解", "内部组件与布局一目了然", "硬核配置透明呈现"),
        ("尺寸手感", "真实手持比例直观参考", "轻巧顺手兼顾实用体验"),
        ("多维视角", "多角度还原零死角外观", "正背侧面保持高度一致"),
        ("场景落地", "融入真实使用环境更出片", "自然光影凸显品质感"),
        ("配件一览", "开箱清单与配套方案", "整套齐备到手即用"),
        ("行动引导", "点赞收藏随时对比参考", "点击主页了解更多方案"),
    ],
}


def _clean_json(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


async def plan_carousel_slides(
    *,
    topic: str,
    template_id: str,
    page_count: int,
    language: str,
    credentials: dict[str, Any],
) -> PlannedCarousel:
    """策划多页图文结构：有 Gemini 密钥时由大模型按主题定制每页标题与底图指令，否则走结构模板。"""

    api_key = str(credentials.get("gemini_api_key") or "").strip()
    if api_key:
        try:
            return await asyncio.to_thread(
                _plan_with_gemini_sync,
                api_key,
                topic,
                template_id,
                page_count,
                language,
            )
        except Exception:
            pass
    return _plan_heuristic(topic=topic, template_id=template_id, page_count=page_count, language=language)


def _plan_with_gemini_sync(
    api_key: str,
    topic: str,
    template_id: str,
    page_count: int,
    language: str,
) -> PlannedCarousel:
    client = genai.Client(api_key=api_key)
    prompt = (
        f"You are a senior social media carousel designer (Xiaohongshu / Instagram Carousel). "
        f"Plan a {page_count}-slide commercial photo carousel for topic: {topic}. "
        f"Structure style: {template_id}. Output language for title, headlines, body, caption, hashtags: {language}. "
        f"Each slide's image prompt must be in crisp English describing a photorealistic commercial scene with ZERO overlaid text. "
        f"Return STRICT JSON:\n"
        "{\n"
        '  "title": "Deck title",\n'
        '  "caption": "Engaging social media post caption (2-3 crisp sentences)",\n'
        '  "hashtags": ["tag1", "tag2", "tag3", "tag4"],\n'
        '  "slides": [\n'
        '    {"index": 1, "role": "封面钩子", "headline": "Short punchy headline <= 16 chars", "body": "1 concise supporting line", "prompt": "English photo prompt without text"}\n'
        "  ]\n"
        "}"
    )
    resp = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    data = json.loads(_clean_json(resp.text or ""))
    raw_slides = data.get("slides") or []
    slides: list[PlannedSlide] = []
    for idx in range(1, page_count + 1):
        item = raw_slides[idx - 1] if idx - 1 < len(raw_slides) else {}
        slides.append(
            PlannedSlide(
                index=idx,
                role=str(item.get("role") or (f"第 {idx} 页")),
                headline=str(item.get("headline") or f"{topic[:14]} 要点 {idx}"),
                body=str(item.get("body") or ""),
                prompt=str(
                    item.get("prompt")
                    or f"Commercial studio photograph illustrating {topic}, slide {idx}, zero text"
                ),
            )
        )
    return PlannedCarousel(
        title=str(data.get("title") or topic[:20]),
        caption=str(data.get("caption") or f"{topic} 完整图文拆解，建议收藏。"),
        hashtags=[str(h).lstrip("#") for h in (data.get("hashtags") or []) if str(h).strip()][:6],
        slides=slides,
    )


def _plan_heuristic(
    *,
    topic: str,
    template_id: str,
    page_count: int,
    language: str,
) -> PlannedCarousel:
    clean_topic = topic.strip()
    short_title = clean_topic[:14]
    blueprint = TEMPLATE_BLUEPRINTS.get(template_id, TEMPLATE_BLUEPRINTS["pain_solution"])

    is_en = language.lower().startswith("en")
    slides: list[PlannedSlide] = []
    angle_prompts = [
        "hero studio angle with clean dramatic key lighting",
        "close-up macro texture detail highlighting craftsmanship",
        "clean 45-degree product showcase on warm minimal surface",
        "authentic lifestyle usage moment in natural daylight",
        "top-down organized flat-lay composition",
        "precision side profile highlighting structure and proportion",
        "warm ambient environment hero shot",
        "clean studio detail highlight with soft rim light",
        "refined closing hero shot with balanced negative space",
    ]

    for idx in range(1, page_count + 1):
        # 始终保证首尾页分别是钩子与收口
        if idx == 1:
            role, head, body = blueprint[0]
            if is_en:
                head = f"{short_title}: Key Highlights"
            else:
                head = (
                    short_title
                    if any(k in short_title for k in ("亮点", "拆解", "指南", "清单", "评测"))
                    else f"{short_title} 核心亮点"
                )
        elif idx == page_count:
            role, head, body = blueprint[-1]
            if is_en:
                role, head, body = "Summary", "Save This Guide", "Comment below for full specs"
        else:
            role, head, body = blueprint[(idx - 1) % (len(blueprint) - 1)]
            if is_en:
                role = f"Slide {idx}"
                head = f"Highlight {idx - 1}: {short_title}"
                body = "Crisp commercial visual detail and real-world clarity"

        slides.append(
            PlannedSlide(
                index=idx,
                role=role,
                headline=head,
                body=body,
                prompt=(
                    f"Commercial editorial photograph for {clean_topic}, "
                    f"{angle_prompts[(idx - 1) % len(angle_prompts)]}, "
                    f"strictly preserve reference product appearance, zero text or watermark."
                ),
            )
        )

    caption = (
        f"Swipe through all {page_count} slides for the complete breakdown of {clean_topic}."
        if is_en
        else f"整理了关于「{clean_topic}」的 {page_count} 页精华图文拆解，建议先收藏随时参考。"
    )
    hashtags = (
        ["ProductDesign", "VisualGuide", "CreatorStudio", "Featured"]
        if is_en
        else ["产品种草", "图文拆解", "实拍细节", "干货合集"]
    )
    return PlannedCarousel(
        title=f"{short_title} 图文合集" if not is_en else f"{short_title} Carousel",
        caption=caption,
        hashtags=hashtags,
        slides=slides,
    )
