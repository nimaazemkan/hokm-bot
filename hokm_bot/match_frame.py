"""قاب نتیجه‌ی بازی: عکس/نام چهار بازیکن، دو تیم و امتیاز."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from .champion import _circle_avatar, _fa, _load_fonts

W, H = 1200, 1200
BG = (11, 17, 35)
PANEL = (24, 33, 59)
GOLD = (255, 202, 74)
BLUE = (107, 177, 255)
WHITE = (246, 247, 251)
MUTED = (166, 178, 201)


def _fit(font, text: str, max_width: int, min_size: int = 18):
    """Shrink long Persian names to fit their own avatar column."""
    if font is None:
        return None
    try:
        for size in range(font.size, min_size - 1, -2):
            candidate = font.font_variant(size=size)
            if candidate.getlength(_fa(text)) <= max_width:
                return candidate
    except Exception:
        pass
    return font


def build_match_frame(
    team_a: list[dict],
    team_b: list[dict],
    score_text: str,
    date_text: str,
    state_text: str,
    winner: str | None,
) -> bytes:
    """Return a square PNG. Each player dict has name and optional photo bytes."""
    _, fonts = _load_fonts()
    f_title, f_name, f_score = fonts if fonts else (None, None, None)
    canvas = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(canvas)

    # Soft vertical color wash and framed team cards.
    for y in range(H):
        t = y / H
        col = (int(17 - 7*t), int(27 - 12*t), int(52 - 18*t))
        draw.line((0, y, W, y), fill=col)
    draw.rounded_rectangle((34, 36, W-34, H-36), radius=42,
                           outline=(64, 81, 118), width=4)

    if f_title:
        draw.text((W//2, 100), _fa("نتیجه‌ی بازی"), font=f_title,
                  fill=GOLD, anchor="mm")
    if f_score:
        sw, sh = 440, 112
        sx, sy = (W-sw)//2, 162
        draw.rounded_rectangle((sx, sy, sx+sw, sy+sh), radius=30,
                               fill=(33, 45, 75), outline=GOLD, width=4)
        draw.text((W//2, sy+sh//2), _fa(score_text), font=f_score,
                  fill=WHITE, anchor="mm")

    cards = [(48, team_a, "تیم الف", "a"), (W-48-520, team_b, "تیم ب", "b")]
    card_y, card_h, card_w = 310, 690, 520
    for x, team, title, side in cards:
        is_win = winner == side
        is_draw = winner is None
        accent = GOLD if is_win else (BLUE if is_draw else (101, 116, 145))
        draw.rounded_rectangle((x, card_y, x+card_w, card_y+card_h), radius=34,
                               fill=PANEL, outline=accent, width=5)
        if f_name:
            draw.text((x+card_w//2, card_y+66), _fa(title), font=f_name,
                      fill=accent, anchor="mm")
            if is_draw:
                label = "مساوی"
            else:
                label = "برنده" if is_win else "بازنده"
            draw.text((x+card_w//2, card_y+118), _fa(label), font=f_name,
                      fill=WHITE, anchor="mm")

        centers = (x+155, x+365)
        avatar_y, diameter = card_y+340, 190
        for idx, player in enumerate(team[:2]):
            cx = centers[idx]
            avatar = _circle_avatar(player.get("photo"), player.get("name", "؟"), diameter)
            canvas.paste(avatar.convert("RGB"),
                         (cx-diameter//2, avatar_y-diameter//2),
                         avatar.getchannel("A"))
            ImageDraw.Draw(canvas).ellipse(
                (cx-diameter//2-5, avatar_y-diameter//2-5,
                 cx+diameter//2+5, avatar_y+diameter//2+5),
                outline=accent, width=7)
            name = player.get("name", "")
            font = _fit(f_name, name, 195)
            if font:
                ImageDraw.Draw(canvas).text((cx, card_y+485), _fa(name),
                    font=font, fill=WHITE, anchor="mm")

        score = score_text.split(" بر ")
        if len(score) == 2:
            own_score = score[0] if side == "a" else score[1]
            own_score = score[1] if side == "b" else own_score
            if f_name:
                ImageDraw.Draw(canvas).text((x+card_w//2, card_y+590),
                    _fa(f"امتیاز {own_score}"), font=f_name, fill=MUTED, anchor="mm")

    if f_name:
        draw = ImageDraw.Draw(canvas)
        draw.text((W//2, 1060), _fa(date_text), font=f_name, fill=WHITE, anchor="mm")
        draw.text((W//2, 1115), _fa(state_text), font=f_name, fill=MUTED, anchor="mm")
        draw.text((W//2, 1160), _fa("باشگاه حکم بازان میانه"), font=f_name,
                  fill=GOLD, anchor="mm")

    out = BytesIO()
    canvas.save(out, format="PNG", optimize=True)
    return out.getvalue()
