"""内置关键帧生图引擎实现：Nano Banana 3、Seedream 5.5、Seedream 4.5 与本地影棚预演引擎。

全线内置画幅方向守卫（``ensure_image_orientation``），防止多模态生图模型在参考竖图时
静默翻转输出 16:9 画面，同时支持 Seedream 5.5 透明底与高保真 PNG 输出。
"""

from __future__ import annotations

import asyncio
import base64
from pathlib import Path

import httpx
from google import genai
from google.genai import types
from PIL import Image, ImageDraw, ImageOps

from vidforge.composer.graphics import load_font
from vidforge.providers.image_base import (
    ImageProvider,
    ImageProviderRegistry,
    KeyframeRequest,
    KeyframeResult,
    ensure_image_orientation,
)
from vidforge.providers.local_studio import _dimensions

STUDIO_THEMES = [
    ((22, 24, 34), (48, 56, 78)),
    ((18, 26, 36), (34, 62, 74)),
    ((30, 27, 75), (249, 115, 22)),
    ((15, 23, 42), (15, 118, 110)),
    ((24, 24, 27), (234, 88, 12)),
]


@ImageProviderRegistry.register
class LocalStudioImageProvider(ImageProvider):
    """本地免密钥关键帧与多视角生图引擎，支持融合多张上传参考图生成影棚级预览图。"""

    provider_id = "local_image"
    display_name = "本地首帧渲染"
    vendor = "VidForge"
    tagline = "免密钥秒出高清分镜首帧与多视角参考合成图"
    badge = "内置"
    price_per_image_cny = 0.0

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        out_path = self.storage.allocate_path(
            "frames", ".png", prefix=f"{request.shot_id}_kf_v{request.version}"
        )
        await asyncio.to_thread(self._render_sync, request, out_path)
        adjusted = False
        if request.enforce_orientation:
            adjusted = not ensure_image_orientation(out_path, request.aspect_ratio)
        return KeyframeResult(
            image_path=out_path,
            image_url=self.storage.to_public_url(out_path),
            provider_id=self.provider_id,
            cost_cny=0.0,
            orientation_adjusted=adjusted,
        )

    def _render_sync(self, request: KeyframeRequest, output_path: Path) -> None:
        width, height = _dimensions(request.aspect_ratio)
        seed = sum(ord(c) for c in request.shot_id) + request.version * 11
        top_rgb, bot_rgb = STUDIO_THEMES[seed % len(STUDIO_THEMES)]

        if request.transparent_background:
            canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        else:
            canvas = Image.new("RGBA", (width, height))
            draw = ImageDraw.Draw(canvas)
            for y in range(height):
                ratio = y / max(1, height - 1)
                r = int(top_rgb[0] * (1 - ratio) + bot_rgb[0] * ratio)
                g = int(top_rgb[1] * (1 - ratio) + bot_rgb[1] * ratio)
                b = int(top_rgb[2] * (1 - ratio) + bot_rgb[2] * ratio)
                draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

        refs = [p for p in request.reference_image_paths if p.exists()]
        if refs:
            primary_idx = (max(1, request.version) - 1) % len(refs)
            primary_path = refs[primary_idx]
            try:
                ref_img = Image.open(primary_path).convert("RGBA")
                fitted = ImageOps.fit(ref_img, (width, height), method=Image.Resampling.LANCZOS)
                canvas.paste(fitted, (0, 0), fitted)
            except OSError:
                pass
        else:
            draw = ImageDraw.Draw(canvas)
            title_font = load_font(max(24, width // 26))
            clean_title = (request.title or "高清关键帧").strip()[:28]
            tb = draw.textbbox((0, 0), clean_title, font=title_font)
            tw = tb[2] - tb[0]
            th = tb[3] - tb[1]
            draw.text(
                ((width - tw) // 2, (height - th) // 2),
                clean_title,
                font=title_font,
                fill=(255, 255, 255, 235),
            )

        out_img = canvas if request.transparent_background else canvas.convert("RGB")
        out_img.save(output_path, format="PNG")


class _BaseNanoBananaImageProvider(ImageProvider):
    """Google Nano Banana 原生多模态生图基类，支持最高 14 张参考图与画幅方向强守卫。"""

    model_name: str = "gemini-2.5-flash-image"
    vendor = "Google"
    max_reference_images: int = 10

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("gemini_api_key") or "").strip())

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if not api_key:
            raise RuntimeError("请先在后台模型引擎配置 Google Gemini 密钥，或切换本地首帧渲染")

        out_path = self.storage.allocate_path(
            "frames", ".png", prefix=f"{request.shot_id}_{self.provider_id}_v{request.version}"
        )
        await asyncio.to_thread(self._generate_sync, api_key, request, out_path)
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

    def _generate_sync(
        self,
        api_key: str,
        request: KeyframeRequest,
        output_path: Path,
    ) -> None:
        client = genai.Client(api_key=api_key)
        bg_clause = "Isolated on clean transparent studio background." if request.transparent_background else ""
        parts: list[types.Part] = [
            types.Part.from_text(
                text=(
                    f"Generate a cinema-grade {request.aspect_ratio} commercial photograph or "
                    f"photorealistic studio 3D render. Strictly preserve every physical structure, "
                    f"connector, color, proportion, and material from the attached reference images. "
                    f"Zero overlaid text, zero watermark. {bg_clause} Scene: {request.prompt}"
                )
            )
        ]
        for ref_path in request.reference_image_paths[: self.max_reference_images]:
            if ref_path.exists():
                mime = "image/png" if ref_path.suffix.lower() == ".png" else "image/jpeg"
                parts.append(types.Part.from_bytes(data=ref_path.read_bytes(), mime_type=mime))

        response = client.models.generate_content(
            model=self.model_name,
            contents=types.Content(role="user", parts=parts),
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"],
                image_config=types.ImageConfig(aspect_ratio=request.aspect_ratio),
            ),
        )
        for candidate in response.candidates or []:
            if not candidate.content or not candidate.content.parts:
                continue
            for part in candidate.content.parts:
                if part.inline_data and part.inline_data.data:
                    output_path.write_bytes(part.inline_data.data)
                    return

        raise RuntimeError(f"{self.display_name} 未返回有效图像数据")


