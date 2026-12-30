from __future__ import annotations

import asyncio
import base64

import httpx

from vidforge.providers.base import (
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)


@ProviderRegistry.register
class SeedanceProvider(VideoProvider):
    """Volcengine Ark Seedance async task adapter."""

    provider_id = "seedance_25"
    display_name = "火山 Seedance 2.5"
    vendor = "Volcengine"
    tagline = "多图参考一致与国内直连"
    badge = "多参考"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    price_per_sec_cny = 0.65

    def is_configured(self) -> bool:
        return bool(
            str(self.credentials.get("volc_api_key") or "").strip()
            and str(self.credentials.get("volc_seedance_endpoint") or "").strip()
        )

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        api_key = str(self.credentials.get("volc_api_key") or "").strip()
        endpoint = str(self.credentials.get("volc_seedance_endpoint") or "").strip()
        if not api_key or not endpoint:
            raise RuntimeError("请先在模型配置中填写火山引擎 API Key 与推理接入点")

        content: list[dict[str, object]] = [{"type": "text", "text": request.prompt}]
        ordered_images = []
        if request.first_frame_path and request.first_frame_path.exists():
            ordered_images.append(request.first_frame_path)
        for path in request.reference_image_paths:
            if path.exists() and path not in ordered_images:
                ordered_images.append(path)
        for path in ordered_images[:4]:
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{encoded}"},
                }
            )

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        base_url = "https://ark.cn-beijing.volces.com/api/v3/contents/generations/tasks"
        async with httpx.AsyncClient(timeout=120.0) as client:
            submit_resp = await client.post(
                base_url,
                headers=headers,
                json={"model": endpoint, "content": content},
            )
            submit_resp.raise_for_status()
            task_id = submit_resp.json()["id"]

            video_url = ""
            for _ in range(90):
                await asyncio.sleep(5)
                poll_resp = await client.get(f"{base_url}/{task_id}", headers=headers)
                poll_resp.raise_for_status()
                body = poll_resp.json()
                status = body.get("status")
                if status == "succeeded":
                    video_url = body.get("content", {}).get("video_url", "")
                    break
                if status in ("failed", "cancelled"):
                    raise RuntimeError(f"Seedance 任务失败: {body}")

            if not video_url:
                raise RuntimeError("Seedance 任务轮询超时")

            output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)
            dl = await client.get(video_url)
            dl.raise_for_status()
            output_path.write_bytes(dl.content)

        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=request.duration_sec,
            cost_cny=round(request.duration_sec * self.price_per_sec_cny, 2),
        )
