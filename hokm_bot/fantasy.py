"""
پوسترهای فانتزی روزانه:
  • «قهرمانان امروز» — تیم برنده در فضای طلایی افسانه‌ای
  • «امروز روز شما نبود» — تیم بازنده در فضای بارانی سرد

پس‌زمینه‌ها با هوش مصنوعی ساخته شده‌اند و در assets/img ذخیره‌اند؛
عکس واقعی بازیکنان با افکت سینمایی روی آن‌ها ترکیب می‌شود.
هیچ هزینه و هیچ کلید API لازم نیست.
"""
from __future__ import annotations

import io
import random
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from .champion import (
    _circle_avatar, _draw_crown, _fa, _load_fonts,
)
from .config import IMG_DIR
from .utils import fa_num

SIZE = 1024
GOLD = (255, 201, 60)
GOLD_DARK = (176, 132, 20)
CREAM = (255, 246, 224)
DARK = (14, 18, 38)
COLD = (176, 200, 226)
STEEL = (120, 140, 168)

WIN_BG = IMG_DIR / "fantasy_win_bg.png"
LOSS_BG = IMG_DIR / "fantasy_loss_bg.png"


# ── افکت‌ها ──────────────────────────────────────────────
def _grade(img: Image.Image, warm: bool) -> Image.Image:
    """رنگ‌بندی سینمایی: گرم/طلایی برای برنده، سرد/خاکستری برای بازنده."""
    if warm:
        img = ImageEnhance.Color(img).enhance(1.25)
        img = ImageEnhance.Contrast(img).enhance(1.08)
        img = ImageEnhance.Brightness(img).enhance(1.05)
        r, g, b = img.split()
        r = r.point(lambda v: min(255, int(v * 1.10)))
        b = b.point(lambda v: int(v * 0.92))
        return Image.merge("RGB", (r, g, b))
    img = ImageOps.grayscale(img).convert("RGB")
    img = ImageEnhance.Contrast(img).enhance(1.15)
    img = ImageEnhance.Brightness(img).enhance(0.82)
    r, g, b = img.split()
    b = b.point(lambda v: min(255, int(v * 1.25 + 14)))
    r = r.point(lambda v: int(v * 0.82))
    return Image.merge("RGB", (r, g, b))


def _confetti(layer: Image.Image, n: int = 130, seed: int = 7) -> None:
    """کاغذرنگی‌های طلایی."""
    rnd = random.Random(seed)
    draw = ImageDraw.Draw(layer)
    for _ in range(n):
        x = rnd.randint(0, SIZE)
        y = rnd.randint(0, int(SIZE * 0.85))
        w = rnd.randint(6, 16)
        h = rnd.randint(3, 8)
        color = rnd.choice([
            (255, 205, 70, 220), (255, 236, 160, 190),
            (255, 170, 40, 200), (250, 250, 235, 150),
        ])
        draw.rounded_rectangle((x, y, x + w, y + h), radius=2, fill=color)


def _rain(layer: Image.Image, n: int = 260, seed: int = 11) -> None:
    """خط‌های باران."""
    rnd = random.Random(seed)
    draw = ImageDraw.Draw(layer)
    for _ in range(n):
        x = rnd.randint(-100, SIZE)
        y = rnd.randint(0, SIZE)
        length = rnd.randint(40, 130)
        alpha = rnd.randint(28, 80)
        draw.line((x, y, x - 26, y + length),
                  fill=(200, 220, 245, alpha), width=rnd.choice([1, 2]))


def _glow(layer: Image.Image, box: tuple[int, int, int, int],
          color=(255, 190, 60)) -> None:
    """هاله‌ی نوری پشت آواتار."""
    x0, y0, x1, y1 = box
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    pad = 60
    d.ellipse((x0 - pad, y0 - pad, x1 + pad, y1 + pad),
              fill=(*color, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(45))
    layer.alpha_composite(glow)


def _vignette(img: Image.Image, strength: int = 120) -> Image.Image:
    mask = Image.new("L", (SIZE, SIZE), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((-SIZE * 0.25, -SIZE * 0.25, SIZE * 1.25, SIZE * 1.25), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(180))
    dark = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, strength))
    return Image.composite(img, Image.alpha_composite(img, dark), mask)


