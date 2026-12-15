"""
جدول سکه‌ها به‌صورت عکس: عکس پروفایل هر بازیکن کنار نام و موجودی سکه.
یک تصویر واحد و قابل‌اشتراک‌گذاری در گروه.
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .champion import _fa, _load_fonts
from .utils import fa_num

W = 900
HEADER = 180
ROW_H = 116
FOOTER = 116
PAD = 40

BG_TOP = (18, 24, 48)
BG_BOTTOM = (9, 12, 26)
PANEL = (26, 33, 62)
GOLD = (255, 201, 60)
SILVER = (198, 208, 224)
BRONZE = (206, 140, 84)
CREAM = (245, 246, 252)
MUTED = (150, 160, 190)
GREEN = (86, 214, 132)
RED = (255, 108, 108)

# کش عکس‌ها (برای اینکه هر بار دوباره دانلود نشود)
_PHOTO_CACHE: dict[str, bytes] = {}


def _gradient(h: int) -> Image.Image:
    img = Image.new("RGB", (W, h), BG_BOTTOM)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(BG_TOP[i] * (1 - t) + BG_BOTTOM[i] * t) for i in range(3))
        draw.line((0, y, W, y), fill=c)
    return img


def _ring_avatar(photo: bytes | None, name: str, d: int,
                 ring: tuple[int, int, int]) -> Image.Image:
    """عکس دایره‌ای با حلقه‌ی رنگی؛ بدون عکس: حرف اول نام."""
    if photo:
        try:
            img = Image.open(io.BytesIO(photo)).convert("RGB")
            img = ImageOps.fit(img, (d, d), method=Image.LANCZOS,
                               centering=(0.5, 0.35))
        except Exception:
            photo = None
    if not photo:
        img = Image.new("RGB", (d, d), (44, 54, 100))
        dr = ImageDraw.Draw(img)
        _, fonts = _load_fonts()
        font = None
        try:
            from PIL import ImageFont
            from .config import FONT_BOLD
            if FONT_BOLD.exists():
                font = ImageFont.truetype(str(FONT_BOLD), int(d * 0.45))
        except Exception:
            font = None
        letter = (name.strip()[:1] or "؟")
        if font:
            dr.text((d // 2, d // 2), _fa(letter), font=font,
                    fill=CREAM, anchor="mm")
        else:
            dr.ellipse((d // 3, d // 3, d * 2 // 3, d * 2 // 3), fill=CREAM)

    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
    out = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)

    ring_w = 6
    dr = ImageDraw.Draw(out)
    dr.ellipse((0, 0, d - 1, d - 1), outline=ring, width=ring_w)
    return out


async def _fetch_photo(bot, file_id: str | None) -> bytes | None:
    if not file_id:
        return None
    if file_id in _PHOTO_CACHE:
        return _PHOTO_CACHE[file_id]
    try:
        buf = io.BytesIO()
        await bot.download(file_id, destination=buf)
        data = buf.getvalue()
        _PHOTO_CACHE[file_id] = data
        return data
    except Exception:
        return None


async def build_coin_board(
    bot,
    rows: list[tuple[dict, int]],     # [(user_like, coins), ...] مرتب‌شده
    out_path: Path,
    max_rows: int = 12,
) -> Path:
    """
    ساخت عکس جدول سکه‌ها.
    rows: لیست (کاربر، سکه) از بیشترین به کمترین.
    """
    rows = rows[:max_rows]
    height = HEADER + ROW_H * len(rows) + FOOTER
    canvas = _gradient(height).convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    _, fonts = _load_fonts()
    f_title, f_small, f_score = fonts if fonts else (None, None, None)
    from PIL import ImageFont
    from .config import FONT_BOLD, FONT_REGULAR

    try:
        f_head = ImageFont.truetype(str(FONT_BOLD), 52) if FONT_BOLD.exists() else f_title
        f_name = ImageFont.truetype(str(FONT_BOLD), 34) if FONT_BOLD.exists() else f_small
        f_coin = ImageFont.truetype(str(FONT_BOLD), 38) if FONT_BOLD.exists() else f_score
        f_rank = ImageFont.truetype(str(FONT_BOLD), 30) if FONT_BOLD.exists() else f_small
        f_sub = ImageFont.truetype(str(FONT_REGULAR), 24) if FONT_REGULAR.exists() else f_small
    except Exception:
        f_head = f_title
        f_name = f_coin = f_rank = f_sub = f_small

    # ── سرصفحه ──
    draw.text((W // 2, HEADER // 2 + 6), _fa("جدول سکه‌ها"),
              font=f_head, fill=GOLD, anchor="mm",
              stroke_width=3, stroke_fill=(10, 12, 24))
    if f_sub:
        draw.text((W // 2, HEADER - 34), _fa("هر برد +۲۵۰   |   هر باخت −۲۵۰"),
                  font=f_sub, fill=MUTED, anchor="mm")
    draw.line((PAD, HEADER - 6, W - PAD, HEADER - 6), fill=(70, 80, 120), width=2)

    # ── ردیف‌ها ──
    max_abs = max((abs(c) for _, c in rows), default=1) or 1

    for i, (u, coins) in enumerate(rows):
        top = HEADER + i * ROW_H
        cy = top + ROW_H // 2

        # پنل ردیف
        panel = Image.new("RGBA", (W - 2 * PAD, ROW_H - 14), PANEL + (255,))
        draw.rounded_rectangle((PAD, top + 7, W - PAD, top + ROW_H - 7),
                               radius=22, fill=PANEL if i % 2 == 0 else (22, 28, 54))
        # نوار طلایی کوچک سمت راست برای رتبه‌های اول
        rank_colors = [GOLD, SILVER, BRONZE]
        ring = rank_colors[i] if i < 3 else (86, 96, 132)

        # آواتار
        d = 76
        photo = await _fetch_photo(bot, getattr(u, "photo_file_id", None))
        name = getattr(u, "first_name", str(u))
        full = getattr(u, "full_name", name)
        av = _ring_avatar(photo, name, d, ring)
        canvas.alpha_composite(av, (W - PAD - d - 22, cy - d // 2))

        # رتبه (سمت راست‌ترین)
        rank_text = fa_num(i + 1)
        draw.ellipse((W - PAD - d - 22 - 52, cy - 22, W - PAD - d - 22 - 8, cy + 22),
                     fill=(14, 18, 36), outline=ring, width=3)
        draw.text((W - PAD - d - 22 - 30, cy), rank_text, font=f_rank,
                  fill=ring, anchor="mm")

        # نام (چپ آواتار)
        name_x = W - PAD - d - 90
        draw.text((name_x, cy - 12), _fa(full), font=f_name, fill=CREAM, anchor="rm")

        # سکه (سمت چپ کادر)
        color = GREEN if coins > 0 else (RED if coins < 0 else MUTED)
        # عدد را شپـ‌نمی‌کنیم تا علامت مثبت/منفی سرِ جای درست بماند
        sign = "+" if coins > 0 else ("−" if coins < 0 else "")
        coin_text = fa_num(abs(coins))
        pill_w = 168
        px0 = PAD + 18
        draw.rounded_rectangle((px0, cy - 26, px0 + pill_w, cy + 26),
                               radius=18, fill=(12, 16, 32), outline=color, width=3)
        # علامت را جدا می‌کشیم تا جای‌گیری‌اش قطعی باشد (bidi روی عدد اثر نکند)
        if sign:
            draw.text((px0 + 22, cy - 8), sign, font=f_coin, fill=color,
                      anchor="lm")
        draw.text((px0 + pill_w // 2 + (10 if sign else 0), cy - 8),
                  coin_text, font=f_coin, fill=color, anchor="mm")

        # نوار نسبت، داخل پیل
        bar_w = int((abs(coins) / max_abs) * (pill_w - 20))
        if bar_w > 4:
            draw.rounded_rectangle(
                (px0 + 10, cy + 10, px0 + 10 + bar_w, cy + 18),
                radius=4, fill=color)

    # ── پاورقی ──
    fy = height - FOOTER // 2
    draw.text((W // 2, fy - 20), _fa("باشگاه حکم بازان میانه"),
              font=f_sub, fill=GOLD, anchor="mm")
    if rows:
        leader, top_coins = rows[0]
        lead_name = getattr(leader, "first_name", "")
        draw.text((W // 2, fy + 26),
                  _fa(f"صدرنشین: {lead_name} با {fa_num(top_coins)} سکه"),
                  font=f_sub, fill=MUTED, anchor="mm")

    canvas = canvas.convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "PNG", optimize=True)
    return out_path
