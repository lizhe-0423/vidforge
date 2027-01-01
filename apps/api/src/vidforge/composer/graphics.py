from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/Hiragino Sans GB.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_subtitle_overlay(
    output_path: Path,
    width: int,
    height: int,
    text: str,
) -> Path:
    """Render a crisp, rounded frosted subtitle pill as a transparent RGBA PNG."""

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_font(max(24, width // 22))
    clean = text.strip()[:42]
    bbox = draw.textbbox((0, 0), clean, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    pad_x = 28
    pad_y = 14
    box_w = min(width - 64, text_w + pad_x * 2)
    box_h = text_h + pad_y * 2
    x0 = (width - box_w) // 2
    y0 = height - int(height * 0.16) - box_h

    draw.rounded_rectangle(
        [x0, y0, x0 + box_w, y0 + box_h],
        radius=18,
        fill=(24, 24, 27, 210),
        outline=(249, 115, 22, 220),
        width=2,
    )
    tx = x0 + (box_w - text_w) // 2
    ty = y0 + (box_h - text_h) // 2 - 2
    draw.text((tx, ty), clean, font=font, fill=(255, 255, 255, 255))
    img.save(output_path, format="PNG")
    return output_path


def render_shot_overlay(
    output_path: Path,
    width: int,
    height: int,
    *,
    tag: str,
    headline: str,
    accent: tuple[int, int, int] = (249, 115, 22),
) -> Path:
    """Render a clean studio title & framing overlay PNG."""

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Subtle inset studio frame
    draw.rounded_rectangle(
        [32, 32, width - 32, height - 32],
        radius=26,
        outline=(255, 255, 255, 55),
        width=2,
    )

    tag_font = load_font(max(18, width // 34))
    tag_bbox = draw.textbbox((0, 0), tag, font=tag_font)
    tw = tag_bbox[2] - tag_bbox[0]
    th = tag_bbox[3] - tag_bbox[1]
    draw.rounded_rectangle(
        [52, 52, 52 + tw + 30, 52 + th + 18],
        radius=12,
        fill=(*accent, 230),
    )
    draw.text((67, 60), tag, font=tag_font, fill=(255, 255, 255, 255))

    title_font = load_font(max(30, width // 17))
    title_clean = headline.strip()[:26]
    hb = draw.textbbox((0, 0), title_clean, font=title_font)
    hw = hb[2] - hb[0]
    hh = hb[3] - hb[1]
    draw.rounded_rectangle(
        [(width - hw) // 2 - 28, (height - hh) // 2 - 22, (width + hw) // 2 + 28, (height + hh) // 2 + 22],
        radius=20,
        fill=(15, 23, 42, 165),
        outline=(255, 255, 255, 70),
        width=2,
    )
    draw.text(
        ((width - hw) // 2, (height - hh) // 2 - 4),
        title_clean,
        font=title_font,
        fill=(255, 255, 255, 255),
    )
    img.save(output_path, format="PNG")
    return output_path


def render_cinema_bar_subtitle(
    output_path: Path,
    width: int,
    height: int,
    text: str,
) -> Path:
    """渲染影院级底部半透明横条宽银幕字幕 PNG。"""

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    bar_h = max(72, int(height * 0.11))
    y0 = height - bar_h - int(height * 0.04)
    draw.rectangle([0, y0, width, y0 + bar_h], fill=(10, 12, 18, 195))
    draw.line([(0, y0), (width, y0)], fill=(249, 115, 22, 190), width=2)
    font = load_font(max(24, width // 22))
    clean = text.strip()[:44]
    bb = draw.textbbox((0, 0), clean, font=font)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    draw.text(((width - tw) // 2, y0 + (bar_h - th) // 2 - 2), clean, font=font, fill=(255, 255, 255, 255))
    img.save(output_path, format="PNG")
    return output_path


def render_hud_shell_overlay(
    output_path: Path,
    width: int,
    height: int,
    *,
    header: str,
    title: str,
    pip_box: tuple[int, int, int, int] | None = None,
    theme: str = "parts_shop",
) -> Path:
    """渲染程序化交互壳叠层 PNG，支持三大高转化商业主题（严禁大模型手画界面文字）。

    Themes:
        - ``parts_shop``：阿维塔《零件商店》同款（顶部 REC 扫描条 + 瞄准框 + 底部 4 格零件货架）；
        - ``gta_radar``：游戏互动 HUD（左上任务目标卡 + 右上通缉/能量星级 + 左下霓虹小地图）；
        - ``tech_spec``：海外工业与售后培训风（顶部遥测条 + 右侧标尺刻度 + 底部巡检进度条）。
    """

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if theme == "gta_radar":
        # 左上任务目标弹窗
        card_w = min(width - 56, max(280, int(width * 0.56)))
        draw.rounded_rectangle(
            [28, 28, 28 + card_w, 112],
            radius=14,
            fill=(15, 23, 42, 220),
            outline=(250, 204, 21, 220),
            width=2,
        )
        small_font = load_font(max(16, width // 38))
        title_font = load_font(max(20, width // 28))
        draw.text((44, 40), "MISSION ACTIVE", font=small_font, fill=(250, 204, 21, 255))
        draw.text((44, 68), title[:22], font=title_font, fill=(255, 255, 255, 255))

        # 右上星级能量条
        star_x0 = max(28 + card_w + 16, width - 196)
        draw.rounded_rectangle(
            [star_x0, 28, width - 28, 84],
            radius=12,
            fill=(15, 23, 42, 205),
            outline=(255, 255, 255, 65),
            width=2,
        )
        for i in range(4):
            cx = star_x0 + 24 + i * 32
            col = (250, 204, 21, 255) if i < 3 else (148, 163, 184, 140)
            draw.ellipse([cx - 9, 47, cx + 9, 65], fill=col)

        # 左下科技小地图雷达框
        radar_w = max(136, int(width * 0.24))
        radar_h = max(92, int(radar_w * 0.68))
        ry0 = height - radar_h - 32
        draw.rounded_rectangle(
            [28, ry0, 28 + radar_w, ry0 + radar_h],
            radius=12,
            fill=(15, 23, 42, 215),
            outline=(56, 189, 248, 220),
            width=3,
        )
        draw.line([(28, ry0 + radar_h // 2), (28 + radar_w, ry0 + radar_h // 2)], fill=(56, 189, 248, 80), width=1)
        draw.line([(28 + radar_w // 2, ry0), (28 + radar_w // 2, ry0 + radar_h)], fill=(56, 189, 248, 80), width=1)
        draw.ellipse(
            [28 + radar_w // 2 - 7, ry0 + radar_h // 2 - 7, 28 + radar_w // 2 + 7, ry0 + radar_h // 2 + 7],
            fill=(249, 115, 22, 255),
        )
        img.save(output_path, format="PNG")
        return output_path

    if theme == "tech_spec":
        # 工业与售后培训遥测壳：顶部参数栏 + 右侧精密标尺 + 底部步骤进度条
        draw.rounded_rectangle(
            [24, 24, width - 24, 86],
            radius=12,
            fill=(12, 18, 28, 220),
            outline=(56, 189, 248, 210),
            width=2,
        )
        tag_font = load_font(max(18, width // 34))
        draw.text((44, 44), f"SPEC LAB  |  {title[:22]}", font=tag_font, fill=(125, 211, 252, 255))

        # 右侧毫米刻度尺
        rx = width - 34
        for idx, y in enumerate(range(120, height - 120, 24)):
            tick_len = 16 if idx % 4 == 0 else 8
            draw.line([(rx - tick_len, y), (rx, y)], fill=(125, 211, 252, 165), width=2)

        # 底部结构巡检进度条
        bar_y = height - 54
        draw.rounded_rectangle(
            [28, bar_y, width - 28, bar_y + 24],
            radius=10,
            fill=(12, 18, 28, 215),
            outline=(56, 189, 248, 160),
            width=2,
        )
        fill_w = int((width - 64) * 0.68)
        draw.rounded_rectangle(
            [32, bar_y + 4, 32 + fill_w, bar_y + 20],
            radius=6,
            fill=(56, 189, 248, 220),
        )
        img.save(output_path, format="PNG")
        return output_path

    # 默认 parts_shop：阿维塔《零件商店》同款交互壳
    draw.rounded_rectangle(
        [28, 28, width - 28, 92],
        radius=16,
        fill=(15, 23, 42, 220),
        outline=(52, 211, 153, 210),
        width=2,
    )
    draw.ellipse([48, 52, 64, 68], fill=(239, 68, 68, 255))
    header_font = load_font(max(20, width // 30))
    draw.text((76, 48), header[:28], font=header_font, fill=(52, 211, 153, 255))

    # 四角取景准星
    corner = 26
    for cx, cy, dx, dy in [
        (36, 114, 1, 1),
        (width - 36, 114, -1, 1),
        (36, height - 120, 1, -1),
        (width - 36, height - 120, -1, -1),
    ]:
        draw.line([(cx, cy), (cx + dx * corner, cy)], fill=(52, 211, 153, 210), width=3)
        draw.line([(cx, cy), (cx, cy + dy * corner)], fill=(52, 211, 153, 210), width=3)

    if pip_box is not None:
        px, py, pw, ph = pip_box
        draw.rounded_rectangle(
            [px - 6, py - 6, px + pw + 6, py + ph + 6],
            radius=18,
            outline=(52, 211, 153, 230),
            width=4,
        )
        card_y = py + ph + 28
        card_h = min(170, height - card_y - 36)
    else:
        card_h = 92
        card_y = height - card_h - 28

    if card_h > 64:
        draw.rounded_rectangle(
            [28, card_y, width - 28, card_y + card_h],
            radius=18,
            fill=(15, 23, 42, 225),
            outline=(52, 211, 153, 165),
            width=2,
        )
        title_font = load_font(max(20, width // 28))
        draw.text((48, card_y + 14), title[:24], font=title_font, fill=(255, 255, 255, 255))
        slot_count = 4
        slot_w = (width - 96 - (slot_count - 1) * 10) // slot_count
        slot_y = card_y + card_h - 38
        slot_labels = ["CORE", "DRIVE", "SHELL", "PACK"]
        slot_font = load_font(max(13, width // 46))
        for i in range(slot_count):
            sx = 48 + i * (slot_w + 10)
            active = i == 0
            fill_col = (52, 211, 153, 150) if active else (255, 255, 255, 32)
            draw.rounded_rectangle(
                [sx, slot_y, sx + slot_w, slot_y + 24],
                radius=7,
                fill=fill_col,
                outline=(52, 211, 153, 220) if active else (255, 255, 255, 50),
                width=1,
            )
            draw.text((sx + 10, slot_y + 4), slot_labels[i], font=slot_font, fill=(255, 255, 255, 240))

    img.save(output_path, format="PNG")
    return output_path


def render_cta_card(
    output_path: Path,
    width: int,
    height: int,
    *,
    badge: str,
    headline: str,
) -> Path:
    """Render a crisp dark studio CTA end card as PNG."""

    img = Image.new("RGBA", (width, height), (24, 24, 27, 255))
    draw = ImageDraw.Draw(img)

    card_x0 = 44
    card_x1 = width - 44
    card_y0 = height // 2 - 120
    card_y1 = height // 2 + 120

    draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=28,
        fill=(39, 39, 42, 255),
        outline=(249, 115, 22, 235),
        width=3,
    )

    badge_font = load_font(max(18, width // 32))
    bb = draw.textbbox((0, 0), badge, font=badge_font)
    bw = bb[2] - bb[0]
    draw.rounded_rectangle(
        [(width - bw) // 2 - 18, card_y0 + 34, (width + bw) // 2 + 18, card_y0 + 72],
        radius=12,
        fill=(249, 115, 22, 240),
    )
    draw.text(((width - bw) // 2, card_y0 + 42), badge, font=badge_font, fill=(255, 255, 255, 255))

    head_font = load_font(max(26, width // 20))
    clean = headline.strip()[:24]
    hb = draw.textbbox((0, 0), clean, font=head_font)
    hw = hb[2] - hb[0]
    draw.text(
        ((width - hw) // 2, card_y0 + 114),
        clean,
        font=head_font,
        fill=(255, 255, 255, 255),
    )
    img.save(output_path, format="PNG")
    return output_path


def _wrap_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    max_lines: int = 2,
) -> list[str]:
    clean = text.strip()
    if not clean:
        return []
    lines: list[str] = []
    buf = ""
    for ch in clean:
        trial = buf + ch
        bb = draw.textbbox((0, 0), trial, font=font)
        if (bb[2] - bb[0]) <= max_width or not buf:
            buf = trial
        else:
            lines.append(buf)
            buf = ch
            if len(lines) >= max_lines:
                break
    if buf and len(lines) < max_lines:
        lines.append(buf)
    return lines


def render_carousel_slide_card(
    base_image_path: Path,
    output_path: Path,
    *,
    page_index: int,
    total_pages: int,
    role: str,
    headline: str,
    body: str,
) -> Path:
    """在底图上通过代码层叠加高质感杂志风图文排版（零模型错字乱码）。"""

    base = Image.open(base_image_path).convert("RGBA")
    width, height = base.size
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 底部柔和渐变暗幕保证文字高对比清晰可读
    grad_start = int(height * 0.50)
    for y in range(grad_start, height):
        ratio = (y - grad_start) / max(1, height - grad_start)
        alpha = int(218 * (ratio**1.35))
        draw.line([(0, y), (width, y)], fill=(12, 13, 18, alpha))

    # 顶部轻量页码角标与定位标签
    pad = max(24, width // 22)
    pill_font = load_font(max(16, width // 42))
    page_badge = f"{page_index} / {total_pages}"
    pb = draw.textbbox((0, 0), page_badge, font=pill_font)
    pw, ph = pb[2] - pb[0], pb[3] - pb[1]
    draw.rounded_rectangle(
        [width - pad - pw - 24, pad, width - pad, pad + ph + 14],
        radius=999,
        fill=(15, 23, 42, 175),
    )
    draw.text(
        (width - pad - pw - 12, pad + 6),
        page_badge,
        font=pill_font,
        fill=(255, 255, 255, 240),
    )

    if role.strip():
        rb = draw.textbbox((0, 0), role.strip()[:10], font=pill_font)
        rw, rh = rb[2] - rb[0], rb[3] - rb[1]
        draw.rounded_rectangle(
            [pad, pad, pad + rw + 24, pad + rh + 14],
            radius=999,
            fill=(249, 115, 22, 225),
        )
        draw.text((pad + 12, pad + 6), role.strip()[:10], font=pill_font, fill=(255, 255, 255, 255))

    # 底部主标题与补充要点
    max_text_w = width - pad * 2
    head_font = load_font(max(26, width // 18))
    body_font = load_font(max(18, width // 30))

    head_lines = _wrap_text(draw, headline, head_font, max_text_w, max_lines=2)
    body_lines = _wrap_text(draw, body, body_font, max_text_w, max_lines=2)

    head_lh = int(max(34, width // 14))
    body_lh = int(max(24, width // 22))
    total_text_h = len(head_lines) * head_lh + (len(body_lines) * body_lh + 10 if body_lines else 0)
    cursor_y = height - pad - total_text_h

    for line in head_lines:
        draw.text((pad, cursor_y), line, font=head_font, fill=(255, 255, 255, 255))
        cursor_y += head_lh

    if body_lines:
        cursor_y += 6
        for line in body_lines:
            draw.text((pad, cursor_y), line, font=body_font, fill=(228, 228, 234, 235))
            cursor_y += body_lh

    composed = Image.alpha_composite(base, overlay).convert("RGB")
    composed.save(output_path, format="PNG")
    return output_path
