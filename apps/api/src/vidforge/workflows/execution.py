"""非阻塞并发扇出执行引擎（控制面与推理面解耦）。

设计说明：
    将长耗时的关键帧批量生成与多镜视频生成抽象为 :class:`ExecutionEngine` 接口：
    - 当前默认实现 :class:`AsyncConcurrentEngine` 利用 ``asyncio.Semaphore`` 实现多镜并发扇出，
      同时对勾选 ``chain_from_previous`` 的连贯镜头自动按链顺序执行并抽取上一镜末帧接力，
      每完成一镜立即落库 PostgreSQL 并经 SSE 推送实时进度，彻底避免长片 HTTP 超时。
    - 未来进入高并发批量生产阶段时，可直接新增 ``TemporalExecutionEngine`` 实现本接口，
      门面层与前后台业务代码零修改。
"""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from collections import defaultdict
from pathlib import Path

from vidforge.agent.consistency import (
    BestImageSelector,
    CameraTreePlanner,
    ReferenceImageSelector,
)
from vidforge.composer.ffmpeg_composer import extract_last_frame
from vidforge.core.events import event_bus
from vidforge.core.storage import MediaStorage
from vidforge.db.repository import AssetRepository, ProjectRepository, RuntimeConfigRepository
from vidforge.db.session import AsyncSessionLocal
from vidforge.decorators.provider_decorators import build_provider_chain
from vidforge.domain.schemas import AssetItem, ShotSpec
from vidforge.providers.base import ProviderRegistry
from vidforge.providers.gemini_director import GeminiDirectorProvider
from vidforge.providers.image_base import ImageProviderRegistry, KeyframeRequest
from vidforge.strategies.base import ShotExecutionContext, StrategyRegistry


class ExecutionEngine(ABC):
    """可插拔长耗时任务执行引擎抽象（本地异步并发 / Temporal）。"""

    @abstractmethod
    def dispatch_keyframes(self, project_id: str) -> None:
        """异步触发项目下全部待生成镜头的高清关键首帧并发渲染。"""

    @abstractmethod
    def dispatch_videos(self, project_id: str) -> None:
        """异步触发项目下全部镜头的并发扇出与尾帧接力视频生成。"""


