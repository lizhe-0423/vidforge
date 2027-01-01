"""企业开放集成接口（/api/open/v1）与 HMAC-SHA256 Webhook 异步交付服务。

定位说明：
    面向公司现有「企业知识库」与「海外 AI 获客矩阵平台」提供标准化内容生产 API：
    - 支持 ``X-VidForge-API-Key`` 常量时间密钥鉴权（未配置密钥时兼容本地开发联调）；
    - ``POST /api/open/v1/jobs/video`` 接收产品素材、知识库卖点与目标母版，在后台全自动执行
      分镜 -> 关键帧（机位依赖树）-> 多镜视频 -> 合成与矩阵去重变体 -> HMAC-SHA256 签名 Webhook 回调；
    - ``POST /api/open/v1/jobs/images`` 与 ``POST /api/open/v1/jobs/carousel`` 同步返回商业主图与多页图文包。
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import uuid
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Path

from vidforge.api.routes import FacadeDep
from vidforge.core.storage import MediaStorage
from vidforge.db.repository import OpenApiJobRepository
from vidforge.db.session import AsyncSessionLocal
from vidforge.domain.schemas import (
    ComposeProjectRequest,
    CreateProjectRequest,
    GenerateCarouselRequest,
    GenerateStudioImagesRequest,
    OpenApiJobRecord,
    OpenCapabilitiesResponse,
    OpenCarouselJobRequest,
    OpenImageJobRequest,
    OpenVideoJobRequest,
)
from vidforge.facade.video_forge import VideoForgeFacade
from vidforge.workflows.execution import execution_engine

open_router = APIRouter(prefix="/api/open/v1", tags=["企业开放接口"])

_background_open_tasks: set[asyncio.Task[None]] = set()


def sign_webhook_payload(secret: str, payload_bytes: bytes) -> str:
    """生成 HMAC-SHA256 Webhook 请求签名，供下游矩阵平台校验回调真实性。"""

    mac = hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return f"sha256={mac}"


async def deliver_signed_webhook(
    *,
    webhook_url: str,
    webhook_secret: str,
    event_name: str,
    payload: dict[str, Any],
    max_attempts: int = 3,
) -> tuple[bool, int, int | None]:
    """带指数退避重试的签名 Webhook 投递器。"""

    if not webhook_url.strip():
        return False, 0, None

    body_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "X-VidForge-Event": event_name,
    }
    if webhook_secret.strip():
        headers["X-VidForge-Signature"] = sign_webhook_payload(webhook_secret.strip(), body_bytes)

    last_code: int | None = None
    async with httpx.AsyncClient(timeout=15.0) as client:
        for attempt in range(1, max_attempts + 1):
            if attempt > 1:
                await asyncio.sleep(2 ** (attempt - 1))
            try:
                resp = await client.post(webhook_url, content=body_bytes, headers=headers)
                last_code = resp.status_code
                if 200 <= resp.status_code < 300:
                    return True, attempt, last_code
            except (httpx.TimeoutException, httpx.TransportError):
                last_code = None
    return False, max_attempts, last_code


async def verify_open_api_key(
    facade: FacadeDep,
    x_vidforge_api_key: Annotated[str | None, Header(alias="X-VidForge-API-Key")] = None,
) -> None:
    """按后台配置校验开放接口密钥（未在后台配置 open_api_key 时放行本地联调）。"""

    raw_cfg = await facade.config_repo.get_raw()
    expected = str(raw_cfg.get("open_api_key") or "").strip()
    if not expected:
        return
    provided = (x_vidforge_api_key or "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="开放接口鉴权失败：无效的 X-VidForge-API-Key")


OpenAuthDep = Annotated[None, Depends(verify_open_api_key)]


async def _run_open_video_pipeline(job_id: str, req: OpenVideoJobRequest) -> None:
    """后台端到端执行开放接口视频任务，并在完成后自动推送签名 Webhook 回调。"""

    try:
        async with AsyncSessionLocal() as session:
            facade = VideoForgeFacade(session=session, storage=MediaStorage())
            repo = OpenApiJobRepository(session)
            cfg = await facade.get_runtime_config()

            enriched_brief = req.brief.strip()
            if req.knowledge_points:
                points = "；".join(p.strip() for p in req.knowledge_points if p.strip())
                enriched_brief = f"{enriched_brief}\n核心卖点与规格：{points}"

            project = await facade.create_and_plan_project(
                CreateProjectRequest(
                    title=req.title,
                    brief=enriched_brief,
                    template_id=req.template_id,
                    provider_id=req.provider_id or cfg.default_provider_id,
                    image_provider_id=req.image_provider_id or cfg.default_image_provider_id,
                    aspect_ratio=req.aspect_ratio,
                    language=req.language,
                    target_duration_sec=req.target_duration_sec,
                    variant_count=req.variant_count,
                    asset_ids=req.asset_ids,
                    auto_generate=False,
                )
            )
            await repo.update_status(job_id, status="running", project_id=project.id)

        # 依次执行：机位树关键帧 -> 并发扇出视频 -> 确定性合成与矩阵去重变体
        await execution_engine.run_keyframes(project.id)
        await execution_engine.run_videos(project.id)

        async with AsyncSessionLocal() as session:
            facade = VideoForgeFacade(session=session, storage=MediaStorage())
            repo = OpenApiJobRepository(session)
            composed = await facade.compose_project(
                project.id,
                ComposeProjectRequest(
                    variant_count=req.variant_count,
                    burn_subtitles=True,
                    subtitle_style=req.subtitle_style,
                    hud_theme=req.hud_theme,
                ),
            )
            result_bundle: dict[str, Any] = {
                "project_id": composed.id,
                "title": composed.title,
                "status": composed.status,
                "total_cost_cny": composed.total_cost_cny,
                "total_elapsed_sec": composed.total_elapsed_sec,
                "master_video_url": composed.compose_result.master_video_url if composed.compose_result else "",
                "duration_sec": composed.compose_result.duration_sec if composed.compose_result else 0.0,
                "variants": (
                    [v.model_dump(mode="json") for v in composed.compose_result.variants]
                    if composed.compose_result
                    else []
                ),
                "export_manifest": composed.compose_result.export_manifest if composed.compose_result else {},
            }
            record, secret = await repo.get_with_secret(job_id)
            webhook_url = record.webhook_url if record else ""
            if webhook_url:
                ok, attempts, code = await deliver_signed_webhook(
                    webhook_url=webhook_url,
                    webhook_secret=secret,
                    event_name="video.job.completed",
                    payload={"job_id": job_id, "status": "completed", "result": result_bundle},
                )
                await repo.update_status(
                    job_id,
                    status="completed",
                    result_json=result_bundle,
                    webhook_status="delivered" if ok else "failed",
                    webhook_attempts=attempts,
                    webhook_last_status_code=code,
                )
            else:
                await repo.update_status(job_id, status="completed", result_json=result_bundle)
    except Exception as exc:
        async with AsyncSessionLocal() as session:
            repo = OpenApiJobRepository(session)
            record, secret = await repo.get_with_secret(job_id)
            webhook_url = record.webhook_url if record else ""
            wh_status = "none"
            attempts = 0
            code: int | None = None
            if webhook_url:
                ok, attempts, code = await deliver_signed_webhook(
                    webhook_url=webhook_url,
                    webhook_secret=secret,
                    event_name="video.job.failed",
                    payload={"job_id": job_id, "status": "failed", "error": str(exc)},
                )
                wh_status = "delivered" if ok else "failed"
            await repo.update_status(
                job_id,
                status="failed",
                error_message=str(exc),
                webhook_status=wh_status,
                webhook_attempts=attempts,
                webhook_last_status_code=code,
            )


@open_router.get(
    "/capabilities",
    response_model=OpenCapabilitiesResponse,
    summary="发现可用模板与模型能力",
)
async def get_open_capabilities(
    facade: FacadeDep,
    _auth: OpenAuthDep,
) -> OpenCapabilitiesResponse:
    """供外部智能体、企业知识库与获客矩阵自动发现本平台已上架能力。"""

    comfy_status = await facade.get_comfyui_status()
    return OpenCapabilitiesResponse(
        templates=await facade.list_templates(include_disabled=False),
        video_providers=await facade.list_providers(include_disabled=False),
        image_providers=await facade.list_image_providers(include_disabled=False),
        voices=await facade.list_voices(),
        comfyui_available=comfy_status.reachable,
    )


@open_router.post(
    "/jobs/video",
    response_model=OpenApiJobRecord,
    summary="异步提交全自动视频与矩阵变体任务",
)
async def submit_open_video_job(
    req: OpenVideoJobRequest,
    facade: FacadeDep,
    _auth: OpenAuthDep,
) -> OpenApiJobRecord:
    """提交异步成片任务，立即返回 job_id 并在完成后推送 HMAC-SHA256 签名 Webhook。"""

    job_id = f"opn_{uuid.uuid4().hex[:12]}"
    repo = OpenApiJobRepository(facade.session)
    record = await repo.create(
        job_id=job_id,
        job_type="video",
        status="queued",
        webhook_url=req.webhook_url.strip(),
        webhook_secret=req.webhook_secret.strip(),
        request_json=req.model_dump(mode="json", exclude={"webhook_secret"}),
    )
    task = asyncio.create_task(_run_open_video_pipeline(job_id, req))
    _background_open_tasks.add(task)
    task.add_done_callback(_background_open_tasks.discard)
    return record


@open_router.post(
    "/jobs/images",
    response_model=OpenApiJobRecord,
    summary="同步生成商业图片资产包",
)
async def submit_open_image_job(
    req: OpenImageJobRequest,
    facade: FacadeDep,
    _auth: OpenAuthDep,
) -> OpenApiJobRecord:
    """通过开放接口批量出图（支持透明底与双候选 VLM 选优）。"""

    job_id = f"opn_{uuid.uuid4().hex[:12]}"
    cfg = await facade.get_runtime_config()
    batch = await facade.generate_studio_images(
        GenerateStudioImagesRequest(
            prompt=req.prompt,
            style_preset=req.style_preset,
            image_provider_id=req.image_provider_id or cfg.default_image_provider_id,
            aspect_ratio=req.aspect_ratio,
            count=req.count,
            reference_asset_ids=req.reference_asset_ids,
            project_group=req.project_group,
        ),
        transparent_background=req.transparent_background,
        best_of_n=req.best_of_n,
    )
    repo = OpenApiJobRepository(facade.session)
    return await repo.create(
        job_id=job_id,
        job_type="images",
        status="completed",
        request_json=req.model_dump(mode="json"),
        result_json=batch.model_dump(mode="json"),
    )


@open_router.post(
    "/jobs/carousel",
    response_model=OpenApiJobRecord,
    summary="同步生成多页社媒轮播图文包",
)
async def submit_open_carousel_job(
    req: OpenCarouselJobRequest,
    facade: FacadeDep,
    _auth: OpenAuthDep,
) -> OpenApiJobRecord:
    """通过开放接口一键产出多页图文与社媒发布文案。"""

    job_id = f"opn_{uuid.uuid4().hex[:12]}"
    cfg = await facade.get_runtime_config()
    deck = await facade.generate_carousel(
        GenerateCarouselRequest(
            topic=req.topic,
            template_id=req.template_id,
            page_count=req.page_count,
            aspect_ratio=req.aspect_ratio,
            language=req.language,
            image_provider_id=req.image_provider_id or cfg.default_image_provider_id,
            reference_asset_ids=req.reference_asset_ids,
            project_group=req.project_group,
            overlay_text=req.overlay_text,
        )
    )
    repo = OpenApiJobRepository(facade.session)
    return await repo.create(
        job_id=job_id,
        job_type="carousel",
        status="completed",
        request_json=req.model_dump(mode="json"),
        result_json=deck.model_dump(mode="json"),
    )


@open_router.get(
    "/jobs",
    response_model=list[OpenApiJobRecord],
    summary="查询近期开放接口任务列表",
)
async def list_open_jobs(
    facade: FacadeDep,
    _auth: OpenAuthDep,
) -> list[OpenApiJobRecord]:
    repo = OpenApiJobRepository(facade.session)
    return await repo.list_recent(limit=50)


@open_router.get(
    "/jobs/{job_id}",
    response_model=OpenApiJobRecord,
    summary="查询开放接口任务状态与成片交付包",
)
async def get_open_job(
    job_id: Annotated[str, Path(description="开放接口任务唯一标识")],
    facade: FacadeDep,
    _auth: OpenAuthDep,
) -> OpenApiJobRecord:
    repo = OpenApiJobRepository(facade.session)
    found = await repo.get(job_id)
    if found is None:
        raise HTTPException(status_code=404, detail="开放接口任务不存在")
    return found
