from __future__ import annotations

import asyncio
import time

from google import genai
from google.genai import types

from vidforge.providers.base import (
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)


class _BaseVeo31Provider(VideoProvider):
    model_name: str = "veo-3.1-fast-generate-preview"
    vendor = "Google"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("gemini_api_key") or "").strip())

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if not api_key:
            raise RuntimeError("请先在模型配置中填写 Gemini API Key，或切换为本地渲染引擎")

        output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)
        await asyncio.to_thread(self._generate_sync, api_key, request, output_path)
        billable_sec = 8.0 if request.reference_image_paths else request.duration_sec
        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=billable_sec,
            cost_cny=round(billable_sec * self.price_per_sec_cny, 2),
        )

    def _generate_sync(
        self,
        api_key: str,
        request: VideoGenerationRequest,
        output_path,
    ) -> None:
        client = genai.Client(api_key=api_key)
        refs: list[types.VideoGenerationReferenceImage] = []
        for path in request.reference_image_paths[:3]:
            if path.exists():
                refs.append(
                    types.VideoGenerationReferenceImage(
                        image=types.Image.from_file(location=str(path)),
                        reference_type=types.VideoGenerationReferenceType.ASSET,
                    )
                )

        config_kwargs: dict[str, object] = {
            "aspect_ratio": request.aspect_ratio,
            "duration_seconds": 8 if refs else max(4, min(8, int(round(request.duration_sec)))),
        }
        if refs:
            config_kwargs["reference_images"] = refs

        gen_kwargs: dict[str, object] = {
            "model": self.model_name,
            "prompt": request.prompt,
            "config": types.GenerateVideosConfig(**config_kwargs),  # type: ignore[arg-type]
        }
        if request.first_frame_path and request.first_frame_path.exists():
            gen_kwargs["image"] = types.Image.from_file(location=str(request.first_frame_path))

        operation = client.models.generate_videos(**gen_kwargs)  # type: ignore[arg-type]
        while not operation.done:
            time.sleep(8)
            operation = client.operations.get(operation)

        if not operation.response or not operation.response.generated_videos:
            raise RuntimeError("Veo 3.1 未返回有效视频结果")

        generated = operation.response.generated_videos[0]
        if generated.video is None:
            raise RuntimeError("Veo 3.1 视频对象为空")
        client.files.download(file=generated.video, destination=str(output_path))


@ProviderRegistry.register
class Veo31FastProvider(_BaseVeo31Provider):
    provider_id = "veo_31_fast"
    model_name = "veo-3.1-fast-generate-preview"
    display_name = "Veo 3.1 Fast"
    tagline = "多图锁主体与原生音画同步"
    badge = "推荐"
    price_per_sec_cny = 0.72


@ProviderRegistry.register
class Veo31LiteProvider(_BaseVeo31Provider):
    provider_id = "veo_31_lite"
    model_name = "veo-3.1-lite-generate-preview"
    display_name = "Veo 3.1 Lite"
    tagline = "高性价比矩阵批量生成"
    badge = "省钱"
    price_per_sec_cny = 0.36
