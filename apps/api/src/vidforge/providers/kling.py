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
class KlingProvider(VideoProvider):
    """Kuaishou Kling async video generation adapter."""

    provider_id = "kling_40"
    display_name = "可灵 Kling 4.0"
    vendor = "Kuaishou"
    tagline = "首尾帧过渡与精准运镜"
    badge = "运镜强"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    price_per_sec_cny = 0.78

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("kling_access_key") or "").strip())

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        token = str(self.credentials.get("kling_access_key") or "").strip()
        if not token:
            raise RuntimeError("请先在模型配置中填写可灵访问凭证")

        payload: dict[str, object] = {
            "model_name": "kling-v2-master",
            "prompt": request.prompt,
            "duration": "5" if request.duration_sec <= 5 else "10",
            "aspect_ratio": request.aspect_ratio,
        }
        first_frame = (
            request.first_frame_path
            if request.first_frame_path and request.first_frame_path.exists()
            else (
                request.reference_image_paths[0]
                if request.reference_image_paths and request.reference_image_paths[0].exists()
                else None
            )
        )
        if first_frame is not None:
            payload["image"] = base64.b64encode(first_frame.read_bytes()).decode("ascii")

        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        endpoint = "https://api.klingai.com/v1/videos/image2video"
        async with httpx.AsyncClient(timeout=120.0) as client:
            submit_resp = await client.post(endpoint, headers=headers, json=payload)
            submit_resp.raise_for_status()
            task_id = submit_resp.json()["data"]["task_id"]

            video_url = ""
            for _ in range(90):
                await asyncio.sleep(5)
                poll_resp = await client.get(f"{endpoint}/{task_id}", headers=headers)
                poll_resp.raise_for_status()
                data = poll_resp.json().get("data", {})
                status = data.get("task_status")
                if status == "succeed":
                    videos = data.get("task_result", {}).get("videos", [])
                    video_url = videos[0]["url"] if videos else ""
                    break
                if status == "failed":
                    raise RuntimeError(f"可灵任务失败: {data}")

            if not video_url:
                raise RuntimeError("可灵任务轮询超时")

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
