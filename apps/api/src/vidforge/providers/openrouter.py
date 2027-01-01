"""OpenRouter 统一图像与视频路由网关（一把 API Key 聚合全球主力模型）。

设计说明（直接对齐 ViMax OpenRouter 生产契约）：
    - 只需配置一把 ``openrouter_api_key``，即可统一调用：
      图像模型：``google/gemini-nano-banana-3``、``openai/gpt-image-2``；
      视频模型：``google/gemini-omni-1.2-flash``、``google/veo-3.1-lite``、
      ``bytedance/seedance-2.0-fast``、``minimax/hailuo-3-max``、``alibaba/happywan``。
    - 视频端严格遵循防重复扣费铁律：POST ``/api/v1/videos`` 超时不重提，收到 ``job_id`` 后
      立刻回调 ``on_submit(job_id)`` 落库，仅对状态轮询与视频下载执行指数退避重试，支持断点续查。
"""

from __future__ import annotations

import asyncio
import base64
import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx

from vidforge.providers.base import (
    BillableSubmitAmbiguousError,
    ProviderJobRejectedError,
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)
from vidforge.providers.image_base import (
    ImageProvider,
    ImageProviderRegistry,
    KeyframeRequest,
    KeyframeResult,
    ensure_image_orientation,
)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
RETRYABLE_READ_STATUSES = {408, 409, 425, 429, 500, 502, 503, 504}


def _file_to_data_url(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _openrouter_headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": "vidforge",
    }


def _extract_image_from_chat_response(payload: dict[str, Any]) -> tuple[bytes | None, str | None]:
    """解析 OpenRouter Chat Completions 图像模态返回（兼容 images 数组与 content 列表）。"""

    choices = payload.get("choices") or []
    if not choices:
        return None, None
    message = choices[0].get("message") or {}

    for img in message.get("images") or []:
        if not isinstance(img, dict):
            continue
        url = (img.get("image_url") or {}).get("url") or img.get("url")
        if isinstance(url, str) and url:
            if url.startswith("data:") and "," in url:
                return base64.b64decode(url.split(",", 1)[1]), None
            return None, url

    content = message.get("content")
    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            if part.get("type") in ("image_url", "output_image", "image"):
                url = (part.get("image_url") or {}).get("url") or part.get("url")
                if isinstance(url, str) and url:
                    if url.startswith("data:") and "," in url:
                        return base64.b64decode(url.split(",", 1)[1]), None
                    return None, url
    return None, None


