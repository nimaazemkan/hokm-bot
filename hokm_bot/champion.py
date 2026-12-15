"""
ساخت «پوستر قهرمان» برای تیم برنده هر دست.
پیش‌فرض: ترکیب عکس پروفایل برنده‌ها روی پس‌زمینه طلایی (PIL)
اختیاری: اگر OPENAI_API_KEY ست بشه، خروجی با هوش مصنوعی استایل قهرمانی می‌گیره.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageOps

from .config import CHAMPION_BG, OPENAI_API_KEY
from .utils import fa_num, shape_fa

SIZE = 1024
GOLD = (255, 201, 60)
GOLD_DARK = (176, 132, 20)
CREAM = (255, 245, 220)
DARK = (18, 22, 46)


def _fa(text: str) -> str:
    """متن آماده رسم؛ اگر Pillow با raqm باشد متن خام درست رندر می‌شود."""
    return shape_fa(text)


def _load_fonts():
    from .config import FONT_BOLD, FONT_REGULAR
    from .charts import ensure_font
    ensure_font()
    regular = FONT_REGULAR if FONT_REGULAR.exists() else None
    bold = FONT_BOLD if FONT_BOLD.exists() else regular
    if regular is None:
        return None, None
    try:
        from PIL import ImageFont
        f_reg = ImageFont.truetype(str(regular), 44)
        f_bold = ImageFont.truetype(str(bold), 64)
        f_small = ImageFont.truetype(str(regular), 34)
        f_score = ImageFont.truetype(str(bold), 72)
        return f_reg, (f_bold, f_small, f_score)
    except Exception:
        return None, None


def _circle_avatar(photo: bytes | None, name: str, diameter: int) -> Image.Image:
    """عکس دایره‌ای با حلقه طلایی؛ اگر عکس نبود، بوم اولیه حرف اسم."""
    d = diameter
    if photo:
        img = Image.open(__import__("io").BytesIO(photo)).convert("RGB")
        img = ImageOps.fit(img, (d, d), method=Image.LANCZOS,
                           centering=(0.5, 0.35))
    else:
        # بدون عکس: بوم ساده با حرف اول نام
        from PIL import ImageFont
        img = Image.new("RGB", (d, d), (45, 55, 110))
        draw = ImageDraw.Draw(img)
        try:
            f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                                   int(d * 0.42))
        except Exception:
            f = ImageFont.load_default()
        draw.text((d / 2, d / 2), (name or "؟")[:1], font=f, fill=GOLD, anchor="mm")

    # ماسک دایره‌ای
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
    out = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)

    # حلقه طلایی
    ring = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse((0, 0, d - 1, d - 1), outline=GOLD, width=max(6, d // 34))
    rd.ellipse((3, 3, d - 4, d - 4), outline=GOLD_DARK, width=3)
    out = Image.alpha_composite(out, ring)
    return out


def _draw_crown(draw: ImageDraw.ImageDraw, cx: int, top: int, w: int, h: int) -> None:
    """تاج ساده طلایی با چند ضلعی."""
    pts = [
        (cx - w // 2, top + h), (cx - w // 2, top + int(h * 0.45)),
        (cx - w // 4, top + int(h * 0.72)), (cx, top),
        (cx + w // 4, top + int(h * 0.72)), (cx + w // 2, top + int(h * 0.45)),
        (cx + w // 2, top + h),
    ]
    draw.polygon(pts, fill=GOLD, outline=GOLD_DARK)
    # نگین‌ها
    r = max(5, w // 14)
    for x in (cx - w // 2, cx, cx + w // 2):
        y = top + (int(h * 0.45) if x != cx else 0)
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(230, 80, 80), outline=GOLD_DARK)
    # نوار پایین تاج
    draw.rectangle((cx - w // 2, top + h - max(8, h // 5), cx + w // 2, top + h),
                   fill=GOLD_DARK)


def build_poster(
    winners: list[dict],          # [{"name": str, "photo": bytes|None}, ...]
    score_text: str,              # مثلاً «۷ بر ۳»
    date_text: str,               # مثلاً «۱۴۰۴/۰۹/۱۸»
    out_path: Path,
) -> Path:
    """
    ترکیب عکس برنده‌ها در یک پوستر قهرمان ۱۰۲۴×۱۰۲۴.
    winners: حداکثر ۲ نفر (تیم برنده).
    """
    _, fonts = _load_fonts()
    f_bold, f_small, f_score = fonts if fonts else (None, None, None)

    # ── پس‌زمینه ──
    if CHAMPION_BG.exists():
        bg = Image.open(CHAMPION_BG).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)
    else:
        bg = Image.new("RGBA", (SIZE, SIZE), (*DARK, 255))
    # تیره‌سازی ملایم پایین برای خوانایی متن
    shade = Image.new("L", (1, SIZE), 0)
    for y in range(SIZE):
        shade.putpixel((0, y), int(150 * max(0, (y - SIZE * 0.55) / (SIZE * 0.45))))
    shade = shade.resize((SIZE, SIZE))
    bg = Image.composite(Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 255)), bg, shade)

    draw = ImageDraw.Draw(bg)

    # ── تاج + عنوان ──
    _draw_crown(draw, SIZE // 2, 46, 190, 130)
    if f_bold:
        title = _fa("قهرمان این دست")
        draw.text((SIZE // 2, 235), title, font=f_bold, fill=GOLD, anchor="mm",
                  stroke_width=3, stroke_fill=DARK)

    # ── آواتارهای برنده ──
    dia = 330
    cy = 520
    xs = [SIZE // 2 - 195, SIZE // 2 + 195] if len(winners) > 1 else [SIZE // 2]
    for x, w in zip(xs, winners):
        avatar = _circle_avatar(w.get("photo"), w.get("name", "؟"), dia)
        bg.alpha_composite(avatar, (x - dia // 2, cy - dia // 2))
        if f_small:
            draw = ImageDraw.Draw(bg)
            draw.text((x, cy + dia // 2 + 44), _fa(w.get("name", "")),
                      font=f_small, fill=CREAM, anchor="mm",
                      stroke_width=2, stroke_fill=DARK)

    # ── امتیاز در پلاک طلایی ──
    if f_score:
        pill_w, pill_h = 360, 110
        px, py = SIZE // 2 - pill_w // 2, 760
        draw.rounded_rectangle((px, py, px + pill_w, py + pill_h),
                               radius=26, fill=GOLD, outline=GOLD_DARK, width=5)
        draw.text((SIZE // 2, py + pill_h // 2 - 4), _fa(score_text),
                  font=f_score, fill=DARK, anchor="mm")

    # ── تاریخ + پاورقی (بدون ایموجی؛ فونت متن ایموجی نداره) ──
    if f_small:
        draw.text((SIZE // 2, 915), _fa(date_text),
                  font=f_small, fill=CREAM, anchor="mm")
        draw.text((SIZE // 2, 975), _fa("باشگاه حکم"),
                  font=f_small, fill=GOLD, anchor="mm")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(out_path, "PNG")
    return out_path


async def maybe_ai_enhance(src: Path, out_path: Path) -> Path:
    """
    اختیاری: تبدیل پوستر به استایل حرفه‌ای قهرمان با هوش مصنوعی.
    اگر کلید نباشه یا خطا بخوره، همان پوستر محلی برمی‌گردد.
    """
    if not OPENAI_API_KEY:
        return src
    try:
        import openai  # باید جداگانه نصب شود: pip install openai
    except ImportError:
        return src

    def _call() -> Optional[Path]:
        try:
            client = openai.OpenAI(api_key=OPENAI_API_KEY)
            with open(src, "rb") as f:
                result = client.images.edit(
                    model="gpt-image-1",
                    image=f,
                    prompt=(
                        "Transform this poster into an epic cinematic champion "
                        "celebration poster: dramatic golden light rays, confetti, "
                        "heroic atmosphere, keep the two people, the crown, the "
                        "score plaque and all Persian text exactly as they are."
                    ),
                    size="1024x1024",
                )
            import base64
            out_path.write_bytes(base64.b64decode(result.data[0].b64_json))
            return out_path
        except Exception:
            return None

    enhanced = await asyncio.to_thread(_call)
    return enhanced or src
