"""基于 LangGraph 的有状态视频分镜编排工作流。

当前节点拓扑：
    ``START`` -> ``plan_shots``（按母版骨架规划或复用分镜）-> ``generate_shots``（逐镜或定向单镜执行生成）-> ``END``。
各节点在关键阶段通过 :data:`vidforge.core.events.event_bus` 向前端实时广播进度事件。
"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from vidforge.core.events import event_bus
from vidforge.core.storage import MediaStorage
from vidforge.decorators.provider_decorators import build_provider_chain
from vidforge.domain.schemas import AssetItem, Storyboard, VideoProject, ViralRecipe
from vidforge.providers.base import ProviderRegistry
from vidforge.providers.gemini_director import GeminiDirectorProvider
from vidforge.strategies.base import ShotExecutionContext, StrategyRegistry
from vidforge.templates.base import TemplateRegistry


class ProductionGraphState(TypedDict, total=False):
    project: VideoProject
    assets: list[AssetItem]
    recipe: ViralRecipe | None
    credentials: dict[str, Any]
    target_shot_id: str | None
    storyboard: Storyboard
    stage_notes: list[str]


def build_production_graph(storage: MediaStorage):
    """Compile LangGraph StateGraph for planning and generating constrained video shots."""

    async def plan_node(state: ProductionGraphState) -> ProductionGraphState:
        project = state.get("project")
        if project is None:
            raise RuntimeError("Project missing in production workflow state")
        if project.storyboard is not None:
            return {"storyboard": project.storyboard, "stage_notes": ["使用现有分镜蓝图"]}

        template = TemplateRegistry.create(project.template_id)
        skeleton = template.build_storyboard(
            brief=project.brief,
            aspect_ratio=project.aspect_ratio,
            language=project.language,
            assets=state.get("assets", []),
            recipe=state.get("recipe"),
        )
        director = GeminiDirectorProvider(state.get("credentials", {}))
        refined = await director.refine_storyboard(
            brief=project.brief,
            base_storyboard=skeleton,
            recipe=state.get("recipe"),
        )
        await event_bus.publish(
            project.id,
            {"type": "planned", "shot_count": len(refined.shots)},
        )
        return {"storyboard": refined, "stage_notes": ["分镜蓝图已锁定"]}

    async def generate_shots_node(state: ProductionGraphState) -> ProductionGraphState:
        project = state.get("project")
        storyboard = state.get("storyboard")
        if project is None or storyboard is None:
            raise RuntimeError("Project or storyboard missing in production workflow state")
        credentials = state.get("credentials", {})
        target_shot_id = state.get("target_shot_id")
        assets_by_id = {asset.id: asset for asset in state.get("assets", [])}

        director = GeminiDirectorProvider(credentials)
        raw_provider = ProviderRegistry.create(
            project.provider_id,
            storage=storage,
            credentials=credentials,
        )
        provider = build_provider_chain(
            raw_provider,
            director=director,
            enable_vlm_qa=bool(credentials.get("enable_vlm_qa", True)),
            max_qa_retries=int(credentials.get("max_qa_retries", 1)),
        )

        for shot in storyboard.shots:
            if target_shot_id and shot.id != target_shot_id:
                continue
            if not target_shot_id and shot.status == "ready" and shot.video_path:
                continue

            shot.status = "generating"
            shot.error_message = None
            await event_bus.publish(
                project.id,
                {"type": "shot_started", "shot_id": shot.id, "index": shot.index},
            )
            try:
                strategy = StrategyRegistry.create(shot.strategy_id)
                ctx = ShotExecutionContext(
                    shot=shot,
                    aspect_ratio=storyboard.aspect_ratio,
                    language=storyboard.language,
                    storage=storage,
                    provider=provider,
                    assets_by_id=assets_by_id,
                )
                result = await strategy.execute(ctx)
                shot.video_path = str(result.video_path)
                shot.video_url = result.video_url
                shot.provider_id = result.provider_id
                shot.cost_cny = round(shot.cost_cny + result.cost_cny, 2)
                shot.elapsed_sec = result.elapsed_sec
                shot.qa = result.qa
                shot.status = "ready"
                await event_bus.publish(
                    project.id,
                    {
                        "type": "shot_ready",
                        "shot_id": shot.id,
                        "video_url": shot.video_url,
                        "cost_cny": shot.cost_cny,
                    },
                )
            except Exception as exc:
                shot.status = "failed"
                shot.error_message = str(exc)
                await event_bus.publish(
                    project.id,
                    {"type": "shot_failed", "shot_id": shot.id, "error": str(exc)},
                )

        return {"storyboard": storyboard, "stage_notes": ["分镜片段处理完成"]}

    graph = StateGraph(ProductionGraphState)
    graph.add_node("plan_shots", plan_node)
    graph.add_node("generate_shots", generate_shots_node)
    graph.add_edge(START, "plan_shots")
    graph.add_edge("plan_shots", "generate_shots")
    graph.add_edge("generate_shots", END)
    return graph.compile()
