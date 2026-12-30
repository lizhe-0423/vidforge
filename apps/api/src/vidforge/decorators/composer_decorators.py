"""视频后期合成装饰器链。

执行顺序（从底层拼接到最终交付）：
    ``BaseFFmpegComposer`` -> ``HudShellDecorator`` -> ``SubtitleOverlayDecorator``
    -> ``AudioNormalizeDecorator`` -> ``MatrixVariantDecorator``。
所有文字与交互界面均在代码层叠加渲染，杜绝视频大模型直接生成文字引发的乱码问题。
"""

from __future__ import annotations

from vidforge.composer.base import RenderArtifact, RenderContext, VideoComposer
from vidforge.composer.ffmpeg_composer import run_ffmpeg
from vidforge.composer.graphics import render_hud_shell_overlay, render_subtitle_overlay
from vidforge.domain.schemas import VariantOutput
from vidforge.providers.local_studio import _dimensions


class ComposerDecorator(VideoComposer):
    """Base Decorator for stacking deterministic video post-processing layers."""

    def __init__(self, wrapped: VideoComposer) -> None:
        self._wrapped = wrapped


class HudShellDecorator(ComposerDecorator):
    """Adds crisp programmatic REC frame overlay via Pillow PNG + FFmpeg overlay."""

    async def render(self, ctx: RenderContext) -> RenderArtifact:
        artifact = await self._wrapped.render(ctx)
        if not ctx.enable_hud_shell:
            return artifact

        width, height = _dimensions(ctx.aspect_ratio)
        hud_png = ctx.storage.allocate_path("frames", ".png", prefix=f"{ctx.project_id}_hud_ov")
        render_hud_shell_overlay(
            hud_png,
            width,
            height,
            header="REC LIVE STUDIO",
            title=ctx.title,
            pip_box=None,
        )

        out_path = ctx.storage.allocate_path("renders", ".mp4", prefix=f"{ctx.project_id}_hud")
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(artifact.master_path),
            "-i",
            str(hud_png),
            "-filter_complex",
            "[0:v][1:v]overlay=0:0,format=yuv420p[v]",
            "-map",
            "[v]",
            "-map",
            "0:a",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(out_path),
        ]
        await run_ffmpeg(cmd)
        artifact.master_path = out_path
        artifact.master_url = ctx.storage.to_public_url(out_path)
        return artifact


class SubtitleOverlayDecorator(ComposerDecorator):
    """Burns crisp timed per-shot rounded subtitle pills programmatically (zero garbled AI text)."""

    async def render(self, ctx: RenderContext) -> RenderArtifact:
        artifact = await self._wrapped.render(ctx)
        if not ctx.burn_subtitles:
            return artifact

        width, height = _dimensions(ctx.aspect_ratio)
        overlay_inputs: list[tuple[str, float, float]] = []
        cursor = 0.0
        for idx, shot in enumerate(ctx.shots, start=1):
            if not shot.video_path:
                continue
            start = cursor
            end = cursor + shot.duration_sec
            cursor = end
            text = (shot.subtitle_text or shot.title).strip()
            if not text:
                continue
            png_path = ctx.storage.allocate_path("frames", ".png", prefix=f"{ctx.project_id}_sub{idx}")
            render_subtitle_overlay(png_path, width, height, text)
            overlay_inputs.append((str(png_path), start, max(start + 0.1, end - 0.05)))

        if not overlay_inputs:
            return artifact

        cmd: list[str] = ["ffmpeg", "-y", "-i", str(artifact.master_path)]
        for png_file, _start, _end in overlay_inputs:
            cmd.extend(["-i", png_file])

        chain_parts: list[str] = []
        prev = "[0:v]"
        for i, (_png_file, start, end) in enumerate(overlay_inputs, start=1):
            out_label = f"[v{i}]"
            chain_parts.append(
                f"{prev}[{i}:v]overlay=0:0:enable='between(t,{start:.2f},{end:.2f})'{out_label}"
            )
            prev = out_label

        out_path = ctx.storage.allocate_path("renders", ".mp4", prefix=f"{ctx.project_id}_sub")
        cmd.extend(
            [
                "-filter_complex",
                ";".join(chain_parts),
                "-map",
                prev,
                "-map",
                "0:a",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        )
        await run_ffmpeg(cmd)
        artifact.master_path = out_path
        artifact.master_url = ctx.storage.to_public_url(out_path)
        return artifact


class AudioNormalizeDecorator(ComposerDecorator):
    """标准化响度至社媒目标值（-14 LUFS），并支持按氛围混入柔和背景配乐。"""

    BGM_FREQS: dict[str, tuple[int, int]] = {
        "upbeat": (261, 392),
        "cinematic": (146, 220),
        "tech": (220, 330),
    }

    async def render(self, ctx: RenderContext) -> RenderArtifact:
        artifact = await self._wrapped.render(ctx)
        out_path = ctx.storage.allocate_path("renders", ".mp4", prefix=f"{ctx.project_id}_master")
        mood = (ctx.bgm_mood or "none").lower()
        if mood in self.BGM_FREQS:
            f1, f2 = self.BGM_FREQS[mood]
            dur = max(2.0, artifact.duration_sec)
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(artifact.master_path),
                "-f",
                "lavfi",
                "-t",
                f"{dur:.2f}",
                "-i",
                f"sine=frequency={f1}:sample_rate=44100",
                "-f",
                "lavfi",
                "-t",
                f"{dur:.2f}",
                "-i",
                f"sine=frequency={f2}:sample_rate=44100",
                "-filter_complex",
                (
                    "[1:a][2:a]amix=inputs=2:duration=shortest,lowpass=f=600,volume=0.035[bgm];"
                    "[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2,"
                    "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
                ),
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        else:
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(artifact.master_path),
                "-c:v",
                "copy",
                "-af",
                "loudnorm=I=-14:TP=-1.5:LRA=11",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(out_path),
            ]
        await run_ffmpeg(cmd)
        artifact.master_path = out_path
        artifact.master_url = ctx.storage.to_public_url(out_path)
        return artifact