class AsyncConcurrentEngine(ExecutionEngine):
    """基于 asyncio 并发扇出与 PostgreSQL 逐镜检查点的轻量高可靠执行器。"""

    def __init__(self, max_concurrency: int = 4) -> None:
        self.max_concurrency = max(1, max_concurrency)
        self._tasks: set[asyncio.Task[None]] = set()
        self._project_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def dispatch_keyframes(self, project_id: str) -> None:
        self._spawn(self.run_keyframes(project_id))

    def dispatch_videos(self, project_id: str) -> None:
        self._spawn(self.run_videos(project_id))

    async def run_keyframes(self, project_id: str) -> None:
        """并发为所有需要关键帧的镜头生成高清首帧图，并逐张落库推送进度。"""

        storage = MediaStorage()
        async with AsyncSessionLocal() as session:
            proj_repo = ProjectRepository(session)
            asset_repo = AssetRepository(session)
            cfg_repo = RuntimeConfigRepository(session)
            project = await proj_repo.get(project_id)
            if project is None or project.storyboard is None:
                return
            assets = await asset_repo.get_by_ids(project.asset_ids)
            creds = await cfg_repo.get_raw()

        assets_by_id = {a.id: a for a in assets}
        image_provider = ImageProviderRegistry.create(
            project.image_provider_id or str(creds.get("default_image_provider_id") or "local_image"),
            storage=storage,
            credentials=creds,
        )
        camera_planner = CameraTreePlanner()
        ref_selector = ReferenceImageSelector(creds)
        best_selector = BestImageSelector(creds)
        num_candidates = 2 if bool(creds.get("enable_best_of_n_keyframes", False)) else 1
        waves, parent_map = camera_planner.execution_waves(project.storyboard.shots)
        generated_keyframes: dict[str, Path] = {}
        sem = asyncio.Semaphore(self.max_concurrency)
        started = time.perf_counter()

        async def _render_one(shot: ShotSpec) -> None:
            if shot.source_type == "code_cta":
                return
            async with sem:
                # 若存在机位父锚点且已渲染完成，自动将父锚点关键帧并入参考图队列保持空间与主体统一
                parent_id = parent_map.get(shot.id)
                candidate_assets = [
                    assets_by_id[aid]
                    for aid in (shot.reference_image_ids or list(assets_by_id.keys()))
                    if aid in assets_by_id
                ]
                sel = await ref_selector.select(
                    assets=candidate_assets,
                    prompt=shot.prompt,
                    max_refs=4,
                )
                ref_paths = list(sel.selected_paths) if sel.selected_paths else _resolve_ref_paths(shot, assets_by_id)
                if parent_id and parent_id in generated_keyframes:
                    parent_kf = generated_keyframes[parent_id]
                    if parent_kf.exists() and parent_kf not in ref_paths:
                        ref_paths.insert(0, parent_kf)

                next_ver = shot.keyframe_version + 1
                try:
                    res = await best_selector.generate_best(
                        provider=image_provider,
                        request=KeyframeRequest(
                            shot_id=shot.id,
                            prompt=sel.compiled_prompt or shot.prompt,
                            aspect_ratio=project.aspect_ratio,
                            reference_image_paths=ref_paths[:4],
                            version=next_ver,
                            title=shot.title,
                            act=shot.act,
                            num_candidates=num_candidates,
                        ),
                        num_candidates=num_candidates,
                    )
                    generated_keyframes[shot.id] = res.image_path
                    await self._update_shot_keyframe(
                        project_id,
                        shot.id,
                        status="ready",
                        version=next_ver,
                        url=res.image_url,
                        path=str(res.image_path),
                        cost=res.cost_cny,
                        error=None,
                        camera_parent_shot_id=parent_id,
                    )
                    await event_bus.publish(
                        project_id,
                        {"type": "keyframe_ready", "shot_id": shot.id, "keyframe_url": res.image_url},
                    )
                except Exception as exc:
                    await self._update_shot_keyframe(
                        project_id,
                        shot.id,
                        status="failed",
                        version=shot.keyframe_version,
                        url=shot.keyframe_url,
                        path=shot.keyframe_path,
                        cost=0.0,
                        error=str(exc),
                        camera_parent_shot_id=parent_id,
                    )

        # 按机位依赖波次执行：第 0 波并发渲染全景/根锚点，第 1 波注入父锚点并发渲染子特写
        for wave in waves:
            await asyncio.gather(*(_render_one(s) for s in wave))

        async with self._project_locks[project_id], AsyncSessionLocal() as session:
            proj_repo = ProjectRepository(session)
            latest = await proj_repo.get(project_id)
            if latest and latest.storyboard:
                latest.total_elapsed_sec = round(
                    latest.total_elapsed_sec + (time.perf_counter() - started), 1
                )
                latest.status = "keyframes_ready"
                await proj_repo.save(latest)
        await event_bus.publish(project_id, {"type": "keyframes_completed"})

    async def run_videos(self, project_id: str) -> None:
        """智能 DAG 调度：无尾帧依赖的镜头并发扇出，勾选尾帧接力的镜头按链顺次抽帧续接。"""

        storage = MediaStorage()
        async with AsyncSessionLocal() as session:
            proj_repo = ProjectRepository(session)
            asset_repo = AssetRepository(session)
            cfg_repo = RuntimeConfigRepository(session)
            project = await proj_repo.get(project_id)
            if project is None or project.storyboard is None:
                return
            assets = await asset_repo.get_by_ids(project.asset_ids)
            creds = await cfg_repo.get_raw()

        assets_by_id = {a.id: a for a in assets}
        director = GeminiDirectorProvider(creds)
        raw_provider = ProviderRegistry.create(project.provider_id, storage=storage, credentials=creds)
        provider = build_provider_chain(
            raw_provider,
            director=director,
            enable_vlm_qa=bool(creds.get("enable_vlm_qa", True)),
            max_qa_retries=int(creds.get("max_qa_retries", 1)),
            enable_ledger=True,
            enable_cache=bool(creds.get("enable_content_hash_cache", True)),
        )

        # 将镜头拆分为多条可并行执行的依赖链
        chains: list[list[ShotSpec]] = []
        for shot in project.storyboard.shots:
            if shot.chain_from_previous and chains:
                chains[-1].append(shot)
            else:
                chains.append([shot])

        sem = asyncio.Semaphore(self.max_concurrency)
        started = time.perf_counter()

        async def _run_chain(chain: list[ShotSpec]) -> None:
            prev_video_path: Path | None = None
            for shot in chain:
                if shot.status == "ready" and shot.video_path and Path(shot.video_path).exists():
                    prev_video_path = Path(shot.video_path)
                    continue

                async with sem:
                    await event_bus.publish(
                        project_id, {"type": "shot_started", "shot_id": shot.id, "index": shot.index}
                    )
                    first_frame_override: Path | None = None
                    if shot.chain_from_previous and prev_video_path and prev_video_path.exists():
                        tail_png = storage.allocate_path("frames", ".png", prefix=f"{shot.id}_chain_in")
                        first_frame_override = await extract_last_frame(prev_video_path, tail_png)

                    try:
                        strategy = StrategyRegistry.create(shot.strategy_id)
                        ctx = ShotExecutionContext(
                            shot=shot,
                            aspect_ratio=project.aspect_ratio,
                            language=project.language,
                            storage=storage,
                            provider=provider,
                            assets_by_id=assets_by_id,
                            first_frame_override=first_frame_override,
                            project_id=project_id,
                        )
                        res = await strategy.execute(ctx)
                        prev_video_path = res.video_path
                        await self._update_shot_video(
                            project_id,
                            shot.id,
                            status="ready",
                            video_url=res.video_url,
                            video_path=str(res.video_path),
                            provider_id=res.provider_id,
                            cost=res.cost_cny,
                            elapsed=res.elapsed_sec,
                            qa=res.qa,
                            error=None,
                            external_job_id=res.external_job_id or None,
                            is_draft=res.is_draft,
                            chained_keyframe_url=(
                                storage.to_public_url(first_frame_override)
                                if first_frame_override and not shot.keyframe_url
                                else None
                            ),
                            chained_keyframe_path=(
                                str(first_frame_override)
                                if first_frame_override and not shot.keyframe_path
                                else None
                            ),
                        )
                        await event_bus.publish(
                            project_id,
                            {
                                "type": "shot_ready",
                                "shot_id": shot.id,
                                "video_url": res.video_url,
                            },
                        )
                    except Exception as exc:
                        prev_video_path = None
                        await self._update_shot_video(
                            project_id,
                            shot.id,
                            status="failed",
                            video_url=shot.video_url,
                            video_path=shot.video_path,
                            provider_id=shot.provider_id,
                            cost=0.0,
                            elapsed=0.0,
                            qa=None,
                            error=str(exc),
                        )
                        await event_bus.publish(
                            project_id,
                            {"type": "shot_failed", "shot_id": shot.id, "error": str(exc)},
                        )

        await asyncio.gather(*(_run_chain(chain) for chain in chains))

        async with self._project_locks[project_id], AsyncSessionLocal() as session:
            proj_repo = ProjectRepository(session)
            latest = await proj_repo.get(project_id)
            if latest and latest.storyboard:
                latest.total_cost_cny = round(sum(s.cost_cny for s in latest.storyboard.shots), 2)
                latest.total_elapsed_sec = round(
                    latest.total_elapsed_sec + (time.perf_counter() - started), 1
                )
                latest.status = (
                    "ready" if all(s.status == "ready" for s in latest.storyboard.shots) else "failed"
                )
                await proj_repo.save(latest)
                await event_bus.publish(project_id, {"type": "shots_completed", "status": latest.status})

    async def _update_shot_keyframe(
        self,
        project_id: str,
        shot_id: str,
        *,
        status: str,
        version: int,
        url: str | None,
        path: str | None,
        cost: float,
        error: str | None,
        camera_parent_shot_id: str | None = None,
    ) -> None:
        async with self._project_locks[project_id], AsyncSessionLocal() as session:
            proj_repo = ProjectRepository(session)
            latest = await proj_repo.get(project_id)
            if latest is None or latest.storyboard is None:
                return
            shot = next((s for s in latest.storyboard.shots if s.id == shot_id), None)
            if shot is None:
                return
            shot.keyframe_status = status  # type: ignore[assignment]
            shot.keyframe_version = version
            shot.keyframe_url = url
            shot.keyframe_path = path
            if camera_parent_shot_id:
                shot.camera_parent_shot_id = camera_parent_shot_id
            shot.cost_cny = round(shot.cost_cny + cost, 2)
            shot.error_message = error
            latest.total_cost_cny = round(sum(s.cost_cny for s in latest.storyboard.shots), 2)
            await proj_repo.save(latest)

    async def _update_shot_video(
        self,
        project_id: str,
        shot_id: str,
        *,
        status: str,
        video_url: str | None,
        video_path: str | None,
        provider_id: str | None,
        cost: float,
        elapsed: float,
        qa,
        error: str | None,
        external_job_id: str | None = None,
        is_draft: bool = False,
        chained_keyframe_url: str | None = None,
        chained_keyframe_path: str | None = None,
    ) -> None:
        async with self._project_locks[project_id], AsyncSessionLocal() as session:
            proj_repo = ProjectRepository(session)
            latest = await proj_repo.get(project_id)
            if latest is None or latest.storyboard is None:
                return
            shot = next((s for s in latest.storyboard.shots if s.id == shot_id), None)
            if shot is None:
                return
            shot.status = status  # type: ignore[assignment]
            shot.video_url = video_url
            shot.video_path = video_path
            shot.provider_id = provider_id
            shot.cost_cny = round(shot.cost_cny + cost, 2)
            shot.elapsed_sec = elapsed
            shot.qa = qa
            shot.error_message = error
            if external_job_id:
                shot.external_job_id = external_job_id
            shot.is_draft = is_draft
            if chained_keyframe_url and chained_keyframe_path:
                shot.keyframe_url = chained_keyframe_url
                shot.keyframe_path = chained_keyframe_path
                shot.keyframe_status = "ready"
            latest.total_cost_cny = round(sum(s.cost_cny for s in latest.storyboard.shots), 2)
            await proj_repo.save(latest)


def _resolve_ref_paths(shot: ShotSpec, assets_by_id: dict[str, AssetItem]) -> list[Path]:
    paths: list[Path] = []
    for aid in shot.reference_image_ids:
        item = assets_by_id.get(aid)
        if item and item.kind == "product_image":
            p = Path(item.file_path)
            if p.exists():
                paths.append(p)
    if not paths:
        for item in assets_by_id.values():
            if item.kind == "product_image":
                p = Path(item.file_path)
                if p.exists():
                    paths.append(p)
    return paths[:3]


execution_engine = AsyncConcurrentEngine(max_concurrency=4)
