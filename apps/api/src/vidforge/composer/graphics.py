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


def render_hud_shell_overlay(
    output_path: Path,
    width: int,
    height: int,
    *,
    header: str,
    title: str,
    pip_box: tuple[int, int, int, int] | None = None,
) -> Path:
    """Render an interactive game-shop / REC HUD transparent overlay PNG."""

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Top REC bar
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

    if pip_box is not None:
        px, py, pw, ph = pip_box
        draw.rounded_rectangle(
            [px - 6, py - 6, px + pw + 6, py + ph + 6],
            radius=18,
            outline=(52, 211, 153, 230),
            width=4,
        )
        # Bottom RPG/workshop inventory card
        card_y = py + ph + 28
        card_h = min(170, height - card_y - 36)
        if card_h > 70:
            draw.rounded_rectangle(
                [28, card_y, width - 28, card_y + card_h],
                radius=20,
                fill=(15, 23, 42, 230),
                outline=(52, 211, 153, 140),
                width=2,
            )
            title_font = load_font(max(24, width // 24))
            draw.text((52, card_y + 24), title[:24], font=title_font, fill=(255, 255, 255, 255))
            # 3 inventory slot bars
            slot_w = (width - 128) // 3
            slot_y = card_y + card_h - 54
            for i in range(3):
                sx = 52 + i * (slot_w + 12)
                fill_col = (52, 211, 153, 120) if i == 1 else (255, 255, 255, 35)
                draw.rounded_rectangle(
                    [sx, slot_y, sx + slot_w, slot_y + 26],
                    radius=8,
                    fill=fill_col,
                )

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
