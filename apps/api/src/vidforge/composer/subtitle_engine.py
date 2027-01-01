"""程序化字级高亮卡点字幕引擎（ASS 字幕脚本生成 + 自动 libass 探测与 Pillow 逐词渲染兜底）。

设计目标：
    严禁视频大模型自行渲染画面文字；统一由代码层根据镜头时长与口播节拍切分字词，
    生成带 ``\\kf`` 橙金渐变高亮的 ASS 字幕文件，若宿主机 FFmpeg 编译包含 ``ass`` 滤镜
    则直接硬件级烧录，否则无缝降级为逐词高亮透明 PNG 时间轴叠层，确保任意环境零报错。
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from vidforge.composer.graphics import load_font
from vidforge.domain.schemas import ShotSpec

_ASS_FILTER_SUPPORTED: bool | None = None


@dataclass
class TimedWord:
    """单个字词片段在镜头内的相对起止时间（秒）。"""

    text: str
    start_sec: float
    end_sec: float
    centiseconds: int


def tokenize_caption_words(text: str) -> list[str]:
    """将中英文混排短句切分为符合口播停顿习惯的词组块（2-3 汉字或英文单词）。"""

    clean = re.sub(r"\s+", " ", text.strip())[:48]
    if not clean:
        return []

    tokens: list[str] = []
    # 分离英文单词/数字与连续中文块
    for part in re.findall(r"[A-Za-z0-9][A-Za-z0-9._+-]*|[\u4e00-\u9fff]+|[^\s\w]", clean):
        if re.fullmatch(r"[\u4e00-\u9fff]+", part):
            idx = 0
            n = len(part)
            while idx < n:
                rem = n - idx
                step = 2 if rem in (2, 4) else min(3, rem)
                tokens.append(part[idx : idx + step])
                idx += step
        elif part.strip():
            tokens.append(part)
    return tokens or [clean]


def allocate_word_timings(text: str, start_sec: float, duration_sec: float) -> list[TimedWord]:
    """按字符权重把单镜时长均匀切分到每个词块，供卡拉 OK 字级高亮使用。"""

    words = tokenize_caption_words(text)
    if not words:
        return []
    usable_dur = max(0.4, duration_sec - 0.12)
    weights = [max(1, len(w)) for w in words]
    total_weight = sum(weights)

    timed: list[TimedWord] = []
    cursor = start_sec + 0.04
    for word, w in zip(words, weights, strict=True):
        seg = usable_dur * (w / total_weight)
        end = cursor + seg
        timed.append(
            TimedWord(
                text=word,
                start_sec=round(cursor, 2),
                end_sec=round(end, 2),
                centiseconds=max(5, int(round(seg * 100))),
            )
        )
        cursor = end
    return timed


def _format_ass_time(seconds: float) -> str:
    total_cs = max(0, int(round(seconds * 100)))
    hours = total_cs // 360000
    minutes = (total_cs % 360000) // 6000
    secs = (total_cs % 6000) // 100
    cs = total_cs % 100
    return f"{hours}:{minutes:02d}:{secs:02d}.{cs:02d}"


def _escape_ass_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def build_karaoke_ass_content(
    shots: list[ShotSpec],
    width: int,
    height: int,
    *,
    style: str = "karaoke_ass",
) -> str:
    """生成完整的 ASS v4+ 字级高亮字幕文件内容，可写入磁盘供烧录或随成片包对外导出。"""

    font_size = max(28, width // 19)
    margin_v = int(height * 0.13) if style == "karaoke_ass" else int(height * 0.06)
    # ASS 颜色为 &HAABBGGRR：橙金高亮 #F97316 -> &H001673F9
    primary = "&H001673F9" if style == "karaoke_ass" else "&H00FFFFFF"
    secondary = "&H00FFFFFF"
    outline = "&H0018181B"
    back = "&HAA141418"
    border_style = 3 if style == "cinema_bar" else 1

    header = "\n".join(
        [
            "[Script Info]",
            "Title: vidforge Generated Subtitles",
            "ScriptType: v4.00+",
            f"PlayResX: {width}",
            f"PlayResY: {height}",
            "ScaledBorderAndShadow: yes",
            "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Default,PingFang SC,{font_size},{primary},{secondary},{outline},{back},"
            f"-1,0,0,0,100,100,0,0,{border_style},3,1,2,36,36,{margin_v},1",
            "",
            "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
    )

    events: list[str] = []
    cursor = 0.0
    for shot in shots:
        if not shot.video_path:
            continue
        start = cursor
        end = cursor + shot.duration_sec
        cursor = end
        raw_text = (shot.subtitle_text or shot.title).strip()
        if not raw_text:
            continue
        words = allocate_word_timings(raw_text, start, shot.duration_sec)
        if style == "karaoke_ass" and words:
            karaoke_line = "".join(f"{{\\kf{w.centiseconds}}}{_escape_ass_text(w.text)}" for w in words)
        else:
            karaoke_line = _escape_ass_text(raw_text)
        events.append(
            f"Dialogue: 0,{_format_ass_time(start)},{_format_ass_time(max(start + 0.1, end - 0.05))},"
            f"Default,,0,0,0,,{karaoke_line}"
        )
    return header + "\n" + "\n".join(events) + "\n"


async def ffmpeg_supports_ass_filter() -> bool:
    """探测当前宿主机 FFmpeg 是否内置 libass 字幕滤镜并缓存探测结果。"""

    global _ASS_FILTER_SUPPORTED
    if _ASS_FILTER_SUPPORTED is not None:
        return _ASS_FILTER_SUPPORTED
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg",
            "-hide_banner",
            "-filters",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await proc.communicate()
        text = stdout.decode(errors="ignore")
        _ASS_FILTER_SUPPORTED = bool(re.search(r"\bass\b", text))
    except Exception:
        _ASS_FILTER_SUPPORTED = False
    return _ASS_FILTER_SUPPORTED


def render_karaoke_step_png(
    output_path: Path,
    width: int,
    height: int,
    *,
    words: list[str],
    active_index: int,
) -> Path:
    """Pillow 逐词高亮透明 PNG 渲染器（当宿主机 FFmpeg 无 libass 时的零故障兜底）。"""

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_font(max(24, width // 21))

    # 计算每个词宽度与总宽度
    gap = 6
    widths: list[int] = []
    max_h = 0
    for w in words:
        bb = draw.textbbox((0, 0), w, font=font)
        widths.append(int(bb[2] - bb[0]))
        max_h = max(max_h, int(bb[3] - bb[1]))

    total_w = sum(widths) + gap * max(0, len(words) - 1)
    pad_x = 28
    pad_y = 14
    box_w = min(width - 48, total_w + pad_x * 2)
    box_h = max_h + pad_y * 2
    x0 = (width - box_w) // 2
    y0 = height - int(height * 0.16) - box_h

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=18,
        fill=(18, 18, 22, 220),
        outline=(255, 255, 255, 45),
        width=2,
    )

    cur_x = x0 + max(pad_x, (box_w - total_w) // 2)
    text_y = y0 + (box_h - max_h) // 2 - 2
    for idx, (word, w_px) in enumerate(zip(words, widths, strict=True)):
        if idx == active_index:
            draw.rounded_rectangle(
                [cur_x - 6, text_y - 4, cur_x + w_px + 6, text_y + max_h + 6],
                radius=8,
                fill=(249, 115, 22, 235),
            )
            fill = (255, 255, 255, 255)
        elif idx < active_index:
            fill = (253, 186, 116, 255)
        else:
            fill = (244, 244, 245, 230)
        draw.text((cur_x, text_y), word, font=font, fill=fill)
        cur_x += w_px + gap

    img.save(output_path, format="PNG")
    return output_path
