"""模型引擎装饰器增强链。

执行顺序（从外到内）：
    ``CostTrackingDecorator`` -> ``VlmQaDecorator`` -> ``RetryDecorator`` -> 具体 ``VideoProvider``。
新增横切能力（例如内容安全审查、结果缓存）时，只需继承 :class:`VideoProviderDecorator`
并在 :func:`build_provider_chain` 中按需装配。
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

from vidforge.providers.base import (
    DirectorProvider,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)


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
        self.price_per_sec_cny = wrapped.price_per_sec_cny

    def is_configured(self) -> bool:
        return self._wrapped.is_configured()


class RetryDecorator(VideoProviderDecorator):
    """Retries transient provider errors with exponential backoff."""

    def __init__(self, wrapped: VideoProvider, max_attempts: int = 2) -> None:
        super().__init__(wrapped)
        self.max_attempts = max(1, max_attempts)

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        last_error: Exception | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                return await self._wrapped.generate(request)
            except Exception as exc:
                last_error = exc
                if attempt < self.max_attempts:
                    await asyncio.sleep(1.5 * attempt)
        assert last_error is not None
        raise last_error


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
) -> VideoProvider:
    """Compose standard provider middleware: CostTracking -> VlmQa -> Retry -> Provider."""

    chained: VideoProvider = RetryDecorator(provider, max_attempts=2)
    if enable_vlm_qa:
        chained = VlmQaDecorator(chained, director=director, max_qa_retries=max_qa_retries)
    chained = CostTrackingDecorator(chained)
    return chained
