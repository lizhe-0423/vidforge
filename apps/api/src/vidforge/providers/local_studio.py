from __future__ import annotations

import asyncio

from vidforge.composer.graphics import render_shot_overlay
from vidforge.providers.base import (
    ProviderRegistry,
    VideoGenerationRequest,
    VideoGenerationResult,
    VideoProvider,
)

PALETTES = [
    ("0x1E1B4B", "0xF97316"),
    ("0x0F172A", "0x0F766E"),
    ("0x3B0764", "0xEC4899"),
    ("0x18181B", "0xEA580C"),
    ("0x0C4A6E", "0xF59E0B"),
]


def _dimensions(aspect_ratio: str) -> tuple[int, int]:
    if aspect_ratio == "16:9":
        return 1280, 720
    if aspect_ratio == "1:1":
        return 720, 720
    return 720, 1280


@ProviderRegistry.register
class LocalStudioProvider(VideoProvider):
    """Built-in FFmpeg synthetic studio provider for zero-key end-to-end verification."""

    provider_id = "local_studio"
    display_name = "本地渲染引擎"
    vendor = "VidForge"
    tagline = "免密钥本地实拍与合成演示"
    badge = "内置"
    supports_reference_images = True
    supports_first_last_frame = True
    supports_native_audio = True
    price_per_sec_cny = 0.05

    async def generate(self, request: VideoGenerationRequest) -> VideoGenerationResult:
        width, height = _dimensions(request.aspect_ratio)
        output_path = self.storage.allocate_path("shots", ".mp4", prefix=request.shot_id)
        overlay_path = self.storage.allocate_path("frames", ".png", prefix=f"{request.shot_id}_ov")

        seed = sum(ord(c) for c in request.shot_id) + request.version * 7
        c0, c1 = PALETTES[seed % len(PALETTES)]
        freq = 320 + (seed % 5) * 45

        render_shot_overlay(
            overlay_path,
            width,
            height,
            tag=f"VIDFORGE v{request.version}",
            headline=request.title or f"Shot v{request.version}",
        )

        anchor_img = (
            request.first_frame_path
            if request.first_frame_path and request.first_frame_path.exists()
            else next((p for p in request.reference_image_paths if p.exists()), None)
        )
        if anchor_img is not None:
            ref_img = anchor_img
            frames = max(30, int(request.duration_sec * 30))
            filter_complex = (
                f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},zoompan=z='min(zoom+0.0018,1.15)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:"
                f"s={width}x{height}:fps=30[bg];"
                f"[bg][1:v]overlay=0:0,format=yuv420p[v]"
            )
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(ref_img),
                "-i",
                str(overlay_path),
                "-f",
                "lavfi",
                "-t",
                f"{request.duration_sec:.2f}",
                "-i",
                f"sine=frequency={freq}:sample_rate=44100",
                "-filter_complex",
                filter_complex,
                "-map",
                "[v]",
                "-map",
                "2:a",
                "-af",
                "volume=0.05",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "30",
                "-c:a",
                "aac",
                "-t",
                f"{request.duration_sec:.2f}",
                str(output_path),
            ]
        else:
            filter_complex = "[0:v][1:v]overlay=0:0,format=yuv420p[v]"
            cmd = [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-t",
                f"{request.duration_sec:.2f}",
                "-i",
                f"gradients=s={width}x{height}:c0={c0}:c1={c1}:speed=0.6:type=linear",
                "-i",
                str(overlay_path),
                "-f",
                "lavfi",
                "-t",
                f"{request.duration_sec:.2f}",
                "-i",
                f"sine=frequency={freq}:sample_rate=44100",
                "-filter_complex",
                filter_complex,
                "-map",
                "[v]",
                "-map",
                "2:a",
                "-af",
                "volume=0.05",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "30",
                "-c:a",
                "aac",
                "-shortest",
                str(output_path),
            ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg local render failed: {stderr.decode(errors='ignore')[-400:]}")

        return VideoGenerationResult(
            video_path=output_path,
            video_url=self.storage.to_public_url(output_path),
            provider_id=self.provider_id,
            duration_sec=request.duration_sec,
            cost_cny=round(request.duration_sec * self.price_per_sec_cny, 2),
        )