class _BaseOpenRouterImageProvider(ImageProvider):
    """通过 OpenRouter 统一调用旗舰图像模型的基类，内置画幅方向守卫。"""

    vendor = "OpenRouter"
    openrouter_model: str = "google/gemini-nano-banana-3"
    max_reference_images: int = 10

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("openrouter_api_key") or "").strip())

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        api_key = str(self.credentials.get("openrouter_api_key") or "").strip()
        if not api_key:
            raise RuntimeError("请先在后台模型配置填写 OpenRouter 统一密钥")

        content_parts: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    f"Generate a crisp {request.aspect_ratio} commercial image. "
                    f"Strictly preserve subject details from reference images. "
                    f"Zero overlaid watermark. Scene: {request.prompt}"
                ),
            }
        ]
        for ref_path in request.reference_image_paths[: self.max_reference_images]:
            if ref_path.exists():
                content_parts.append(
                    {"type": "image_url", "image_url": {"url": _file_to_data_url(ref_path)}}
                )

        payload: dict[str, Any] = {
            "model": self.openrouter_model,
            "modalities": ["image", "text"],
            "messages": [{"role": "user", "content": content_parts}],
            "image_config": {"aspect_ratio": request.aspect_ratio},
        }
        headers = _openrouter_headers(api_key)
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{OPENROUTER_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            raw_bytes, url = _extract_image_from_chat_response(resp.json())
            out_path = self.storage.allocate_path(
                "frames", ".png", prefix=f"{request.shot_id}_{self.provider_id}_v{request.version}"
            )
            if raw_bytes is not None:
                out_path.write_bytes(raw_bytes)
            elif url:
                dl = await client.get(url, follow_redirects=True)
                dl.raise_for_status()
                out_path.write_bytes(dl.content)
            else:
                raise RuntimeError(f"{self.display_name} 未返回可用图像结果")

        adjusted = False
        if request.enforce_orientation:
            adjusted = not ensure_image_orientation(out_path, request.aspect_ratio)
        return KeyframeResult(
            image_path=out_path,
            image_url=self.storage.to_public_url(out_path),
            provider_id=self.provider_id,
            cost_cny=self.price_per_image_cny,
            orientation_adjusted=adjusted,
        )


@ImageProviderRegistry.register
class OpenRouterNanoBanana3Provider(_BaseOpenRouterImageProvider):
    provider_id = "openrouter_nano_banana_3"
    openrouter_model = "google/gemini-nano-banana-3"
    display_name = "Nano Banana 3 聚合"
    tagline = "通过 OpenRouter 一把密钥直连 Nano Banana 3"
    badge = "统一网关"
    max_reference_images = 14
    price_per_image_cny = 0.35


@ImageProviderRegistry.register
class OpenRouterGptImage2Provider(_BaseOpenRouterImageProvider):
    provider_id = "openrouter_gpt_image_2"
    openrouter_model = "openai/gpt-image-2"
    display_name = "GPT Image 2 聚合"
    tagline = "出海信息图与英文图文排版高保真出图"
    badge = "图文强"
    max_reference_images = 8
    price_per_image_cny = 0.42


class _BaseOpenRouterVideoProvider(VideoProvider):
    """通过 OpenRouter ``/api/v1/videos`` 统一接入多厂商视频模型的防重提基类。"""

    vendor = "OpenRouter"
    openrouter_model: str = "google/veo-3.1-lite"
    allowed_durations: tuple[int, ...] = (4, 6, 8)
    allowed_ratios: tuple[str, ...] = ("16:9", "9:16")
    default_resolution: str = "720p"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    supports_resume = True

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("openrouter_api_key") or "").strip())

    def _normalize_duration(self, duration_sec: float) -> int:
        target = int(round(duration_sec))
        return min(self.allowed_durations, key=lambda d: abs(d - target))

    def build_payload(self, request: VideoGenerationRequest) -> tuple[dict[str, Any], int]:
        duration_int = self._normalize_duration(request.duration_sec)
        ratio = request.aspect_ratio if request.aspect_ratio in self.allowed_ratios else self.allowed_ratios[0]
        payload: dict[str, Any] = {
            "model": self.openrouter_model,
            "prompt": request.prompt,
            "aspect_ratio": ratio,
            "duration": duration_int,
            "resolution": request.resolution or self.default_resolution,
            "generate_audio": self.supports_native_audio,
        }

        frame_images: list[dict[str, Any]] = []
        if request.first_frame_path and request.first_frame_path.exists():
            frame_images.append(
                {
                    "type": "image_url",
                    "image_url": {"url": _file_to_data_url(request.first_frame_path)},
                    "frame_type": "first_frame",
                }
            )
        if (
            request.last_frame_path
            and request.last_frame_path.exists()
            and request.last_frame_path != request.first_frame_path
        ):
            frame_images.append(
                {
                    "type": "image_url",
                    "image_url": {"url": _file_to_data_url(request.last_frame_path)},
                    "frame_type": "last_frame",
                }
            )
        if not frame_images:
            refs = [p for p in request.reference_image_paths if p.exists()]
            if refs:
                frame_images.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": _file_to_data_url(refs[0])},
                        "frame_type": "first_frame",
                    }
                )
            if len(refs) >= 2:
                frame_images.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": _file_to_data_url(refs[1])},
                        "frame_type": "last_frame",
                    }
                )
        if frame_images:
            payload["frame_images"] = frame_images
        return payload, duration_int

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        api_key = str(self.credentials.get("openrouter_api_key") or "").strip()
        if not api_key:
            raise ProviderJobRejectedError("请先在后台模型配置填写 OpenRouter 统一密钥")

        payload, duration_int = self.build_payload(request)
        headers = _openrouter_headers(api_key)

        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=30.0)) as client:
            try:
                resp = await client.post(
                    f"{OPENROUTER_BASE_URL}/videos",
                    headers=headers,
                    json=payload,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                raise BillableSubmitAmbiguousError(
                    f"OpenRouter 视频创建超时（已阻止自动重提以防重复计费）: {exc}"
                ) from exc

            if resp.status_code >= 400:
                detail = resp.text[:300]
                if 400 <= resp.status_code < 500 and resp.status_code != 408:
                    raise ProviderJobRejectedError(
                        f"{self.display_name} 请求被拒绝 HTTP {resp.status_code}: {detail}"
                    )
                raise RuntimeError(f"{self.display_name} 服务异常 HTTP {resp.status_code}: {detail}")

            body = resp.json()
            job_id = str(body.get("id") or "")
            polling_url = str(body.get("polling_url") or f"videos/{job_id}")
            if not job_id:
                raise RuntimeError(f"{self.display_name} 创建响应缺少任务 ID: {body}")
            if request.on_submit is not None:
                await request.on_submit(job_id)

            return await self._poll_and_download(
                client=client,
                headers=headers,
                job_id=job_id,
                polling_url=polling_url,
                request=request,
                duration_int=duration_int,
            )

    async def resume(
        self,
        external_job_id: str,
        request: VideoGenerationRequest,
    ) -> VideoGenerationResult:
        """基于已落库的 OpenRouter job_id 断点续查并下载成片，零重复计费。"""

        api_key = str(self.credentials.get("openrouter_api_key") or "").strip()
        if not api_key:
            raise ProviderJobRejectedError("缺少 OpenRouter 密钥，无法断点续查")
        headers = _openrouter_headers(api_key)
        duration_int = self._normalize_duration(request.duration_sec)
        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=30.0)) as client:
            return await self._poll_and_download(
                client=client,
                headers=headers,
                job_id=external_job_id,
                polling_url=f"videos/{external_job_id}",
                request=request,
                duration_int=duration_int,
            )

    async def _poll_and_download(
        self,
        *,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        job_id: str,
        polling_url: str,
        request: VideoGenerationRequest,
        duration_int: int,
    ) -> VideoGenerationResult:
        poll_endpoint = urljoin(OPENROUTER_BASE_URL + "/", polling_url.lstrip("/"))
        content_url = ""
        for _ in range(72):
            await asyncio.sleep(8)
            try:
                poll_resp = await client.get(poll_endpoint, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError):
                continue
            if poll_resp.status_code in RETRYABLE_READ_STATUSES:
                continue
            poll_resp.raise_for_status()
            payload = poll_resp.json()
            status = str(payload.get("status") or "")
            if status == "completed":
                urls = payload.get("unsigned_urls") or []
                content_url = str(urls[0]) if urls else f"{OPENROUTER_BASE_URL}/videos/{job_id}/content?index=0"
                break
            if status in ("failed", "cancelled", "expired"):
                raise ProviderJobRejectedError(f"{self.display_name} 任务失败 ({status}): {payload}")

        if not content_url:
            raise RuntimeError(f"{self.display_name} 轮询超时，可凭 job_id={job_id} 断点续查")

        output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)
        dl_headers = headers if content_url.startswith(OPENROUTER_BASE_URL) else {}
        last_err: Exception | None = None
        for attempt in range(3):
            if attempt > 0:
                await asyncio.sleep(2**attempt)
            try:
                dl = await client.get(content_url, headers=dl_headers, follow_redirects=True)
                if dl.status_code in RETRYABLE_READ_STATUSES:
                    last_err = RuntimeError(f"HTTP {dl.status_code}")
                    continue
                dl.raise_for_status()
                output_path.write_bytes(dl.content)
                last_err = None
                break
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = exc
        if last_err is not None:
            raise RuntimeError(f"{self.display_name} 视频下载失败: {last_err}")

        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=float(duration_int),
            cost_cny=round(float(duration_int) * self.price_per_sec_cny, 2),
            external_job_id=job_id,
        )


