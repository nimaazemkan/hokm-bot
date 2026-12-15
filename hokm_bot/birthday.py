"""کارت تبریک تولد (با Pillow) — هم‌خانواده‌ی پوستر قهرمان."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from .champion import (
    CREAM, DARK, GOLD, GOLD_DARK, SIZE, _circle_avatar, _draw_crown, _load_fonts,
)
from .config import CHAMPION_BG
from .utils import fa_num, shape_fa


def _fa(text) -> str:
    return shape_fa(text)


def _draw_cake(draw: ImageDraw.ImageDraw, cx: int, top: int, w: int) -> None:
    """کیک تولد ساده با شمع، برای تزئین کارت."""
    h = int(w * 0.42)
    # طبقه پایین
    draw.rounded_rectangle((cx - w // 2, top + h // 3, cx + w // 2, top + h),
                           radius=10, fill=(240, 200, 150), outline=GOLD_DARK, width=4)
    # طبقه بالا
    draw.rounded_rectangle((cx - w // 2 + w // 8, top, cx + w // 2 - w // 8, top + h // 2),
                           radius=10, fill=(250, 225, 190), outline=GOLD_DARK, width=4)
    # شمع‌ها
    candle_h = int(h * 0.55)
    for i, dx in enumerate((-w // 5, 0, w // 5)):
        x = cx + dx
        draw.rectangle((x - 4, top - candle_h, x + 4, top + 2),
                       fill=(230, 120, 120) if i % 2 else (120, 170, 230))
        # شعله
        draw.ellipse((x - 7, top - candle_h - 14, x + 7, top - candle_h),
                     fill=(255, 190, 60))


def build_birthday_card(
    name: str,
    age: int,
    photo: bytes | None,
    out_path: Path,
    from_name: str,
) -> Path:
    """کارت تبریک ۱۰۲۴×۱۰۲۴ با عکس و اسم و سن و امضای سازنده."""
    _, fonts = _load_fonts()
    f_bold, f_small, f_score = fonts if fonts else (None, None, None)

    if CHAMPION_BG.exists():
        bg = Image.open(CHAMPION_BG).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)
    else:
        bg = Image.new("RGBA", (SIZE, SIZE), (*DARK, 255))

    # تیره‌سازی ملایم پایین
    shade = Image.new("L", (1, SIZE), 0)
    for y in range(SIZE):
        shade.putpixel((0, y), int(150 * max(0, (y - SIZE * 0.52) / (SIZE * 0.48))))
    bg = Image.composite(Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 255)), bg,
                         shade.resize((SIZE, SIZE)))

    draw = ImageDraw.Draw(bg)
    _draw_crown(draw, SIZE // 2, 40, 150, 100)

    if f_bold:
        draw.text((SIZE // 2, 205), _fa("تولدت مبارک"),
                  font=f_bold, fill=GOLD, anchor="mm",
                  stroke_width=3, stroke_fill=DARK)

    # آواتار
    dia = 270
    cy = 395
    avatar = _circle_avatar(photo, name, dia)
    bg.alpha_composite(avatar, (SIZE // 2 - dia // 2, cy - dia // 2))
    draw = ImageDraw.Draw(bg)

    # اسم و سن (زیر آواتار)
    if f_small:
        draw.text((SIZE // 2, cy + dia // 2 + 50), _fa(name),
                  font=f_small, fill=CREAM, anchor="mm",
                  stroke_width=2, stroke_fill=DARK)
        if age and age < 120:
            draw.text((SIZE // 2, cy + dia // 2 + 104),
                      _fa(f"{fa_num(age)} ساله شدی!"),
                      font=f_small, fill=GOLD, anchor="mm",
                      stroke_width=2, stroke_fill=DARK)

    # کیک (پایین‌تر تا با متن‌ها تلاقی نکند)
    _draw_cake(draw, SIZE // 2, 742, 200)

    if f_small:
        draw.text((SIZE // 2, 888), _fa("با آرزوی بهترین‌ها برایت"),
                  font=f_small, fill=CREAM, anchor="mm")
        draw.text((SIZE // 2, 938), _fa(f"از طرف {from_name}"),
                  font=f_small, fill=GOLD, anchor="mm")
        draw.text((SIZE // 2, 982), _fa("باشگاه حکم بازان میانه"),
                  font=f_small, fill=CREAM, anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(out_path, "PNG")
    return out_path
