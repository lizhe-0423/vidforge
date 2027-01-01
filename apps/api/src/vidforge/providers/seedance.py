"""火山方舟 Seedance 2.5 / 2.6 异步视频引擎适配器。

生产增强特性（对照 ComfyUI 官方 ByteDance 节点与 ViMax 账本机制）：
    1. 首尾帧精确偶数像素 Lanczos 居中裁切（``prepare_seedance_frame``），彻底消除 Seedance 2.x
       在 1080p 模式下的首帧拉伸跳变（stretch jump）；
    2. 计费安全：POST 提交超时绝不盲重提，提交后立即回调 ``on_submit(task_id)`` 落库，
       并完整实现 ``resume(task_id)`` 断点续查；
    3. 支持 **Seedance 2.5 Draft -> Final** 两段式省费渲染（480p 快速预演确认后凭
       ``draft_task_id`` 一键升格 1080p/4K 成片）以及 **Seedance 2.6** 最长 30 秒长镜头。
"""

from __future__ import annotations

import asyncio
import base64
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image, ImageOps

from vidforge.providers.base import (
    BillableSubmitAmbiguousError,
    ProviderJobRejectedError,
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)

ARK_TASKS_URL = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
RETRYABLE_READ_STATUSES = {408, 409, 425, 429, 500, 502, 503, 504}

SEEDANCE_RATIO_WH: dict[str, tuple[int, int]] = {
    "16:9": (16, 9),
    "4:3": (4, 3),
    "1:1": (1, 1),
    "3:4": (3, 4),
    "9:16": (9, 16),
    "21:9": (21, 9),
}
SEEDANCE_SHORT_SIDE: dict[str, int] = {
    "480p": 480,
    "720p": 720,
    "1080p": 1080,
    "4k": 2160,
}


def compute_seedance_target_dims(resolution: str, aspect_ratio: str) -> tuple[int, int]:
    """计算 Seedance 2.x 目标分辨率对应的严格偶数宽高像素对，防止首尾帧拉伸跳变。"""

    short_side = SEEDANCE_SHORT_SIDE.get(resolution.lower(), 720)
    rw, rh = SEEDANCE_RATIO_WH.get(aspect_ratio, (16, 9))
    if rw >= rh:
        out_w, out_h = round(short_side * rw / rh), short_side
    else:
        out_w, out_h = short_side, round(short_side * rh / rw)
    return max(300, out_w - out_w % 2), max(300, out_h - out_h % 2)


def prepare_seedance_frame(path: Path, resolution: str, aspect_ratio: str) -> bytes:
    """将首尾帧居中裁切并缩放到精确目标像素对，输出高保真 PNG 字节。"""

    target_w, target_h = compute_seedance_target_dims(resolution, aspect_ratio)
    with Image.open(path) as img:
        rgb = img.convert("RGB")
        fitted = ImageOps.fit(rgb, (target_w, target_h), method=Image.Resampling.LANCZOS)
        buf = BytesIO()
        fitted.save(buf, format="PNG")
        return buf.getvalue()


def _to_data_uri(path: Path, *, exact_res: str | None = None, aspect_ratio: str = "16:9") -> str:
    if exact_res is not None:
        raw = prepare_seedance_frame(path, exact_res, aspect_ratio)
        return f"data:image/png;base64,{base64.b64encode(raw).decode('ascii')}"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{encoded}"