@ProviderRegistry.register
class OpenRouterOmni12Provider(_BaseOpenRouterVideoProvider):
    provider_id = "openrouter_omni_12"
    openrouter_model = "google/gemini-omni-1.2-flash"
    display_name = "Omni 1.2 聚合"
    tagline = "OpenRouter 聚合直连 Omni 1.2 长镜头引擎"
    badge = "统一网关"
    allowed_durations = tuple(range(3, 16))
    allowed_ratios = ("16:9", "9:16")
    price_per_sec_cny = 0.62


@ProviderRegistry.register
class OpenRouterVeo31LiteProvider(_BaseOpenRouterVideoProvider):
    provider_id = "openrouter_veo_31_lite"
    openrouter_model = "google/veo-3.1-lite"
    display_name = "Veo 3.1 Lite 聚合"
    tagline = "OpenRouter 低价矩阵批量视频引擎"
    badge = "省钱"
    allowed_durations = (4, 6, 8)
    allowed_ratios = ("16:9", "9:16")
    price_per_sec_cny = 0.36


@ProviderRegistry.register
class OpenRouterSeedance20Provider(_BaseOpenRouterVideoProvider):
    provider_id = "openrouter_seedance_20"
    openrouter_model = "bytedance/seedance-2.0-fast"
    display_name = "Seedance 聚合"
    tagline = "OpenRouter 快速调用 Seedance 高速版"
    badge = "高速"
    allowed_durations = tuple(range(4, 13))
    allowed_ratios = ("16:9", "9:16", "1:1")
    price_per_sec_cny = 0.52


@ProviderRegistry.register
class OpenRouterHailuo3MaxProvider(_BaseOpenRouterVideoProvider):
    provider_id = "openrouter_hailuo_3_max"
    openrouter_model = "minimax/hailuo-3-max"
    display_name = "海螺 Hailuo 3 Max"
    tagline = "人物动作张力强并支持全画幅社媒尺寸"
    badge = "全画幅"
    allowed_durations = tuple(range(5, 16))
    allowed_ratios = ("16:9", "9:16", "1:1")
    default_resolution = "768p"
    price_per_sec_cny = 0.58


@ProviderRegistry.register
class OpenRouterHappyWanProvider(_BaseOpenRouterVideoProvider):
    provider_id = "openrouter_happywan"
    openrouter_model = "alibaba/happywan"
    display_name = "通义 HappyWan"
    tagline = "支持 2 至 45 秒多镜头连贯微剧情生成"
    badge = "超长镜头"
    allowed_durations = tuple(range(2, 46))
    allowed_ratios = ("16:9", "9:16", "1:1")
    price_per_sec_cny = 0.48
