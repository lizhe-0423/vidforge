"""Google Flow 同源架构：多模态推理编排 + 标准工具调用 + 自动回写项目资产池。

工作流闭环：
    1. 视觉提取与规划（analyze_assets）：读取上传或 @ 引用的多张参考图与项目历史风格记忆，
       抽取物理结构不变量并规划需要调用的工具序列；
    2. 互补多视角出图（generate_images）：按会话默认生图模型与输出数并发出图，生成后自动
       回写项目媒体库并获得独立 asset_id；
    3. 自动串联视频生成（generate_video）：将上一步刚入库的高清互补图自动注入默认视频模型
       （如 Omni 1.2 Flash、Veo 3.1 或 Seedance 2.5），完成后再次自动写回媒体库；
    4. 可选多语配音（generate_voiceover）：结合项目说明或知识库要点合成语音并入库；
    5. 实时事件回调（on_event）：供 SSE 接口逐秒推送思考进度、中间图资产与最终成片。
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from vidforge.agent.consistency import BestImageSelector, ReferenceImageSelector
from vidforge.core.storage import MediaStorage
from vidforge.domain.schemas import (
    AgentExecutionStep,
    AssetItem,
    FlowChatMessage,
    FlowDefaultSettings,
    FlowProjectMemory,
    FlowSession,
)
from vidforge.providers.base import ProviderRegistry, VideoGenerationRequest
from vidforge.providers.image_base import ImageProviderRegistry, KeyframeRequest
from vidforge.providers.tts_base import TtsProviderRegistry, TtsRequest

EventCallback = Callable[[dict[str, Any]], Awaitable[None]]
AssetRegistrar = Callable[..., Awaitable[AssetItem]]

VIEW_PRESETS: list[tuple[str, str, str]] = [
    (
        "前右 3/4 视角",
        "front-right 3/4 isometric studio view showing primary front face, right side ports, top fasteners, and mounting brackets",
        "完整呈现正面主结构、右侧接口端面与顶面紧固细节",
    ),
    (
        "后左 3/4 视角",
        "rear-left 3/4 opposite complementary studio view showing rear auxiliary connectors, left side panel vents, and grounding bolts",
        "完整呈现背面辅助接口、左侧结构细节与底部支耳轮廓",
    ),
    (
        "顶视俯拍视角",
        "clean top-down orthographic studio render highlighting top cover layout, alignment bolts, and exact symmetrical proportions",
        "正上方俯拍清晰展示顶盖排布、对称结构与接口方位",
    ),
    (
        "关键细节特写",
        "macro studio close-up highlighting material craftsmanship, surface texture, precision connectors, and realistic metallic reflections",
        "微距特写呈现材质工艺、表面纹理与关键接口细节",
    ),
]


@dataclass
class _PlannedImageTask:
    view_label: str
    title: str
    prompt: str
    detail_note: str


@dataclass
class _PlannedVideoTask:
    title: str
    prompt: str
    duration_sec: int
    use_generated_images: bool = True


@dataclass
class _TurnPlan:
    subject_name: str
    visual_style: str
    extracted_specs: list[str] = field(default_factory=list)
    thinking_summary: str = ""
    intro_text: str = ""
    image_tasks: list[_PlannedImageTask] = field(default_factory=list)
    video_tasks: list[_PlannedVideoTask] = field(default_factory=list)
    voiceover_text: str = ""
    closing_summary: str = ""
    follow_up_suggestions: list[str] = field(default_factory=list)


def _clean_json_text(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _make_handle(prefix: str, suffix: str) -> str:
    safe = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff_]+", "", prefix)[:10] or "素材"
    return f"@{safe}_{suffix}"


class FlowDirectorAgent:
    """多模态对话制片 Agent，协调视觉理解、生图、生视频、配音与资产自动回写。"""

    def __init__(
        self,
        *,
        storage: MediaStorage,
        credentials: dict[str, Any],
        register_asset: AssetRegistrar,
    ) -> None:
        self.storage = storage
        self.credentials = credentials
        self.register_asset = register_asset

    async def run_turn(
        self,
        *,
        session: FlowSession,
        user_text: str,
        attached_assets: list[AssetItem],
        session_assets: list[AssetItem],
        deep_thinking: bool | None = None,
        on_event: EventCallback | None = None,
    ) -> tuple[FlowChatMessage, FlowChatMessage]:
        """执行一轮完整的对话制片任务：视觉解析 -> 工具链执行 -> 自动入库 -> 返回消息对。"""

        use_deep = session.settings.deep_thinking if deep_thinking is None else deep_thinking
        turn_started = time.perf_counter()

        async def _emit(payload: dict[str, Any]) -> None:
            if on_event is not None:
                await on_event(payload)

        user_msg = FlowChatMessage(
            id=f"msg_{uuid.uuid4().hex[:10]}",
            role="user",
            text=user_text.strip(),
            attached_asset_ids=[a.id for a in attached_assets],
            created_at=datetime.now(UTC),
        )

        # 解析可用于视觉参考的图像路径：优先本轮附带图，其次本会话最近生成的建模图/上传图
        image_kinds = ("product_image", "generated_image")
        explicit_images = [a for a in attached_assets if a.kind in image_kinds]
        recent_session_images = [a for a in session_assets if a.kind in image_kinds]
        reference_assets = explicit_images or recent_session_images[:4]

        # 解析引擎展示名称用于清晰反馈
        img_provider_name = self._resolve_image_provider_name(session.settings.image_provider_id)
        vid_provider_name = self._resolve_video_provider_name(session.settings.video_provider_id)

        steps: list[AgentExecutionStep] = []

        # Step 1: 多模态视觉解析与任务规划
        analyze_step_id = f"stp_{uuid.uuid4().hex[:8]}"
        analyze_started = time.perf_counter()
        await _emit(
            {
                "type": "step_started",
                "step": {
                    "id": analyze_step_id,
                    "tool_name": "analyze_assets",
                    "label": "深度解析参考素材与规划工具链" if use_deep else "快速解析创作指令",
                    "status": "running",
                },
            }
        )

        plan = await self._plan_turn(
            session=session,
            user_text=user_text,
            reference_assets=reference_assets,
            img_provider_name=img_provider_name,
            vid_provider_name=vid_provider_name,
            deep_thinking=use_deep,
        )

        # 更新项目级跨轮记忆
        if plan.subject_name:
            session.memory.subject_name = plan.subject_name
        if plan.visual_style:
            session.memory.visual_style = plan.visual_style
        if plan.extracted_specs:
            merged_specs = list(dict.fromkeys([*session.memory.extracted_specs, *plan.extracted_specs]))
            session.memory.extracted_specs = merged_specs[:12]

        analyze_elapsed = round(time.perf_counter() - analyze_started, 1)
        analyze_step = AgentExecutionStep(
            id=analyze_step_id,
            tool_name="analyze_assets",
            label="提取视觉结构与制定执行方案",
            status="completed",
            elapsed_sec=analyze_elapsed,
            summary=plan.intro_text or plan.thinking_summary,
        )
        steps.append(analyze_step)
        await _emit({"type": "step_completed", "step": analyze_step.model_dump(mode="json")})

        # Step 2: 并发生成高清多视角或概念参考图，并自动回写项目资产池
        newly_generated_images: list[AssetItem] = []
        if plan.image_tasks:
            img_step_id = f"stp_{uuid.uuid4().hex[:8]}"
            img_started = time.perf_counter()
            await _emit(
                {
                    "type": "step_started",
                    "step": {
                        "id": img_step_id,
                        "tool_name": "generate_images",
                        "label": f"调用 {img_provider_name} 生成 {len(plan.image_tasks)} 张高清参考图",
                        "status": "running",
                    },
                }
            )
            try:
                newly_generated_images = await self._run_image_tool(
                    session=session,
                    tasks=plan.image_tasks,
                    reference_assets=reference_assets,
                )
                for created_asset in newly_generated_images:
                    await _emit({"type": "asset_created", "asset": created_asset.model_dump(mode="json")})
                img_step = AgentExecutionStep(
                    id=img_step_id,
                    tool_name="generate_images",
                    label=f"使用 {img_provider_name} 生成 {len(newly_generated_images)} 张高清建模与参考图",
                    status="completed",
                    elapsed_sec=round(time.perf_counter() - img_started, 1),
                    summary=plan.intro_text,
                    output_assets=newly_generated_images,
                )
            except Exception as exc:
                img_step = AgentExecutionStep(
                    id=img_step_id,
                    tool_name="generate_images",
                    label=f"调用 {img_provider_name} 生成图像",
                    status="failed",
                    elapsed_sec=round(time.perf_counter() - img_started, 1),
                    error_message=str(exc),
                )
            steps.append(img_step)
            await _emit({"type": "step_completed", "step": img_step.model_dump(mode="json")})

        # Step 3: 自动串联视频生成（优先把刚生成的互补建模图注入默认视频模型）
        newly_generated_videos: list[AssetItem] = []
        if plan.video_tasks:
            vid_step_id = f"stp_{uuid.uuid4().hex[:8]}"
            vid_started = time.perf_counter()
            await _emit(
                {
                    "type": "step_started",
                    "step": {
                        "id": vid_step_id,
                        "tool_name": "generate_video",
                        "label": f"调用 {vid_provider_name} 制作 {plan.video_tasks[0].duration_sec} 秒展示视频",
                        "status": "running",
                    },
                }
            )
            try:
                video_refs = newly_generated_images if newly_generated_images else reference_assets
                newly_generated_videos = await self._run_video_tool(
                    session=session,
                    tasks=plan.video_tasks,
                    reference_assets=video_refs,
                )
                for created_asset in newly_generated_videos:
                    await _emit({"type": "asset_created", "asset": created_asset.model_dump(mode="json")})
                vid_step = AgentExecutionStep(
                    id=vid_step_id,
                    tool_name="generate_video",
                    label=f"使用 {vid_provider_name} 生成 {len(newly_generated_videos)} 段高清视频",
                    status="completed",
                    elapsed_sec=round(time.perf_counter() - vid_started, 1),
                    summary=(
                        f"已自动串联最新生成的 {len(video_refs)} 张视角参考图完成动态渲染并归档至项目媒体池。"
                        if newly_generated_images
                        else "已基于选定参考图完成动态渲染并归档至项目媒体池。"
                    ),
                    output_assets=newly_generated_videos,
                )
            except Exception as exc:
                vid_step = AgentExecutionStep(
                    id=vid_step_id,
                    tool_name="generate_video",
                    label=f"调用 {vid_provider_name} 制作视频",
                    status="failed",
                    elapsed_sec=round(time.perf_counter() - vid_started, 1),
                    error_message=str(exc),
                )
            steps.append(vid_step)
            await _emit({"type": "step_completed", "step": vid_step.model_dump(mode="json")})

        # Step 4: 按需生成多语配音并写回媒体库
        newly_generated_audios: list[AssetItem] = []
        if plan.voiceover_text.strip():
            tts_step_id = f"stp_{uuid.uuid4().hex[:8]}"
            tts_started = time.perf_counter()
            await _emit(
                {
                    "type": "step_started",
                    "step": {
                        "id": tts_step_id,
                        "tool_name": "generate_voiceover",
                        "label": "合成配套多语解说配音",
                        "status": "running",
                    },
                }
            )
            try:
                audio_asset = await self._run_voiceover_tool(
                    session=session,
                    text=plan.voiceover_text.strip(),
                )
                newly_generated_audios.append(audio_asset)
                await _emit({"type": "asset_created", "asset": audio_asset.model_dump(mode="json")})
                tts_step = AgentExecutionStep(
                    id=tts_step_id,
                    tool_name="generate_voiceover",
                    label="已合成解说配音并存入媒体库",
                    status="completed",
                    elapsed_sec=round(time.perf_counter() - tts_started, 1),
                    summary=f"配音文案：{plan.voiceover_text.strip()}",
                    output_assets=[audio_asset],
                )
            except Exception as exc:
                tts_step = AgentExecutionStep(
                    id=tts_step_id,
                    tool_name="generate_voiceover",
                    label="合成解说配音",
                    status="failed",
                    elapsed_sec=round(time.perf_counter() - tts_started, 1),
                    error_message=str(exc),
                )
            steps.append(tts_step)
            await _emit({"type": "step_completed", "step": tts_step.model_dump(mode="json")})

        # 构建结构化交付要点清单
        highlights: list[str] = []
        for task in plan.image_tasks:
            highlights.append(f"{task.view_label}：{task.detail_note}")
        if plan.extracted_specs:
            highlights.append(f"锁定核心特征：{'、'.join(plan.extracted_specs[:5])}")
        if newly_generated_videos:
            highlights.append(
                "动态成片已自动归档至项目媒体库，随时可通过 @ 引用或一键推送到四步制片台精剪包装"
            )

        total_elapsed = round(time.perf_counter() - turn_started, 1)
        assistant_msg = FlowChatMessage(
            id=f"msg_{uuid.uuid4().hex[:10]}",
            role="assistant",
            text=plan.closing_summary or plan.intro_text,
            thinking_summary=plan.thinking_summary,
            steps=steps,
            highlights=highlights,
            follow_up_suggestions=plan.follow_up_suggestions
            or [
                "沿用同一风格再生成俯视图与细节特写",
                "结合产品要点生成一段中文解说配音",
                "基于最新建模图再做一条 9:16 竖屏推广短片",
            ],
            total_elapsed_sec=total_elapsed,
            generated_image_count=len(newly_generated_images),
            generated_video_count=len(newly_generated_videos),
            generated_audio_count=len(newly_generated_audios),
            created_at=datetime.now(UTC),
        )
        return user_msg, assistant_msg

    def _resolve_image_provider_name(self, provider_id: str) -> str:
        for meta in ImageProviderRegistry.list_metadata(self.storage, self.credentials):
            if meta.id == provider_id:
                return meta.name
        return provider_id

    def _resolve_video_provider_name(self, provider_id: str) -> str:
        for meta in ProviderRegistry.list_metadata(self.storage, self.credentials):
            if meta.id == provider_id:
                return meta.name
        return provider_id

    async def _plan_turn(
        self,
        *,
        session: FlowSession,
        user_text: str,
        reference_assets: list[AssetItem],
        img_provider_name: str,
        vid_provider_name: str,
        deep_thinking: bool,
    ) -> _TurnPlan:
        """优先调用 Gemini 多模态大模型解析全部参考图并输出工具链计划，无密钥时走智能本地规划器。"""

        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if api_key:
            try:
                return await asyncio.to_thread(
                    self._plan_with_gemini_sync,
                    api_key,
                    session,
                    user_text,
                    reference_assets,
                    img_provider_name,
                    vid_provider_name,
                    deep_thinking,
                )
            except Exception:
                pass
        return self._plan_heuristic(
            session=session,
            user_text=user_text,
            reference_assets=reference_assets,
            img_provider_name=img_provider_name,
            vid_provider_name=vid_provider_name,
        )

    def _plan_with_gemini_sync(
        self,
        api_key: str,
        session: FlowSession,
        user_text: str,
        reference_assets: list[AssetItem],
        img_provider_name: str,
        vid_provider_name: str,
        deep_thinking: bool,
    ) -> _TurnPlan:
        client = genai.Client(api_key=api_key)
        settings: FlowDefaultSettings = session.settings
        memory: FlowProjectMemory = session.memory

        history_lines = [f"{m.role}: {m.text[:140]}" for m in session.messages[-6:]]
        system_prompt = (
            "你是 vidforge 对话制片总导演 Agent（对标 Google Flow Agent）。\n"
            "请仔细查看附带的全部产品或工程参考图，提取真实物理外观、接口、材质、颜色与结构不变量，"
            "继承项目已锁定的视觉风格记忆，并结合用户默认引擎配置输出严格 JSON 执行计划。\n\n"
            "核心制片规则：\n"
            "1. 当用户需要“不同角度建模图/多视角参考图 + 360°旋转/展示视频”时，严禁直接把零散原图扔给视频模型；"
            "必须先在 image_tasks 规划正反互补视角（如前右 3/4 与后左 3/4），覆盖全部侧面与顶盖，"
            "再在 video_tasks 中设置 use_generated_images=true 自动衔接新建模图。\n"
            "2. 如果用户只要求出图（如“再出一张俯视图”），video_tasks 置空数组 []。\n"
            "3. 如果用户只要求把已选图转视频，image_tasks 置空数组 []，video_tasks 设置 use_generated_images=false。\n"
            "4. 仅当用户提到配音、口播、讲解、旁白时填写 voiceover_text，否则留空字符串。\n"
            "5. 所有图像与视频 prompt 必须用高精度英文书写，明确要求保留原图全部物理细节、零文字水印；"
            "其余展示文案用简洁自然的中文。\n\n"
            f"当前默认配置：生图引擎={img_provider_name}（比例 {settings.image_aspect_ratio}，默认 {settings.image_count} 张）；"
            f"视频引擎={vid_provider_name}（比例 {settings.video_aspect_ratio}，默认 {settings.video_duration_sec} 秒，{settings.video_count} 段）。\n"
            f"当前项目记忆：主体={memory.subject_name or '待识别'}，锁定风格={memory.visual_style or '商业影棚写实渲染风格'}，"
            f"已有特征={memory.extracted_specs}，知识库补充={memory.knowledge_notes or '无'}。\n"
            f"最近对话上下文：\n" + ("\n".join(history_lines) if history_lines else "首轮对话") + "\n\n"
            "请仅返回合法 JSON 对象，字段必须严格包含：\n"
            "{\n"
            '  "subject_name": "识别出的主体中文名",\n'
            '  "visual_style": "锁定的中文影棚光影与材质风格描述",\n'
            '  "extracted_specs": ["从参考图中观察到的具体结构/接口/材质特征1", "特征2"],\n'
            '  "thinking_summary": "一句简洁的规划思考说明",\n'
            '  "intro_text": "告知用户即将调用哪些默认引擎与视角策略的一段话",\n'
            '  "image_tasks": [\n'
            '    {"view_label": "前右 3/4 视角", "title": "主体前右3/4建模图", "prompt": "Detailed English prompt...", "detail_note": "中文说明该视角还原了哪些细节"}\n'
            "  ],\n"
            '  "video_tasks": [\n'
            '    {"title": "主体 360° 全景环绕视频", "prompt": "Detailed English motion prompt...", "duration_sec": 10, "use_generated_images": true}\n'
            "  ],\n"
            '  "voiceover_text": "",\n'
            '  "closing_summary": "交付后的专业中文总结",\n'
            '  "follow_up_suggestions": ["下一步建议1", "下一步建议2", "下一步建议3"]\n'
            "}"
        )

        parts: list[types.Part] = [types.Part.from_text(text=f"{system_prompt}\n\n用户本轮指令：{user_text}")]
        for asset in reference_assets[:8]:
            path = Path(asset.file_path)
            if path.exists():
                mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                parts.append(types.Part.from_bytes(data=path.read_bytes(), mime_type=mime))

        model_name = "gemini-2.5-pro" if deep_thinking else "gemini-2.5-flash"
        resp = client.models.generate_content(
            model=model_name,
            contents=types.Content(role="user", parts=parts),
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        raw = resp.text or ""
        data = json.loads(_clean_json_text(raw))

        image_tasks = [
            _PlannedImageTask(
                view_label=str(item.get("view_label") or f"视角 {idx}"),
                title=str(item.get("title") or f"参考图 {idx}"),
                prompt=str(item.get("prompt") or user_text),
                detail_note=str(item.get("detail_note") or "完整还原参考图主体细节与材质质感"),
            )
            for idx, item in enumerate(data.get("image_tasks") or [], start=1)
        ][:4]

        video_tasks = [
            _PlannedVideoTask(
                title=str(item.get("title") or "高清展示视频"),
                prompt=str(item.get("prompt") or user_text),
                duration_sec=max(4, min(15, int(item.get("duration_sec") or settings.video_duration_sec))),
                use_generated_images=bool(item.get("use_generated_images", True)),
            )
            for item in (data.get("video_tasks") or [])
        ][:2]

        return _TurnPlan(
            subject_name=str(data.get("subject_name") or memory.subject_name or "核心产品主体"),
            visual_style=str(data.get("visual_style") or memory.visual_style or "深灰科技影棚写实渲染风格"),
            extracted_specs=[str(s) for s in (data.get("extracted_specs") or []) if str(s).strip()][:8],
            thinking_summary=str(data.get("thinking_summary") or "已完成多图视觉特征解析与互补视角规划"),
            intro_text=str(data.get("intro_text") or ""),
            image_tasks=image_tasks,
            video_tasks=video_tasks,
            voiceover_text=str(data.get("voiceover_text") or ""),
            closing_summary=str(data.get("closing_summary") or ""),
            follow_up_suggestions=[
                str(x) for x in (data.get("follow_up_suggestions") or []) if str(x).strip()
            ][:4],
        )

    def _plan_heuristic(
        self,
        *,
        session: FlowSession,
        user_text: str,
        reference_assets: list[AssetItem],
        img_provider_name: str,
        vid_provider_name: str,
    ) -> _TurnPlan:
        """零密钥智能规则规划器：完整跑通互补视角出图 -> 自动串联视频 -> 资产回写闭环。"""

        settings = session.settings
        memory = session.memory
        text = user_text.strip()
        lower = text.lower()

        subject = memory.subject_name
        if not subject:
            if reference_assets:
                first_title = reference_assets[0].title.strip()
                subject = re.sub(r"\.[a-zA-Z0-9]+$", "", first_title)[:18] or "核心展示主体"
            else:
                subject = text[:14]

        visual_style = memory.visual_style or (
            "深灰科技影棚写实金属渲染风格"
            if any(k in lower for k in ("建模", "3d", "工业", "控制器", "零件", "机械", "金属", "旋转"))
            else "电影级自然光影商业质感风格"
        )

        wants_image = any(
            k in lower
            for k in (
                "图",
                "建模",
                "视角",
                "角度",
                "首帧",
                "概念",
                "俯视",
                "正视",
                "特写",
                "海报",
                "3d",
                "render",
                "image",
            )
        )
        wants_video = any(
            k in lower
            for k in (
                "视频",
                "旋转",
                "360",
                "环绕",
                "全景",
                "动起来",
                "动画",
                "短片",
                "广告",
                "展示",
                "asmr",
                "video",
                "orbit",
            )
        )
        wants_voice = any(k in lower for k in ("配音", "口播", "讲解", "旁白", "语音", "voice"))

        # 若用户意图较泛且带图，默认采用「先互补出图再串联视频」的最稳黄金管线
        if not wants_image and not wants_video and not wants_voice:
            wants_image = True
            wants_video = True

        # 若仅明确请求某一个单视角，如“俯视图”或“特写”
        is_top_view = "俯视" in text or "顶视" in text
        is_closeup = "特写" in text or "局部" in text

        image_tasks: list[_PlannedImageTask] = []
        if wants_image:
            count = 1 if (is_top_view or is_closeup) and not wants_video else settings.image_count
            selected_presets = list(VIEW_PRESETS)
            if is_top_view:
                selected_presets = [VIEW_PRESETS[2], VIEW_PRESETS[3], VIEW_PRESETS[0], VIEW_PRESETS[1]]
            elif is_closeup:
                selected_presets = [VIEW_PRESETS[3], VIEW_PRESETS[0], VIEW_PRESETS[1], VIEW_PRESETS[2]]

            for idx in range(count):
                view_label, view_en, detail_note = selected_presets[idx % len(selected_presets)]
                image_tasks.append(
                    _PlannedImageTask(
                        view_label=view_label,
                        title=f"{subject} {view_label}",
                        prompt=(
                            f"Photorealistic commercial studio render of {subject}, {view_en}, "
                            f"style: {visual_style}. Strictly preserve every physical proportion, "
                            f"color, port, and surface detail from the reference images. "
                            f"User intent: {text}. Zero text, zero watermark."
                        ),
                        detail_note=detail_note,
                    )
                )

        video_tasks: list[_PlannedVideoTask] = []
        if wants_video:
            is_orbit = any(k in lower for k in ("360", "旋转", "环绕", "全景", "orbit"))
            motion_desc = (
                "smooth 360-degree continuous orbital turntable camera showcase around the subject, "
                "maintaining consistent geometry across all four sides and top surface, subtle metallic specular reflections"
                if is_orbit
                else "cinematic smooth slow dolly push-in and graceful hero reveal with crisp authentic physical texture and subtle ambient sound"
            )
            for idx in range(settings.video_count):
                suffix = f" #{idx + 1}" if settings.video_count > 1 else ""
                video_tasks.append(
                    _PlannedVideoTask(
                        title=f"{subject} {'360° 全景环绕视频' if is_orbit else '动态展示视频'}{suffix}",
                        prompt=(
                            f"Commercial {settings.video_aspect_ratio} hero video of {subject}, {motion_desc}, "
                            f"style: {visual_style}. Strictly maintain subject fidelity from the reference views, "
                            f"zero overlaid text. User intent: {text}."
                        ),
                        duration_sec=settings.video_duration_sec,
                        use_generated_images=bool(image_tasks),
                    )
                )

        voiceover_text = ""
        if wants_voice:
            kb_hint = session.memory.knowledge_notes.strip()[:60]
            voiceover_text = f"为您展示{subject}的核心结构与工艺细节。{kb_hint or '每个接口与材质均精准还原，助力高效演示与转化。'}"

        extracted_specs = [
            f"参考资产数 {len(reference_assets)} 项",
            f"统一光影风格：{visual_style}",
            f"输出画幅：{settings.image_aspect_ratio}",
        ]
        if session.memory.knowledge_notes.strip():
            extracted_specs.append(f"已挂载知识要点：{session.memory.knowledge_notes.strip()[:24]}")

        plan_parts: list[str] = []
        if image_tasks:
            plan_parts.append(
                f"先使用默认图像引擎 {img_provider_name} 按设定生成 {len(image_tasks)} 张互补视角参考图"
            )
        if video_tasks:
            chain_phrase = "随后自动基于新建模图" if image_tasks else "基于当前选定参考图"
            plan_parts.append(
                f"{chain_phrase}调用默认视频引擎 {vid_provider_name} 制作 {video_tasks[0].duration_sec} 秒高清展示视频"
            )
        if voiceover_text:
            plan_parts.append("并同步合成配套解说配音")

        intro_text = f"我将沿用「{visual_style}」，" + "，".join(plan_parts) + "。"
        closing_summary = (
            f"已为你完成「{subject}」本轮生成任务，所有新生成的图像与视频均已自动存入项目媒体库，"
            f"你可以直接在下方输入 @ 引用任意产物继续精调，或点击一键转入四步制片台完成加字幕与多版本导出。"
        )
        return _TurnPlan(
            subject_name=subject,
            visual_style=visual_style,
            extracted_specs=extracted_specs,
            thinking_summary=f"已分析 {len(reference_assets)} 项参考素材并锁定「{visual_style}」，按默认配置编排 {len(image_tasks)} 张图与 {len(video_tasks)} 段视频。",
            intro_text=intro_text,
            image_tasks=image_tasks,
            video_tasks=video_tasks,
            voiceover_text=voiceover_text,
            closing_summary=closing_summary,
            follow_up_suggestions=[
                f"沿用同一风格再生成 {subject} 俯视图与局部特写",
                f"为 {subject} 生成一段沉浸式中文解说配音",
                "基于最新建模图输出 9:16 竖屏引流展示视频",
            ],
        )

    async def _run_image_tool(
        self,
        *,
        session: FlowSession,
        tasks: list[_PlannedImageTask],
        reference_assets: list[AssetItem],
    ) -> list[AssetItem]:
        provider = ImageProviderRegistry.create(
            session.settings.image_provider_id,
            storage=self.storage,
            credentials=self.credentials,
        )
        ref_selector = ReferenceImageSelector(self.credentials)
        best_selector = BestImageSelector(self.credentials)
        num_candidates = (
            2
            if (session.settings.best_of_n or bool(self.credentials.get("enable_best_of_n_keyframes", False)))
            else 1
        )

        async def _gen_raw(idx: int, task: _PlannedImageTask):
            sel = await ref_selector.select(
                assets=reference_assets,
                prompt=task.prompt,
                max_refs=4,
            )
            res = await best_selector.generate_best(
                provider=provider,
                request=KeyframeRequest(
                    shot_id=f"{session.id}_img_{idx}_{uuid.uuid4().hex[:4]}",
                    prompt=sel.compiled_prompt or task.prompt,
                    aspect_ratio=session.settings.image_aspect_ratio,
                    reference_image_paths=sel.selected_paths,
                    version=idx,
                    title=task.title,
                    act=task.view_label,
                    num_candidates=num_candidates,
                ),
                num_candidates=num_candidates,
            )
            return idx, task, res

        # 并发执行多视角生图，再按序串行写入数据库，彻底避免同一 AsyncSession 并发 commit 冲突
        generated = await asyncio.gather(*(_gen_raw(i, t) for i, t in enumerate(tasks, start=1)))
        created_assets: list[AssetItem] = []
        for idx, task, res in generated:
            asset = await self.register_asset(
                group_name=session.title,
                tag_handle=_make_handle(task.title, f"图{idx}"),
                title=task.title,
                kind="generated_image",
                file_path=res.image_path,
                file_url=res.image_url,
                duration_sec=0.0,
                metadata={
                    "source": "flow_agent",
                    "session_id": session.id,
                    "view_label": task.view_label,
                    "provider_id": res.provider_id,
                    "aspect_ratio": session.settings.image_aspect_ratio,
                },
            )
            created_assets.append(asset)
        return created_assets

    async def _run_video_tool(
        self,
        *,
        session: FlowSession,
        tasks: list[_PlannedVideoTask],
        reference_assets: list[AssetItem],
    ) -> list[AssetItem]:
        provider = ProviderRegistry.create(
            session.settings.video_provider_id,
            storage=self.storage,
            credentials=self.credentials,
        )
        ref_paths = [Path(a.file_path) for a in reference_assets if Path(a.file_path).exists()][:4]
        first_frame = ref_paths[0] if len(ref_paths) == 1 else None
        extra_refs = ref_paths if len(ref_paths) > 1 else ref_paths

        created: list[AssetItem] = []
        for idx, task in enumerate(tasks, start=1):
            res = await provider.generate(
                VideoGenerationRequest(
                    shot_id=f"{session.id}_vid_{idx}_{uuid.uuid4().hex[:4]}",
                    prompt=task.prompt,
                    duration_sec=float(task.duration_sec),
                    aspect_ratio=session.settings.video_aspect_ratio,
                    language="中文",
                    reference_image_paths=extra_refs,
                    first_frame_path=first_frame,
                    version=idx,
                    title=task.title,
                )
            )
            asset = await self.register_asset(
                group_name=session.title,
                tag_handle=_make_handle(task.title, f"视频{idx}"),
                title=task.title,
                kind="generated_video",
                file_path=res.video_path,
                file_url=res.video_url,
                duration_sec=res.duration_sec,
                metadata={
                    "source": "flow_agent",
                    "session_id": session.id,
                    "provider_id": res.provider_id,
                    "aspect_ratio": session.settings.video_aspect_ratio,
                },
            )
            created.append(asset)
        return created

    async def _run_voiceover_tool(
        self,
        *,
        session: FlowSession,
        text: str,
    ) -> AssetItem:
        tts = TtsProviderRegistry.create("edge_tts", storage=self.storage, credentials=self.credentials)
        res = await tts.synthesize(
            TtsRequest(
                shot_id=f"{session.id}_tts_{uuid.uuid4().hex[:6]}",
                text=text,
                voice_id=session.settings.voice_id or "zh-CN-YunxiNeural",
                language="中文",
            )
        )
        return await self.register_asset(
            group_name=session.title,
            tag_handle=_make_handle(session.memory.subject_name or "解说", "配音"),
            title=f"{session.memory.subject_name or '产品'} 解说配音",
            kind="generated_audio",
            file_path=res.audio_path,
            file_url=res.audio_url,
            duration_sec=res.duration_sec,
            metadata={
                "source": "flow_agent",
                "session_id": session.id,
                "voice_id": res.voice_id,
            },
        )