class _BaseSeedanceProvider(VideoProvider):
    """火山方舟 Seedance 系列通用基类，内置防重提、断点续查与 Draft-to-Final 支持。"""

    vendor = "Volcengine"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    supports_draft_to_final = True
    supports_resume = True
    max_duration_sec: int = 12
    endpoint_cred_key: str = "volc_seedance_endpoint"
    fallback_endpoint_cred_key: str = "volc_seedance_endpoint"

    def _resolve_endpoint(self) -> str:
        primary = str(self.credentials.get(self.endpoint_cred_key) or "").strip()
        if primary:
            return primary
        return str(self.credentials.get(self.fallback_endpoint_cred_key) or "").strip()

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("volc_api_key") or "").strip() and self._resolve_endpoint())

    def build_payload(self, request: VideoGenerationRequest) -> tuple[dict[str, object], int]:
        endpoint = self._resolve_endpoint()
        resolution = "480p" if request.draft_mode else (
            request.resolution if request.resolution in SEEDANCE_SHORT_SIDE else "720p"
        )
        duration_int = max(4, min(self.max_duration_sec, int(round(request.duration_sec))))

        # 两段式 Draft-to-Final 升格模式：复用已通过预演的 draft_task_id 直接渲染高清终版
        if request.draft_task_id:
            payload: dict[str, object] = {
                "model": endpoint,
                "content": [
                    {"type": "draft_task", "draft_task": {"id": request.draft_task_id}},
                ],
                "resolution": resolution if resolution != "480p" else "1080p",
                "watermark": False,
            }
            return payload, duration_int

        content: list[dict[str, object]] = [{"type": "text", "text": request.prompt}]
        seen: set[Path] = set()
        if request.first_frame_path and request.first_frame_path.exists():
            seen.add(request.first_frame_path)
            content.append(
                {
                    "type": "image_url",
                    "role": "first_frame",
                    "image_url": {
                        "url": _to_data_uri(
                            request.first_frame_path,
                            exact_res=resolution,
                            aspect_ratio=request.aspect_ratio,
                        )
                    },
                }
            )
        if (
            request.last_frame_path
            and request.last_frame_path.exists()
            and request.last_frame_path not in seen
        ):
            seen.add(request.last_frame_path)
            content.append(
                {
                    "type": "image_url",
                    "role": "last_frame",
                    "image_url": {
                        "url": _to_data_uri(
                            request.last_frame_path,
                            exact_res=resolution,
                            aspect_ratio=request.aspect_ratio,
                        )
                    },
                }
            )
        for path in request.reference_image_paths:
            if len(seen) >= 4:
                break
            if path.exists() and path not in seen:
                seen.add(path)
                content.append(
                    {
                        "type": "image_url",
                        "role": "reference_image",
                        "image_url": {"url": _to_data_uri(path)},
                    }
                )

        payload = {
            "model": endpoint,
            "content": content,
            "ratio": request.aspect_ratio,
            "resolution": resolution,
            "duration": duration_int,
            "generate_audio": True,
            "watermark": False,
        }
        if request.draft_mode:
            payload["draft"] = True
        return payload, duration_int

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        api_key = str(self.credentials.get("volc_api_key") or "").strip()
        if not api_key or not self._resolve_endpoint():
            raise ProviderJobRejectedError("请先在后台模型配置中填写火山引擎 API Key 与推理接入点")

        payload, duration_int = self.build_payload(request)
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=30.0)) as client:
            try:
                submit_resp = await client.post(ARK_TASKS_URL, headers=headers, json=payload)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                raise BillableSubmitAmbiguousError(
                    f"{self.display_name} 创建任务超时（已中止自动重提以防重复计费）: {exc}"
                ) from exc

            if submit_resp.status_code >= 400:
                detail = submit_resp.text[:300]
                if 400 <= submit_resp.status_code < 500 and submit_resp.status_code != 408:
                    raise ProviderJobRejectedError(
                        f"{self.display_name} 拒绝请求 HTTP {submit_resp.status_code}: {detail}"
                    )
                raise RuntimeError(f"{self.display_name} 服务异常 HTTP {submit_resp.status_code}: {detail}")

            task_id = str(submit_resp.json().get("id") or "")
            if not task_id:
                raise RuntimeError(f"{self.display_name} 未返回有效任务 ID")
            if request.on_submit is not None:
                await request.on_submit(task_id)

            return await self._poll_and_download(
                client=client,
                headers=headers,
                task_id=task_id,
                request=request,
                duration_int=duration_int,
            )

    async def resume(
        self,
        external_job_id: str,
        request: VideoGenerationRequest,
    ) -> VideoGenerationResult:
        """零重复扣费恢复轮询已提交的 Seedance 任务并下载成片。"""

        api_key = str(self.credentials.get("volc_api_key") or "").strip()
        if not api_key:
            raise ProviderJobRejectedError("缺少火山引擎 API Key，无法断点续查")
        headers = {"Authorization": f"Bearer {api_key}"}
        duration_int = max(4, min(self.max_duration_sec, int(round(request.duration_sec))))
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=30.0)) as client:
            return await self._poll_and_download(
                client=client,
                headers=headers,
                task_id=external_job_id,
                request=request,
                duration_int=duration_int,
            )

    async def _poll_and_download(
        self,
        *,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        task_id: str,
        request: VideoGenerationRequest,
        duration_int: int,
    ) -> VideoGenerationResult:
        video_url = ""
        for _ in range(96):
            await asyncio.sleep(5)
            try:
                poll_resp = await client.get(f"{ARK_TASKS_URL}/{task_id}", headers=headers)
            except (httpx.TimeoutException, httpx.TransportError):
                continue
            if poll_resp.status_code in RETRYABLE_READ_STATUSES:
                continue
            poll_resp.raise_for_status()
            body = poll_resp.json()
            status = body.get("status")
            if status == "succeeded":
                video_url = str(body.get("content", {}).get("video_url") or "")
                break
            if status in ("failed", "cancelled", "expired"):
                raise ProviderJobRejectedError(f"{self.display_name} 任务失败 ({status}): {body}")

        if not video_url:
            raise RuntimeError(f"{self.display_name} 任务轮询超时，可凭 task_id={task_id} 断点续查")

        output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)
        last_err: Exception | None = None
        for attempt in range(3):
            if attempt > 0:
                await asyncio.sleep(2**attempt)
            try:
                dl = await client.get(video_url, follow_redirects=True)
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

        rate = self.price_per_sec_cny * (0.35 if request.draft_mode else 1.0)
        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=float(duration_int),
            cost_cny=round(float(duration_int) * rate, 2),
            external_job_id=task_id,
            is_draft=request.draft_mode,
        )


@ProviderRegistry.register
class SeedanceProvider(_BaseSeedanceProvider):
    """火山方舟 Seedance 2.5：支持 Draft 480p 预演与 Draft-to-Final 一键升格。"""

    provider_id = "seedance_25"
    display_name = "火山 Seedance 2.5"
    tagline = "多图一致与预演升格省费渲染"
    badge = "多参考"
    max_duration_sec = 12
    price_per_sec_cny = 0.65
    endpoint_cred_key = "volc_seedance_endpoint"


@ProviderRegistry.register
class Seedance26Provider(_BaseSeedanceProvider):
    """火山方舟 Seedance 2.6：支持长达 30 秒电影级连贯长镜头与 4K 输出。"""

    provider_id = "seedance_26"
    display_name = "火山 Seedance 2.6"
    tagline = "最长 30 秒连贯长镜头与 4K 高清输出"
    badge = "长镜头"
    max_duration_sec = 30
    price_per_sec_cny = 0.78
    endpoint_cred_key = "volc_seedance26_endpoint"
    fallback_endpoint_cred_key = "volc_seedance_endpoint"
