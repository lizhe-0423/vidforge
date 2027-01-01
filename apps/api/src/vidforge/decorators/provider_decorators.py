"""模型引擎装饰器增强链：账本防重提、内容指纹缓存、自动质检与耗时计量。

执行顺序（从外到内）：
    ``CostTrackingDecorator`` -> ``BillableLedgerAndCacheDecorator`` -> ``VlmQaDecorator``
    -> ``RetryDecorator`` -> 具体 ``VideoProvider``。

计费安全铁律：
    1. ``RetryDecorator`` 绝不重试 :class:`BillableSubmitAmbiguousError` 与 :class:`ProviderJobRejectedError`；
    2. ``BillableLedgerAndCacheDecorator`` 借鉴 ComfyUI 祖先签名缓存与 ViMax 任务账本：
       - 先基于输入参数与参考文件 SHA-256 计算内容指纹，命中已完成记录时零成本直出；
       - 未命中时在 ``POST`` 返回 ``external_job_id`` 后立刻落库 ``provider_jobs`` 表，支持崩溃或超时后的零重复扣费断点续查。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vidforge.domain.schemas import ProviderJobRecord
from vidforge.providers.base import (
    BillableSubmitAmbiguousError,
    DirectorProvider,
    ProviderJobRejectedError,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)


def _file_sha256(path: Path | None) -> str:
    if path is None or not path.exists():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()[:16]


def compute_video_input_hash(provider_id: str, request: VideoGenerationRequest) -> str:
    """计算单镜视频生成的确定性内容指纹（借鉴 ComfyUI DAG 节点签名缓存思想）。"""

    payload: dict[str, Any] = {
        "provider_id": provider_id,
        "prompt": request.prompt.strip(),
        "duration_sec": round(request.duration_sec, 1),
        "aspect_ratio": request.aspect_ratio,
        "resolution": request.resolution,
        "draft_mode": request.draft_mode,
        "draft_task_id": request.draft_task_id or "",
        "first_frame": _file_sha256(request.first_frame_path),
        "last_frame": _file_sha256(request.last_frame_path),
        "refs": [_file_sha256(p) for p in request.reference_image_paths],
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class VideoProviderDecorator(VideoProvider):
    """Base Decorator wrapping any VideoProvider transparently."""

    def __init__(self, wrapped: VideoProvider) -> None:
        super().__init__(storage=wrapped.storage, credentials=wrapped.credentials)
        self._wrapped = wrapped
        self.provider_id = wrapped.provider_id
        self.display_name = wrapped.display_name
        self.vendor = wrapped.vendor
        self.tagline = wrapped.tagline
        self.badge = wrapped.badge
        self.supports_reference_images = wrapped.supports_reference_images
        self.supports_first_last_frame = wrapped.supports_first_last_frame
        self.supports_native_audio = wrapped.supports_native_audio
        self.supports_draft_to_final = wrapped.supports_draft_to_final
        self.supports_resume = wrapped.supports_resume
        self.price_per_sec_cny = wrapped.price_per_sec_cny

    def is_configured(self) -> bool:
        return self._wrapped.is_configured()


class RetryDecorator(VideoProviderDecorator):
    """安全重试装饰器：仅重试确定未计费的瞬态错误，严禁对可疑计费 POST 或 4xx 拒绝盲重提。"""

    def __init__(self, wrapped: VideoProvider, max_attempts: int = 2) -> None:
        super().__init__(wrapped)
        self.max_attempts = max(1, max_attempts)

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        last_error: Exception | None = None
        # 云端付费视频引擎禁止盲目重试整个 POST 创建流程，防止重复扣费
        effective_attempts = 1 if self._wrapped.price_per_sec_cny > 0 else self.max_attempts
        for attempt in range(1, effective_attempts + 1):
            try:
                return await self._wrapped.generate(request)
            except (BillableSubmitAmbiguousError, ProviderJobRejectedError):
                raise
            except Exception as exc:
                last_error = exc
                if attempt < effective_attempts:
                    await asyncio.sleep(1.5 * attempt)
        assert last_error is not None
        raise last_error


class BillableLedgerAndCacheDecorator(VideoProviderDecorator):
    """任务账本与内容指纹缓存装饰器：先查指纹缓存，未命中则落库 external_job_id 防重提。"""

    def __init__(
        self,
        wrapped: VideoProvider,
        *,
        enable_cache: bool = True,
        enable_db_ledger: bool = True,
    ) -> None:
        super().__init__(wrapped)
        self.enable_cache = enable_cache
        self.enable_db_ledger = enable_db_ledger

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        input_hash = compute_video_input_hash(self.provider_id, request)

        if self.enable_cache and self.enable_db_ledger and request.version <= 1 and not request.draft_task_id:
            cached = await self._lookup_cache(input_hash)
            if cached is not None:
                return cached

        ledger_id = f"pjb_{uuid.uuid4().hex[:12]}"
        persisted_external_id = ""
        if self.enable_db_ledger:
            await self._create_ledger_row(ledger_id, request, input_hash)

        orig_on_submit = request.on_submit

        async def _chained_on_submit(ext_id: str) -> None:
            nonlocal persisted_external_id
            persisted_external_id = ext_id
            if self.enable_db_ledger:
                await self._mark_submitted(ledger_id, ext_id)
            if orig_on_submit is not None:
                await orig_on_submit(ext_id)

        request.on_submit = _chained_on_submit
        try:
            result = await self._wrapped.generate(request)
            if self.enable_db_ledger:
                await self._mark_completed(ledger_id, result)
            return result
        except BillableSubmitAmbiguousError as exc:
            if self.enable_db_ledger:
                await self._mark_error(ledger_id, status="ambiguous", error_message=str(exc))
            raise
        except ProviderJobRejectedError as exc:
            if self.enable_db_ledger:
                await self._mark_error(ledger_id, status="failed", error_message=str(exc))
            raise
        except Exception as exc:
            if self.enable_db_ledger:
                next_status = "suspended" if persisted_external_id else "failed"
                await self._mark_error(ledger_id, status=next_status, error_message=str(exc))
            raise
        finally:
            request.on_submit = orig_on_submit

    async def _lookup_cache(self, input_hash: str) -> VideoGenerationResult | None:
        try:
            from vidforge.db.repository import ProviderJobRepository
            from vidforge.db.session import AsyncSessionLocal

            async with AsyncSessionLocal() as session:
                repo = ProviderJobRepository(session)
                found = await repo.find_cached_completed(input_hash)
                if found and found.output_path and Path(found.output_path).exists():
                    return VideoGenerationResult(
                        video_path=Path(found.output_path),
                        video_url=found.output_url,
                        provider_id=found.provider_id,
                        duration_sec=found.duration_sec,
                        cost_cny=0.0,
                        external_job_id=found.external_job_id,
                        is_draft=found.is_draft,
                        cache_hit=True,
                    )
        except Exception:
            return None
        return None

    async def _create_ledger_row(
        self,
        ledger_id: str,
        request: VideoGenerationRequest,
        input_hash: str,
    ) -> None:
        try:
            from vidforge.db.repository import ProviderJobRepository
            from vidforge.db.session import AsyncSessionLocal

            now = datetime.now(UTC)
            record = ProviderJobRecord(
                id=ledger_id,
                project_id=request.project_id,
                shot_id=request.shot_id,
                provider_id=self.provider_id,
                kind="video",
                external_job_id="",
                status="submitting",
                input_hash=input_hash,
                duration_sec=request.duration_sec,
                is_draft=request.draft_mode,
                request_snapshot={
                    "shot_id": request.shot_id,
                    "prompt": request.prompt[:500],
                    "duration_sec": request.duration_sec,
                    "aspect_ratio": request.aspect_ratio,
                    "resolution": request.resolution,
                    "draft_mode": request.draft_mode,
                    "draft_task_id": request.draft_task_id or "",
                },
                created_at=now,
                updated_at=now,
            )
            async with AsyncSessionLocal() as session:
                await ProviderJobRepository(session).create(record)
        except Exception:
            return

    async def _mark_submitted(self, ledger_id: str, external_job_id: str) -> None:
        try:
            from vidforge.db.repository import ProviderJobRepository
            from vidforge.db.session import AsyncSessionLocal

            async with AsyncSessionLocal() as session:
                await ProviderJobRepository(session).mark_submitted(ledger_id, external_job_id)
        except Exception:
            return

    async def _mark_completed(self, ledger_id: str, result: VideoGenerationResult) -> None:
        try:
            from vidforge.db.repository import ProviderJobRepository
            from vidforge.db.session import AsyncSessionLocal

            async with AsyncSessionLocal() as session:
                await ProviderJobRepository(session).mark_completed(
                    ledger_id,
                    external_job_id=result.external_job_id,
                    output_url=result.video_url,
                    output_path=str(result.video_path),
                    duration_sec=result.duration_sec,
                    cost_cny=result.cost_cny,
                    is_draft=result.is_draft,
                )
        except Exception:
            return

    async def _mark_error(self, ledger_id: str, *, status: str, error_message: str) -> None:
        try:
            from vidforge.db.repository import ProviderJobRepository
            from vidforge.db.session import AsyncSessionLocal

            async with AsyncSessionLocal() as session:
                await ProviderJobRepository(session).mark_terminal_error(
                    ledger_id,
                    status=status,
                    error_message=error_message,
                )
        except Exception:
            return


class VlmQaDecorator(VideoProviderDecorator):
    """Samples keyframes via FFmpeg and enforces VLM quality gate with auto-retry."""

    def __init__(
        self,
        wrapped: VideoProvider,
        director: DirectorProvider,
        max_qa_retries: int = 1,
    ) -> None:
        super().__init__(wrapped)
        self.director = director
        self.max_qa_retries = max(0, max_qa_retries)

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        result = await self._wrapped.generate(request)
        if result.cache_hit:
            return result
        for attempt in range(self.max_qa_retries + 1):
            frames = await self._extract_keyframes(result.video_path, request.shot_id)
            qa = await self.director.evaluate_shot_frames(frames, request.prompt)
            result.qa = qa
            if qa.passed or attempt >= self.max_qa_retries:
                break
            request.version += 1
            result = await self._wrapped.generate(request)
        return result

    async def _extract_keyframes(self, video_path: Path, shot_id: str) -> list[Path]:
        if not video_path.exists():
            return []
        frame_out = self.storage.allocate_path("frames", ".jpg", prefix=shot_id)
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            "00:00:01.0",
            "-i",
            str(video_path),
            "-vframes",
            "1",
            "-q:v",
            "4",
            str(frame_out),
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await proc.communicate()
        return [frame_out] if frame_out.exists() else []


class CostTrackingDecorator(VideoProviderDecorator):
    """Measures end-to-end wall-clock latency and normalizes cost metrics."""

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        started = time.perf_counter()
        result = await self._wrapped.generate(request)
        result.elapsed_sec = round(time.perf_counter() - started, 2)
        return result


def build_provider_chain(
    provider: VideoProvider,
    director: DirectorProvider,
    *,
    enable_vlm_qa: bool = True,
    max_qa_retries: int = 1,
    enable_ledger: bool = True,
    enable_cache: bool = True,
) -> VideoProvider:
    """Compose standard provider middleware: CostTracking -> Ledger/Cache -> VlmQa -> Retry -> Provider."""

    chained: VideoProvider = RetryDecorator(provider, max_attempts=2)
    if enable_vlm_qa:
        chained = VlmQaDecorator(chained, director=director, max_qa_retries=max_qa_retries)
    if enable_ledger:
        chained = BillableLedgerAndCacheDecorator(
            chained,
            enable_cache=enable_cache,
            enable_db_ledger=True,
        )
    chained = CostTrackingDecorator(chained)
    return chained
