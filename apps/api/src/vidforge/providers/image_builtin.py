"""内置关键帧生图引擎实现：Google Nano Banana、火山 Seedream 4.5 与本地高质感预演引擎。"""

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
)
from vidforge.providers.local_studio import _dimensions

STUDIO_THEMES = [
    ((30, 27, 75), (249, 115, 22)),
    ((15, 23, 42), (15, 118, 110)),
    ((59, 7, 100), (236, 72, 153)),
    ((12, 74, 110), (245, 158, 11)),
    ((24, 24, 27), (234, 88, 12)),
]


@ImageProviderRegistry.register
class LocalStudioImageProvider(ImageProvider):
    """本地免密钥关键帧生图引擎，支持融合上传的主体参考图生成高清分镜首帧。"""

    provider_id = "local_image"
    display_name = "本地首帧渲染"
    vendor = "VidForge"
    tagline = "免密钥秒出高清分镜首帧并支持主体融合"
    badge = "内置"
    price_per_image_cny = 0.0

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        out_path = self.storage.allocate_path(
            "frames", ".png", prefix=f"{request.shot_id}_kf_v{request.version}"
        )
        await asyncio.to_thread(self._render_sync, request, out_path)
        return KeyframeResult(
            image_path=out_path,
            image_url=self.storage.to_public_url(out_path),
            provider_id=self.provider_id,
            cost_cny=0.0,
        )

    def _render_sync(self, request: KeyframeRequest, output_path: Path) -> None:
        width, height = _dimensions(request.aspect_ratio)
        seed = sum(ord(c) for c in request.shot_id) + request.version * 11
        top_rgb, bot_rgb = STUDIO_THEMES[seed % len(STUDIO_THEMES)]

        # Smooth vertical studio gradient backdrop
        canvas = Image.new("RGBA", (width, height))
        draw = ImageDraw.Draw(canvas)
        for y in range(height):
            ratio = y / max(1, height - 1)
            r = int(top_rgb[0] * (1 - ratio) + bot_rgb[0] * ratio)
            g = int(top_rgb[1] * (1 - ratio) + bot_rgb[1] * ratio)
            b = int(top_rgb[2] * (1 - ratio) + bot_rgb[2] * ratio)
            draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

        # Blend first product/character reference image cleanly into center stage if provided
        refs = [p for p in request.reference_image_paths if p.exists()]
        if refs:
            try:
                ref_img = Image.open(refs[0]).convert("RGBA")
                card_w = int(width * 0.78)
                card_h = int(height * 0.56)
                fitted = ImageOps.fit(ref_img, (card_w, card_h), method=Image.Resampling.LANCZOS)
                px = (width - card_w) // 2
                py = int(height * 0.20)
                draw.rounded_rectangle(
                    [px - 6, py - 6, px + card_w + 6, py + card_h + 6],
                    radius=22,
                    outline=(255, 255, 255, 160),
                    width=3,
                )
                canvas.paste(fitted, (px, py), fitted)
            except OSError:
                pass

        # Crisp filmic framing markers & keyframe badge
        draw.rounded_rectangle(
            [26, 26, width - 26, height - 26],
            radius=24,
            outline=(255, 255, 255, 68),
            width=2,
        )
        badge_font = load_font(max(18, width // 34))
        badge_text = f"KEYFRAME v{request.version}"
        if request.act:
            badge_text = f"{request.act} · KF v{request.version}"
        bb = draw.textbbox((0, 0), badge_text, font=badge_font)
        bw = bb[2] - bb[0]
        bh = bb[3] - bb[1]
        draw.rounded_rectangle(
            [44, 44, 44 + bw + 28, 44 + bh + 16],
            radius=12,
            fill=(15, 23, 42, 200),
            outline=(249, 115, 22, 220),
            width=2,
        )
        draw.text((58, 51), badge_text, font=badge_font, fill=(255, 255, 255, 255))

        title_font = load_font(max(26, width // 22))
        clean_title = (request.title or "关键首帧").strip()[:22]
        tb = draw.textbbox((0, 0), clean_title, font=title_font)
        tw = tb[2] - tb[0]
        th = tb[3] - tb[1]
        box_y = height - int(height * 0.16)
        draw.rounded_rectangle(
            [(width - tw) // 2 - 24, box_y - 14, (width + tw) // 2 + 24, box_y + th + 16],
            radius=16,
            fill=(15, 23, 42, 185),
        )
        draw.text(((width - tw) // 2, box_y), clean_title, font=title_font, fill=(255, 255, 255, 255))

        canvas.convert("RGB").save(output_path, format="PNG")


@ImageProviderRegistry.register
class NanoBananaImageProvider(ImageProvider):
    """Google Nano Banana 原生多模态生图融合引擎（基于 Gemini Image API）。"""

    provider_id = "nano_banana"
    display_name = "Nano Banana 生图"
    vendor = "Google"
    tagline = "Google Flow 同源多图融合电影级首帧生成"
    badge = "推荐"
    price_per_image_cny = 0.28

    def is_configured(self) -> bool:
        return bool(str(self.credentials.get("gemini_api_key") or "").strip())

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        api_key = str(self.credentials.get("gemini_api_key") or "").strip()
        if not api_key:
            raise RuntimeError("请先在后台模型引擎配置 Google Gemini 密钥，或切换本地首帧渲染")

        out_path = self.storage.allocate_path(
            "frames", ".png", prefix=f"{request.shot_id}_nb_v{request.version}"
        )
        await asyncio.to_thread(self._generate_sync, api_key, request, out_path)
        return KeyframeResult(
            image_path=out_path,
            image_url=self.storage.to_public_url(out_path),
            provider_id=self.provider_id,
            cost_cny=self.price_per_image_cny,
        )

    def _generate_sync(
        self,
        api_key: str,
        request: KeyframeRequest,
        output_path: Path,
    ) -> None:
        client = genai.Client(api_key=api_key)
        parts: list[types.Part] = [
            types.Part.from_text(
                text=(
                    f"Generate a cinema-grade {request.aspect_ratio} keyframe still photograph for "
                    f"video production. Strictly preserve the product or subject appearance from the "
                    f"attached reference images. No overlaid text, no watermark. Scene: {request.prompt}"
                )
            )
        ]
        for ref_path in request.reference_image_paths[:3]:
            if ref_path.exists():
                mime = "image/png" if ref_path.suffix.lower() == ".png" else "image/jpeg"
                parts.append(types.Part.from_bytes(data=ref_path.read_bytes(), mime_type=mime))

        response = client.models.generate_content(
            model="gemini-2.5-flash-image",
            contents=types.Content(role="user", parts=parts),
            config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
        )
        for candidate in response.candidates or []:
            if not candidate.content or not candidate.content.parts:
                continue
            for part in candidate.content.parts:
                if part.inline_data and part.inline_data.data:
                    output_path.write_bytes(part.inline_data.data)
                    return

        raise RuntimeError("Nano Banana 未返回有效图像数据")


@ImageProviderRegistry.register
class SeedreamImageProvider(ImageProvider):
    """火山方舟 Seedream 4.5 多图融合生图引擎，国内直连高质感商业首帧生成。"""

    provider_id = "seedream_45"
    display_name = "火山 Seedream 4.5"
    vendor = "Volcengine"
    tagline = "多图参考锁主体与国内直连高清首帧"
    badge = "国内直连"
    price_per_image_cny = 0.25

    def is_configured(self) -> bool:
        return bool(
            str(self.credentials.get("volc_api_key") or "").strip()
            and str(self.credentials.get("volc_seedream_endpoint") or "").strip()
        )

    async def generate_keyframe(self, request: KeyframeRequest) -> KeyframeResult:
        api_key = str(self.credentials.get("volc_api_key") or "").strip()
        endpoint = str(self.credentials.get("volc_seedream_endpoint") or "").strip()
        if not api_key or not endpoint:
            raise RuntimeError("请先在后台模型引擎填写火山引擎密钥与 Seedream 接入点")

        ref_data_uris: list[str] = []
        for path in request.reference_image_paths[:4]:
            if path.exists():
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
                ref_data_uris.append(f"data:{mime};base64,{encoded}")

        size_map = {"9:16": "1440x2560", "16:9": "2560x1440", "1:1": "2048x2048"}
        payload: dict[str, object] = {
            "model": endpoint,
            "prompt": (
                f"Cinema-grade commercial keyframe still photograph, ratio {request.aspect_ratio}, "
                f"strictly preserve subject consistency from reference images, zero text or watermark. "
                f"Scene: {request.prompt}"
            ),
            "size": size_map.get(request.aspect_ratio, "2K"),
            "response_format": "url",
            "watermark": False,
        }
        if len(ref_data_uris) == 1:
            payload["image"] = ref_data_uris[0]
        elif len(ref_data_uris) > 1:
            payload["image"] = ref_data_uris

        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        url = "https://ark.cn-beijing.volces.com/api/v3/images/generations"
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()
            data_list = body.get("data") or []
            if not data_list:
                raise RuntimeError(f"Seedream 未返回图像结果: {body}")
            first = data_list[0]
            out_path = self.storage.allocate_path(
                "frames", ".png", prefix=f"{request.shot_id}_sd_v{request.version}"
            )
            if first.get("url"):
                dl = await client.get(first["url"])
                dl.raise_for_status()
                out_path.write_bytes(dl.content)
            elif first.get("b64_json"):
                out_path.write_bytes(base64.b64decode(first["b64_json"]))
            else:
                raise RuntimeError("Seedream 返回数据缺少图像地址")

        return KeyframeResult(
            image_path=out_path,
            image_url=self.storage.to_public_url(out_path),
            provider_id=self.provider_id,
            cost_cny=self.price_per_image_cny,
        )
