from __future__ import annotations

import asyncio
from pathlib import Path

from vidforge.composer.base import RenderArtifact, RenderContext, VideoComposer
from vidforge.providers.local_studio import _dimensions


async def run_ffmpeg(cmd: list[str]) -> None:
    """异步执行 FFmpeg 子进程，非零退出时抛出可读错误。"""

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg render error: {stderr.decode(errors='ignore')[-500:]}")


async def probe_video_qa(video_path: Path) -> dict[str, object]:
    """借鉴 OpenMontage 后置自检：用 ffprobe 校验成片流完整性、分辨率、时长与音轨状态。"""

    if not video_path.exists():
        return {"passed": False, "notes": "输出文件不存在"}
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,width,height,r_frame_rate:format=duration,size",
        "-of",
        "json",
        str(video_path),
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, _ = await proc.communicate()
    if proc.returncode != 0:
        return {"passed": False, "notes": "ffprobe 校验失败"}

    import json

    try:
        info = json.loads(stdout.decode(errors="ignore"))
    except json.JSONDecodeError:
        return {"passed": False, "notes": "无法解析媒体封装信息"}

    streams = info.get("streams") or []
    fmt = info.get("format") or {}
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    duration = round(float(fmt.get("duration") or 0.0), 2)
    size_mb = round(int(fmt.get("size") or video_path.stat().st_size) / (1024 * 1024), 2)
    width = int(v_stream.get("width") or 0) if v_stream else 0
    height = int(v_stream.get("height") or 0) if v_stream else 0
    passed = bool(v_stream and width >= 256 and height >= 256 and duration > 0.5)
    return {
        "passed": passed,
        "resolution": f"{width}x{height}",
        "has_audio": has_audio,
        "duration_sec": duration,
        "file_size_mb": size_mb,
        "notes": "音视频流与封装自检通过" if passed else "视频流异常或时长不足",
    }


async def extract_last_frame(video_path: Path, output_path: Path) -> Path | None:
    """毫秒级抽取视频最后一帧为 PNG，用于长片「上一镜尾帧 → 下一镜首帧」连续接力。"""

    if not video_path.exists():
        return None
    cmd = [
        "ffmpeg",
        "-y",
        "-sseof",
        "-0.12",
        "-i",
        str(video_path),
        "-update",
        "1",
        "-frames:v",
        "1",
        str(output_path),
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()
    return output_path if output_path.exists() else None


class BaseFFmpegComposer(VideoComposer):
    """Normalizes disparate AI and real clips to uniform specs and concatenates cleanly."""

    async def render(self, ctx: RenderContext) -> RenderArtifact:
        width, height = _dimensions(ctx.aspect_ratio)
        ready_shots = [s for s in ctx.shots if s.video_path and Path(s.video_path).exists()]
        if not ready_shots:
            raise RuntimeError("当前分镜尚未生成任何可合成的视频片段")

        normalized_files: list[Path] = []
        total_duration = 0.0

        for idx, shot in enumerate(ready_shots, start=1):
            assert shot.video_path is not None
            norm_path = ctx.storage.allocate_path("renders", ".mp4", prefix=f"{ctx.project_id}_n{idx}")
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},fps=30,format=yuv420p"
            )
            has_tts = (
                ctx.use_tts_audio
                and ctx.audio_mix_mode != "native_only"
                and bool(shot.audio_path)
                and Path(shot.audio_path or "").exists()
            )
            has_audio = await self._has_audio_stream(Path(shot.video_path))
            if has_tts and shot.audio_path and has_audio and ctx.audio_mix_mode == "mix":
                # 双轨混音：保留视频原生 ASMR 与环境机械音效，同时清晰叠加配音人声
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(shot.video_path),
                    "-i",
                    str(shot.audio_path),
                    "-t",
                    f"{shot.duration_sec:.2f}",
                    "-vf",
                    vf,
                    "-filter_complex",
                    (
                        "[0:a]aformat=sample_rates=44100:channel_layouts=stereo,volume=0.62[orig];"
                        "[1:a]aformat=sample_rates=44100:channel_layouts=stereo,apad,volume=1.12[tts];"
                        "[orig][tts]amix=inputs=2:duration=first:dropout_transition=2[aout]"
                    ),
                    "-map",
                    "0:v:0",
                    "-map",
                    "[aout]",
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
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    str(norm_path),
                ]
            elif has_tts and shot.audio_path:
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(shot.video_path),
                    "-i",
                    str(shot.audio_path),
                    "-t",
                    f"{shot.duration_sec:.2f}",
                    "-vf",
                    vf,
                    "-af",
                    "apad,volume=1.15",
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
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
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    str(norm_path),
                ]
            elif has_audio:
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(shot.video_path),
                    "-t",
                    f"{shot.duration_sec:.2f}",
                    "-vf",
                    vf,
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
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    str(norm_path),
                ]
            else:
                cmd = [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(shot.video_path),
                    "-f",
                    "lavfi",
                    "-t",
                    f"{shot.duration_sec:.2f}",
                    "-i",
                    "anullsrc=r=44100:cl=stereo",
                    "-t",
                    f"{shot.duration_sec:.2f}",
                    "-vf",
                    vf,
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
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
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    str(norm_path),
                ]
            await run_ffmpeg(cmd)
            normalized_files.append(norm_path)
            total_duration += shot.duration_sec

        concat_list = ctx.storage.allocate_path("renders", ".txt", prefix=f"{ctx.project_id}_list")
        concat_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in normalized_files),
            encoding="utf-8",
        )

        master_path = ctx.storage.allocate_path("renders", ".mp4", prefix=f"{ctx.project_id}_base")
        concat_cmd = [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(master_path),
        ]
        await run_ffmpeg(concat_cmd)

        return RenderArtifact(
            master_path=master_path,
            master_url=ctx.storage.to_public_url(master_path),
            duration_sec=round(total_duration, 2),
        )

    async def _has_audio_stream(self, path: Path) -> bool:
        proc = await asyncio.create_subprocess_exec(
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=codec_type",
            "-of",
            "csv=p=0",
            str(path),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        return bool(stdout.decode(errors="ignore").strip())
