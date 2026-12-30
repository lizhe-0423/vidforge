from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings

from vidforge.core.config import get_settings
from vidforge.db.session import AsyncSessionLocal
from vidforge.domain.schemas import ComposeProjectRequest
from vidforge.facade.video_forge import VideoForgeFacade


async def job_generate_project(ctx: dict[str, Any], project_id: str) -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        facade = VideoForgeFacade(session)
        project = await facade.trigger_all_shots_generation(project_id, background=False)
        return {"project_id": project.id, "status": project.status}


async def job_compose_project(
    ctx: dict[str, Any],
    project_id: str,
    variant_count: int | None = None,
) -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        facade = VideoForgeFacade(session)
        project = await facade.compose_project(
            project_id,
            ComposeProjectRequest(variant_count=variant_count),
        )
        return {"project_id": project.id, "status": project.status}


class WorkerSettings:
    functions = [job_generate_project, job_compose_project]
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 8
    job_timeout = 600