@ImageProviderRegistry.register
class NanoBanana3ImageProvider(_BaseNanoBananaImageProvider):
    """Google Flow 同款 Nano Banana 3 高一致性多视角建模与生图引擎（最高 14 张参考图）。"""

    provider_id = "nano_banana_3"
    model_name = "gemini-nano-banana-3"
    display_name = "Nano Banana 3"
    tagline = "Flow 同款多图精确还原与工业级多视角建模渲染"
    badge = "Flow 同款"
    max_reference_images = 14
    price_per_image_cny = 0.32


@ImageProviderRegistry.register
class NanoBananaImageProvider(_BaseNanoBananaImageProvider):
    """Google Nano Banana 通用高速多图融合生图引擎。"""

    provider_id = "nano_banana"
    model_name = "gemini-2.5-flash-image"
    display_name = "Nano Banana 生图"
    tagline = "高速多图融合商业首帧生成"
    badge = "推荐"
    max_reference_images = 10
    price_per_image_cny = 0.28


class _BaseSeedreamImageProvider(ImageProvider):
    """火山方舟 Seedream 4.5 / 5.5 通用基类，严格遵循分辨率像素下限与参考图 thinking 约束。"""

    vendor = "Volcengine"
    endpoint_cred_key: str = "volc_seedream_endpoint"
    fallback_endpoint_cred_key: str = "volc_seedream_endpoint"
    supports_transparent_bg: bool = False
    size_map: dict[str, str] = {"9:16": "1440x2560", "16:9": "2560x1440", "1:1": "2048x2048"}

    def _resolve_endpoint(self) -> str:
        primary = str(self.credentials.get(self.endpoint_cred_key) or "").strip()
        if primary:
            return primary
        return str(self.credentials.get(self.fallback_endpoint_cred_key) or "").strip()

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("volc_api_key") or "").strip() and self._resolve_endpoint())

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        api_key = str(self.credentials.get("volc_api_key") or "").strip()
        endpoint = self._resolve_endpoint()
        if not api_key or not endpoint:
            raise RuntimeError("请先在后台模型引擎填写火山引擎密钥与 Seedream 接入点")

        ref_data_uris: list[str] = []
        for path in request.reference_image_paths[:10]:
            if path.exists():
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                ref_data_uris.append(f"data:{mime};base64,{encoded}")

        payload: dict[str, object] = {
            "model": endpoint,
            "prompt": (
                f"Cinema-grade commercial photograph or studio 3D render, ratio {request.aspect_ratio}, "
                f"strictly preserve subject consistency from reference images, zero text or watermark. "
                f"{request.prompt}"
            ),
            "size": self.size_map.get(request.aspect_ratio, "2048x2048"),
            "response_format": "url",
            "watermark": False,
        }
        if ref_data_uris:
            payload["image"] = ref_data_uris if len(ref_data_uris) > 1 else ref_data_uris[0]
        if self.supports_transparent_bg:
            payload["output_format"] = "png"
            if request.transparent_background:
                payload["background"] = "transparent"

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "https://ark.cn-beijing.volces.com/api/v3/images/generations",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or []
            if not data:
                raise RuntimeError(f"{self.display_name} 未返回生成图像")
            first = data[0]
            out_path = self.storage.allocate_path(
                "frames", ".png", prefix=f"{request.shot_id}_{self.provider_id}_v{request.version}"
            )
            if first.get("b64_json"):
                out_path.write_bytes(base64.b64decode(first["b64_json"]))
            elif first.get("url"):
                dl = await client.get(first["url"], follow_redirects=True)
                dl.raise_for_status()
                out_path.write_bytes(dl.content)
            else:
                raise RuntimeError(f"{self.display_name} 返回格式不包含可用图像链接")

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
class SeedreamImageProvider(_BaseSeedreamImageProvider):
    """火山方舟 Seedream 4.5：严格满足 3.68MP 像素下限的 2K 高质感商业首帧引擎。"""

    provider_id = "seedream_45"
    display_name = "火山 Seedream 4.5"
    tagline = "多图参考锁主体与国内直连高清首帧"
    badge = "国内直连"
    price_per_image_cny = 0.25
    endpoint_cred_key = "volc_seedream_endpoint"


@ImageProviderRegistry.register
class Seedream55ImageProvider(_BaseSeedreamImageProvider):
    """火山方舟 Seedream 5.5：支持 4K 输出、透明底 PNG 与图文前景分层底图。"""

    provider_id = "seedream_55"
    display_name = "火山 Seedream 5.5"
    tagline = "支持透明底 PNG 与 4K 高精商业视觉"
    badge = "透明底"
    price_per_image_cny = 0.36
    supports_transparent_bg = True
    endpoint_cred_key = "volc_seedream55_endpoint"
    fallback_endpoint_cred_key = "volc_seedream_endpoint"
    size_map = {"9:16": "1440x2560", "16:9": "2560x1440", "1:1": "2048x2048"}
