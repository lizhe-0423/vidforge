"""Google 视频生成引擎适配层：严格对齐官方 Interactions REST 契约与 Veo 3.1 系列。

关键生产约束（对照实测源码核验）：
    1. Omni 1.2 Flash 走 ``POST https://generativelanguage.googleapis.com/v1beta/interactions``：
       - ``duration`` 必须为字符串 ``"{sec}s"``；
       - ``image_to_video`` 严格 1-2 张图（双帧上限 10s，单帧上限 15s）；
       - 3 张及以上参考图自动切换 ``reference_to_video``；
       - 1080p/4K 自动启用 ``delivery="uri"`` 规避 100MiB Inline 上限；
       - 响应视频从 ``steps[*].content[*]``（``type == "video"``）或 URI 安全提取；
       - POST 遇网络超时绝不盲重提，抛出 :class:`BillableSubmitAmbiguousError`。
    2. Veo 3.1 严格区分 ``image`` 首尾帧模式与 ``reference_images`` 多图模式（官方互斥），
       并回调 ``on_submit`` 持久化远端 operation 名称支持断点续查。
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import mimetypes
import time
from pathlib import Path
from typing import Any

import httpx
from google import genai
from google.genai import types

from vidforge.providers.base import (
    BillableSubmitAmbiguousError,
    ProviderJobRejectedError,
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)

OMNI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
OMNI_URI_RESOLUTIONS = {"1080p", "4k"}
RETRYABLE_READ_STATUSES = {408, 409, 425, 429, 500, 502, 503, 504}


def _mime_for_image(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if mime in {"image/png", "image/jpeg", "image/webp"}:
        return mime
    return "image/png" if path.suffix.lower() == ".png" else "image/jpeg"


def build_omni_interaction_payload(
    *,
    model_name: str,
    request: VideoGenerationRequest,
) -> tuple[dict[str, Any], int]:
    """构建严格符合 Google Gemini Interactions API 规范的 Omni 请求体。"""

    ordered_images: list[Path] = []
    if request.first_frame_path and request.first_frame_path.exists():
        ordered_images.append(request.first_frame_path)
    if (
        request.last_frame_path
        and request.last_frame_path.exists()
        and request.last_frame_path not in ordered_images
    ):
        ordered_images.append(request.last_frame_path)
    for path in request.reference_image_paths:
        if path.exists() and path not in ordered_images:
            ordered_images.append(path)

    # 按图片数量严格路由 task：0 图 -> text_to_video；1-2 图 -> image_to_video；3-4 图 -> reference_to_video
    if not ordered_images:
        task = "text_to_video"
        selected_images: list[Path] = []
        max_sec = 15
    elif len(ordered_images) <= 2:
        task = "image_to_video"
        selected_images = ordered_images[:2]
        max_sec = 10 if len(selected_images) == 2 else 15
    else:
        task = "reference_to_video"
        selected_images = ordered_images[:4]
        max_sec = 15

    duration_int = max(3, min(max_sec, int(round(request.duration_sec))))
    aspect_ratio = request.aspect_ratio if request.aspect_ratio in ("16:9", "9:16") else "16:9"
    resolution = request.resolution if request.resolution in ("360p", "720p", "1080p", "4k") else "720p"

    parts: list[dict[str, Any]] = [
        {
            "type": "image",
            "mime_type": _mime_for_image(path),
            "data": base64.b64encode(path.read_bytes()).decode("ascii"),
        }
        for path in selected_images
    ]
    parts.append({"type": "text", "text": request.prompt})

    response_format: dict[str, Any] = {
        "type": "video",
        "duration": f"{duration_int}s",
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
    }
    if resolution in OMNI_URI_RESOLUTIONS:
        response_format["delivery"] = "uri"

    payload: dict[str, Any] = {
        "model": model_name,
        "input": parts,
        "response_format": response_format,
        "generation_config": {
            "video_config": {
                "task": task,
            }
        },
    }
    return payload, duration_int


def extract_omni_video_payload(result: dict[str, Any]) -> tuple[bytes | None, str | None]:
    """从 Google Interactions 响应体中提取内联 MP4 字节流或可下载 URI。"""

    # 标准 REST 结构：steps[*].content[*] 中 type == "video"
    for step in result.get("steps") or []:
        if not isinstance(step, dict):
            continue
        if step.get("type") not in (None, "model_output"):
            continue
        for part in step.get("content") or []:
            if not isinstance(part, dict) or part.get("type") != "video":
                continue
            raw_b64 = part.get("data")
            if isinstance(raw_b64, str) and raw_b64:
                try:
                    return base64.b64decode(raw_b64, validate=True), None
                except (binascii.Error, ValueError) as exc:
                    raise RuntimeError("Omni 1.2 Flash 返回的 base64 视频数据损坏") from exc
            uri = part.get("uri") or part.get("file_uri")
            if isinstance(uri, str) and uri:
                return None, uri

    # 兼容直接 outputs 或旧版 output_video 字段
    for item in result.get("outputs") or []:
        if isinstance(item, dict) and item.get("type") == "video":
            if isinstance(item.get("data"), str) and item["data"]:
                return base64.b64decode(item["data"]), None
            uri = item.get("uri") or item.get("file_uri")
            if isinstance(uri, str) and uri:
                return None, uri

    output_video = result.get("output_video")
    if isinstance(output_video, dict):
        if isinstance(output_video.get("data"), str) and output_video["data"]:
            return base64.b64decode(output_video["data"]), None
        if isinstance(output_video.get("uri"), str) and output_video["uri"]:
            return None, output_video["uri"]

    return None, None


class _BaseVeo31Provider(VideoProvider):
    """Google Veo 3.1 异步长任务适配器，自动路由首尾帧模式与多图参考模式避免参数冲突。"""

    model_name: str = "veo-3.1-fast-generate-preview"
    vendor = "Google"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    supports_resume = True

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("gemini_api_key") or "").strip())

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if not api_key:
            raise ProviderJobRejectedError("请先在后台模型配置中填写 Google Gemini 密钥，或切换本地渲染引擎")

        output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)
        loop = asyncio.get_running_loop()

        def _sync_notify(op_name: str) -> None:
            cb = request.on_submit
            if cb is not None:
                async def _invoke() -> None:
                    await cb(op_name)

                fut = asyncio.run_coroutine_threadsafe(_invoke(), loop)
                fut.result(timeout=15)

        op_name = await asyncio.to_thread(
            self._generate_sync, api_key, request, output_path, _sync_notify
        )
        use_refs = not (request.first_frame_path and request.first_frame_path.exists()) and bool(
            [p for p in request.reference_image_paths if p.exists()]
        )
        billable_sec = 8.0 if use_refs else float(max(4, min(8, int(round(request.duration_sec)))))
        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=billable_sec,
            cost_cny=round(billable_sec * self.price_per_sec_cny, 2),
            external_job_id=op_name,
        )

    def _generate_sync(
        self,
        api_key: str,
        request: VideoGenerationRequest,
        output_path: Path,
        notify_submit: Any,
    ) -> str:
        client = genai.Client(api_key=api_key)
        has_first_frame = bool(request.first_frame_path and request.first_frame_path.exists())

        config_kwargs: dict[str, Any] = {
            "aspect_ratio": request.aspect_ratio if request.aspect_ratio in ("16:9", "9:16") else "16:9",
            "generate_audio": True,
        }
        gen_kwargs: dict[str, Any] = {
            "model": self.model_name,
            "prompt": request.prompt,
        }

        # Veo 3.1 API 中 image（首帧模式）与 config.reference_images（多参考图模式）互斥，必须严格分支
        if has_first_frame and request.first_frame_path is not None:
            gen_kwargs["image"] = types.Image.from_file(location=str(request.first_frame_path))
            config_kwargs["duration_seconds"] = max(4, min(8, int(round(request.duration_sec))))
            if request.last_frame_path and request.last_frame_path.exists():
                config_kwargs["last_frame"] = types.Image.from_file(location=str(request.last_frame_path))
        else:
            refs: list[types.VideoGenerationReferenceImage] = []
            for path in request.reference_image_paths[:3]:
                if path.exists():
                    refs.append(
                        types.VideoGenerationReferenceImage(
                            image=types.Image.from_file(location=str(path)),
                            reference_type=types.VideoGenerationReferenceType.ASSET,
                        )
                    )
            if refs:
                config_kwargs["reference_images"] = refs
                config_kwargs["duration_seconds"] = 8
            else:
                config_kwargs["duration_seconds"] = max(4, min(8, int(round(request.duration_sec))))

        gen_kwargs["config"] = types.GenerateVideosConfig(**config_kwargs)
        operation = client.models.generate_videos(**gen_kwargs)
        op_name = str(getattr(operation, "name", "") or "")
        if op_name:
            notify_submit(op_name)

        while not operation.done:
            time.sleep(8)
            operation = client.operations.get(operation)

        if not operation.response or not operation.response.generated_videos:
            raise ProviderJobRejectedError("Veo 3.1 未返回有效视频结果")

        generated = operation.response.generated_videos[0]
        if generated.video is None:
            raise ProviderJobRejectedError("Veo 3.1 视频对象为空")
        client.files.download(file=generated.video, destination=str(output_path))
        return op_name


@ProviderRegistry.register
class Omni12FlashProvider(VideoProvider):
    """Google Flow 同款 Omni 1.2 Flash 原生多模态视频引擎（严格对齐 Interactions REST 协议）。"""

    provider_id = "omni_12_flash"
    model_name = "gemini-omni-1.2-flash"
    display_name = "Omni 1.2 Flash"
    vendor = "Google"
    tagline = "Flow 同款多模态长镜头与原生音画同步"
    badge = "Flow 同款"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    supports_resume = True
    price_per_sec_cny = 0.55

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("gemini_api_key") or "").strip())

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if not api_key:
            raise ProviderJobRejectedError("请先在后台模型配置中填写 Google Gemini 密钥，或切换本地渲染引擎")

        payload, duration_int = build_omni_interaction_payload(
            model_name=self.model_name,
            request=request,
        )
        headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}

        # 计费 POST 严禁盲目重提：网络超时或断连直接上报 Ambiguous 状态供核查
        async with httpx.AsyncClient(timeout=httpx.Timeout(600.0, connect=30.0), follow_redirects=False) as client:
            try:
                resp = await client.post(OMNI_INTERACTIONS_URL, headers=headers, json=payload)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                raise BillableSubmitAmbiguousError(
                    f"Omni 1.2 Flash 创建请求网络异常（已中止自动重提以防重复扣费）: {exc}"
                ) from exc

            if resp.status_code not in (200, 201):
                detail = resp.text[:300]
                if 400 <= resp.status_code < 500 and resp.status_code != 408:
                    raise ProviderJobRejectedError(
                        f"Omni 1.2 Flash 拒绝请求 HTTP {resp.status_code}: {detail}"
                    )
                raise RuntimeError(f"Omni 1.2 Flash 服务异常 HTTP {resp.status_code}: {detail}")

            result = resp.json()
            interaction_id = str(result.get("id") or "")
            if interaction_id and request.on_submit is not None:
                await request.on_submit(interaction_id)

            return await self._finalize_interaction(
                client=client,
                headers=headers,
                result=result,
                interaction_id=interaction_id,
                request=request,
                duration_int=duration_int,
            )

    async def resume(
        self,
        external_job_id: str,
        request: VideoGenerationRequest,
    ) -> VideoGenerationResult:
        """基于已落库的 interaction_id 断点续查，零重复扣费。"""

        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if not api_key:
            raise ProviderJobRejectedError("缺少 Google Gemini 密钥，无法断点续查")
        headers = {"x-goog-api-key": api_key}
        duration_int = max(3, min(15, int(round(request.duration_sec))))
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=30.0), follow_redirects=False) as client:
            resp = await client.get(f"{OMNI_INTERACTIONS_URL}/{external_job_id}", headers=headers)
            resp.raise_for_status()
            return await self._finalize_interaction(
                client=client,
                headers=headers,
                result=resp.json(),
                interaction_id=external_job_id,
                request=request,
                duration_int=duration_int,
            )

    async def _finalize_interaction(
        self,
        *,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        result: dict[str, Any],
        interaction_id: str,
        request: VideoGenerationRequest,
        duration_int: int,
    ) -> VideoGenerationResult:
        status = str(result.get("status") or "completed")
        poll_count = 0
        while status in ("in_progress", "pending", "queued") and interaction_id and poll_count < 90:
            await asyncio.sleep(5)
            poll_count += 1
            try:
                poll_resp = await client.get(f"{OMNI_INTERACTIONS_URL}/{interaction_id}", headers=headers)
            except (httpx.TimeoutException, httpx.TransportError):
                continue
            if poll_resp.status_code in RETRYABLE_READ_STATUSES:
                continue
            poll_resp.raise_for_status()
            result = poll_resp.json()
            status = str(result.get("status") or "completed")

        if status != "completed":
            raise ProviderJobRejectedError(
                f"Omni 1.2 Flash 生成未完成 (status={status}): {result.get('errors') or ''}"
            )

        raw_bytes, uri = extract_omni_video_payload(result)
        output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)

        if raw_bytes is not None:
            output_path.write_bytes(raw_bytes)
        elif uri:
            downloaded = await self._download_uri_with_retry(client, uri, headers)
            output_path.write_bytes(downloaded)
        else:
            raise ProviderJobRejectedError("Omni 1.2 Flash 返回体中未包含有效视频内容")

        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=float(duration_int),
            cost_cny=round(float(duration_int) * self.price_per_sec_cny, 2),
            external_job_id=interaction_id,
        )

    async def _download_uri_with_retry(
        self,
        client: httpx.AsyncClient,
        uri: str,
        headers: dict[str, str],
    ) -> bytes:
        last_err: Exception | None = None
        for attempt in range(3):
            if attempt > 0:
                await asyncio.sleep(2**attempt)
            try:
                dl_headers = headers if "googleapis.com" in uri else {}
                resp = await client.get(uri, headers=dl_headers, follow_redirects=True)
                if resp.status_code in RETRYABLE_READ_STATUSES:
                    last_err = RuntimeError(f"HTTP {resp.status_code}")
                    continue
                resp.raise_for_status()
                return resp.content
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = exc
        raise RuntimeError(f"Omni 1.2 Flash 视频下载失败: {last_err}")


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