# ── سازنده‌ی پوستر ───────────────────────────────────────
def build_fantasy_poster(
    players: list[dict],            # [{"name": str, "photo": bytes|None}, ...]
    score_text: str,
    date_text: str,
    out_path: Path,
    kind: str = "win",              # win | loss
    score_for: str = "",            # مثل «۷ بر ۳» برای نمایش
) -> Path:
    win = kind == "win"
    bg_file = WIN_BG if win else LOSS_BG
    if bg_file.exists():
        canvas = Image.open(bg_file).convert("RGBA").resize((SIZE, SIZE),
                                                            Image.LANCZOS)
    else:
        canvas = Image.new("RGBA", (SIZE, SIZE), (*DARK, 255))

    _, fonts = _load_fonts()
    f_title, f_small, f_score = fonts if fonts else (None, None, None)

    # تیره‌سازی پایین برای خوانایی
    shade = Image.new("L", (1, SIZE), 0)
    for y in range(SIZE):
        t = max(0.0, (y - SIZE * 0.52) / (SIZE * 0.48))
        shade.putpixel((0, y), int((170 if win else 200) * t))
    canvas = Image.composite(Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 255)),
                             canvas, shade.resize((SIZE, SIZE)))

    layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    if win:
        _confetti(layer)
    else:
        _rain(layer)
    canvas.alpha_composite(layer)

    # ── تاج / نشان بالای صفحه ──
    draw = ImageDraw.Draw(canvas)
    if win:
        _draw_crown(draw, SIZE // 2, 40, 200, 132)
    else:
        # تاج شکسته و خاکستری
        broken = Image.new("RGBA", (240, 150), (0, 0, 0, 0))
        bd = ImageDraw.Draw(broken)
        _draw_crown(bd, 120, 0, 200, 132)
        px = broken.load()
        for yy in range(broken.height):
            for xx in range(broken.width):
                r, g, b, a = px[xx, yy]
                if a:
                    px[xx, yy] = (int(r * 0.45 + 40), int(g * 0.45 + 45),
                                  int(b * 0.5 + 60), int(a * 0.85))
        bd.line((120, 20, 104, 120), fill=(20, 24, 36, 235), width=7)
        broken = broken.rotate(-16, expand=True, resample=Image.BICUBIC)
        canvas.alpha_composite(broken, (SIZE // 2 - broken.width // 2, 30))

    # ── عنوان ──
    if f_title:
        title = _fa("قهرمانان این دست" if win else "امروز روز شما نبود")
        color = GOLD if win else COLD
        draw.text((SIZE // 2, 232), title, font=f_title, fill=color,
                  anchor="mm", stroke_width=3, stroke_fill=DARK)
        sub = _fa("تیم برنده" if win else "تیم بازنده")
        if f_small:
            draw.text((SIZE // 2, 288), sub, font=f_small,
                      fill=CREAM if win else STEEL, anchor="mm",
                      stroke_width=2, stroke_fill=DARK)

    # ── آواتارها ──
    dia = 320
    cy = 520
    xs = [SIZE // 2 - 195, SIZE // 2 + 195] if len(players) > 1 else [SIZE // 2]
    for x, p in zip(xs, players):
        photo = p.get("photo")
        avatar = _circle_avatar(photo, p.get("name", "؟"), dia)
        # رنگ‌بندی سینمایی روی عکس
        core = avatar.convert("RGB")
        core = _grade(core, warm=win)
        if not win:
            core = core.filter(ImageFilter.GaussianBlur(0.6))
        core = core.convert("RGBA")
        # حفظ ماسک دایره‌ای اصلی
        mask = avatar.split()[-1]
        core.putalpha(mask)
        if not win:
            core = core.rotate(-5, expand=False, resample=Image.BICUBIC)

        box = (x - dia // 2, cy - dia // 2, x + dia // 2, cy + dia // 2)
        if win:
            _glow(canvas, box)
        canvas.alpha_composite(core, (box[0], box[1]))

        d2 = ImageDraw.Draw(canvas)
        ring = GOLD if win else (90, 104, 128)
        width = 9 if win else 6
        d2.ellipse(box, outline=ring, width=width)
        if win:
            d2.ellipse(box, outline=(255, 245, 210), width=3)
            _draw_crown(d2, x, cy - dia // 2 - 58, 86, 58)
        else:
            # ترک روی حلقه
            d2.line((box[0] + 40, box[1] + 26, box[0] + 92, box[1] + 78),
                    fill=(22, 26, 40), width=6)
            d2.line((box[2] - 60, box[3] - 30, box[2] - 24, box[3] - 74),
                    fill=(22, 26, 40), width=6)

        if f_small:
            d2.text((x, cy + dia // 2 + 46), _fa(p.get("name", "")),
                    font=f_small, fill=CREAM if win else COLD,
                    anchor="mm", stroke_width=2, stroke_fill=DARK)

    # ── پلاک امتیاز ──
    if f_score and score_text:
        pill_w, pill_h = 380, 108
        px, py = SIZE // 2 - pill_w // 2, 762
        fill = GOLD if win else (58, 68, 92, 235)
        outline = GOLD_DARK if win else (108, 124, 152)
        draw.rounded_rectangle((px, py, px + pill_w, py + pill_h),
                               radius=26, fill=fill, outline=outline, width=5)
        draw.text((SIZE // 2, py + pill_h // 2 - 4), _fa(score_text),
                  font=f_score, fill=DARK if win else CREAM, anchor="mm")

    # ── پاورقی ──
    if f_small:
        draw.text((SIZE // 2, 918), _fa(date_text), font=f_small,
                  fill=CREAM if win else COLD, anchor="mm",
                  stroke_width=2, stroke_fill=DARK)
        footer = "باشگاه حکم بازان میانه" if win else "دست بعدی جبران می‌کنیم"
        draw.text((SIZE // 2, 972), _fa(footer), font=f_small,
                  fill=GOLD if win else STEEL, anchor="mm")

    canvas = _vignette(canvas, 90 if win else 140)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, "PNG", optimize=True)
    return out_path


async def build_for_game(bot, game: dict, users: dict, out_dir: Path,
                         date_text: str) -> dict[str, Path]:
    """ساخت هر دو پوستر (برنده و بازنده) برای یک بازی تأییدشده."""
    sa, sb = int(game["score_a"]), int(game["score_b"])
    if sa == sb:
        return {}
    if sa > sb:
        win_ids = (game["team_a_p1"], game["team_a_p2"])
        lose_ids = (game["team_b_p1"], game["team_b_p2"])
    else:
        win_ids = (game["team_b_p1"], game["team_b_p2"])
        lose_ids = (game["team_a_p1"], game["team_a_p2"])

    async def people(ids):
        out = []
        for uid in ids:
            u = users.get(uid)
            if u is None:
                continue
            photo = None
            if u.photo_file_id:
                try:
                    buf = io.BytesIO()
                    await bot.download(u.photo_file_id, destination=buf)
                    photo = buf.getvalue()
                except Exception:
                    photo = None
            out.append({"name": u.full_name.split()[0], "photo": photo})
        return out

    win_players = await people(win_ids)
    lose_players = await people(lose_ids)
    score = f"{fa_num(sa)} بر {fa_num(sb)}" if sa > sb else f"{fa_num(sb)} بر {fa_num(sa)}"

    out: dict[str, Path] = {}
    if win_players:
        out["win"] = build_fantasy_poster(
            win_players, f"{score} — برد", date_text,
            out_dir / f"champion_{game['id']}.png", kind="win")
    if lose_players:
        out["loss"] = build_fantasy_poster(
            lose_players, f"{score} — باخت", date_text,
            out_dir / f"defeat_{game['id']}.png", kind="loss")
    return out


async def send_posters(bot, chat_id: int, game: dict, users: dict) -> bool:
    """ساخت و ارسال هر دو پوستر فانتزی برای یک بازی تأییدشده."""
    import tempfile
    from aiogram.types import FSInputFile

    from . import texts
    from .utils import fa_date

    sa, sb = int(game["score_a"]), int(game["score_b"])
    if sa == sb:
        return False
    try:
        d = fa_date(date.fromisoformat(game["played_at"][:10]))
    except Exception:
        d = game["played_at"][:10]

    out_dir = Path(tempfile.gettempdir()) / "hokm_fantasy"
    paths = await build_for_game(bot, game, users, out_dir, d)
    if not paths:
        return False

    if sa > sb:
        win_ids = (game["team_a_p1"], game["team_a_p2"])
        lose_ids = (game["team_b_p1"], game["team_b_p2"])
    else:
        win_ids = (game["team_b_p1"], game["team_b_p2"])
        lose_ids = (game["team_a_p1"], game["team_a_p2"])

    def names_of(ids):
        return " و ".join(users[i].first_name for i in ids if i in users)

    score = f"{fa_num(sa)} بر {fa_num(sb)}" if sa > sb else f"{fa_num(sb)} بر {fa_num(sa)}"
    sent = False
    if "win" in paths:
        await bot.send_photo(chat_id, FSInputFile(paths["win"]),
                             caption=texts.FANTASY_WIN_CAPTION.format(
                                 names=names_of(win_ids), score=score))
        sent = True
    if "loss" in paths:
        await bot.send_photo(chat_id, FSInputFile(paths["loss"]),
                             caption=texts.FANTASY_LOSS_CAPTION.format(
                                 names=names_of(lose_ids), score=score))
        sent = True
    return sent