class MatrixVariantDecorator(ComposerDecorator):
    """Generates deduplicated matrix variants via micro color, crop, and fingerprint shifts."""

    VARIANT_PROFILES = [
        ("主推标准版", "eq=brightness=0.01:saturation=1.03", "标准色调与独立编码指纹"),
        (
            "暖色高饱版",
            "eq=brightness=0.02:contrast=1.04:saturation=1.10,"
            "crop=trunc(iw*0.98/2)*2:trunc(ih*0.98/2)*2,"
            "scale=trunc(iw/0.98/2)*2:trunc(ih/0.98/2)*2",
            "微暖增艳并微裁画面",
        ),
        (
            "冷峻质感版",
            "eq=brightness=-0.01:contrast=1.06:saturation=0.94,"
            "crop=trunc(iw*0.97/2)*2:trunc(ih*0.97/2)*2,"
            "scale=trunc(iw/0.97/2)*2:trunc(ih/0.97/2)*2",
            "微冷高对比并微裁画面",
        ),
        ("轻快节拍版", "setpts=0.96*PTS,eq=saturation=1.06", "轻快提速并刷新帧序列"),
        ("胶片柔和版", "eq=gamma=1.04:contrast=0.97:saturation=1.05", "柔和色调并重编码指纹"),
    ]

    async def render(self, ctx: RenderContext) -> RenderArtifact:
        artifact = await self._wrapped.render(ctx)
        variants: list[VariantOutput] = []

        count = max(1, min(10, ctx.variant_count))
        for idx in range(1, count + 1):
            label, vf_expr, note = self.VARIANT_PROFILES[(idx - 1) % len(self.VARIANT_PROFILES)]
            var_path = ctx.storage.allocate_path("variants", ".mp4", prefix=f"{ctx.project_id}_v{idx}")
            cmd = [
                "ffmpeg",
                "-y",
                "-i",
                str(artifact.master_path),
                "-vf",
                f"{vf_expr},format=yuv420p",
                "-metadata",
                f"comment=vidforge_variant_{idx}_{ctx.project_id}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-c:a",
                "aac",
                "-movflags",
                "+faststart",
                str(var_path),
            ]
            await run_ffmpeg(cmd)
            variants.append(
                VariantOutput(
                    variant_index=idx,
                    label=f"变体 {idx} · {label}",
                    video_url=ctx.storage.to_public_url(var_path),
                    file_path=str(var_path),
                    duration_sec=artifact.duration_sec,
                    fingerprint_note=note,
                )
            )

        artifact.variants = variants
        return artifact


def build_composer_chain(base: VideoComposer) -> VideoComposer:
    """Compose post-processing pipeline: MatrixVariant -> AudioNorm -> Subtitle -> HudShell -> Base."""

    chained: VideoComposer = HudShellDecorator(base)
    chained = SubtitleOverlayDecorator(chained)
    chained = AudioNormalizeDecorator(chained)
    chained = MatrixVariantDecorator(chained)
    return chained
