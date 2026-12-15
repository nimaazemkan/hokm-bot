"""
چرخه‌ی تأیید نتایج توسط مدیر.
هر نتیجه‌ای که بازیکنان ثبت می‌کنند ابتدا «در انتظار» می‌ماند،
برای مدیر فرستاده می‌شود و فقط بعد از تأیید او وارد آمار می‌شود.
"""
from __future__ import annotations

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from . import texts
from .config import ADMIN_ID
from .db import db
from .utils import fa_date, fa_num

from datetime import date


def _names(users: dict, *ids: int) -> str:
    return " + ".join(users[i].first_name if i in users else "؟" for i in ids)


def game_card(game: dict, users: dict) -> str:
    """متن خلاصه‌ی یک بازی برای نمایش به مدیر."""
    a = _names(users, game["team_a_p1"], game["team_a_p2"])
    b = _names(users, game["team_b_p1"], game["team_b_p2"])
    sa, sb = game["score_a"], game["score_b"]
    if sa > sb:
        winner, score = a, f"{fa_num(sa)} بر {fa_num(sb)}"
    elif sb > sa:
        winner, score = b, f"{fa_num(sb)} بر {fa_num(sa)}"
    else:
        winner, score = "🤝 مساوی", f"{fa_num(sa)} بر {fa_num(sb)}"
    try:
        d = fa_date(date.fromisoformat(game["played_at"][:10]))
    except ValueError:
        d = fa_num(game["played_at"][:10])
    by = users[game["recorded_by"]].first_name if game["recorded_by"] in users else "؟"
    return texts.GAME_CARD.format(a=a, b=b, score=score, winner=winner,
                                  date=d, by=by)


def review_kb(game_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ تأیید", callback_data=f"adm:ok:{game_id}"),
        InlineKeyboardButton(text="❌ رد", callback_data=f"adm:no:{game_id}"),
    ]])


async def users_map() -> dict:
    return {u.telegram_id: u for u in await db.list_users()}


async def notify_admin_new_game(bot: Bot, game_id: int) -> bool:
    """کارت بازی را با دکمه‌های تأیید/رد برای مدیر می‌فرستد."""
    game = await db.get_game(game_id)
    if game is None:
        return False
    users = await users_map()
    text = (f"{texts.ADMIN_NEW_GAME}\n\n"
            f"{game_card(game, users)}\n\n"
            f"{texts.ADMIN_HINT}")
    try:
        await bot.send_message(ADMIN_ID, text, reply_markup=review_kb(game_id))
        return True
    except Exception:
        # مثلاً مدیر هنوز ربات را استارت نکرده
        return False


async def notify_players(bot: Bot, game: dict, approved: bool) -> None:
    """به هر چهار بازیکن نتیجه‌ی تأیید/رد را خبر می‌دهد."""
    users = await users_map()
    a = _names(users, game["team_a_p1"], game["team_a_p2"])
    b = _names(users, game["team_b_p1"], game["team_b_p2"])
    sa, sb = game["score_a"], game["score_b"]
    if sa > sb:
        winner, score = a, f"{fa_num(sa)} بر {fa_num(sb)}"
    elif sb > sa:
        winner, score = b, f"{fa_num(sb)} بر {fa_num(sa)}"
    else:
        winner, score = "🤝 مساوی", f"{fa_num(sa)} بر {fa_num(sb)}"

    if approved:
        body = texts.NOTIF_APPROVED_PLAYER.format(a=a, b=b, score=score, winner=winner)
    else:
        body = texts.ADMIN_REJECTED_USERS

    players = {game["team_a_p1"], game["team_a_p2"],
               game["team_b_p1"], game["team_b_p2"]}
    for uid in players:
        if uid == ADMIN_ID:
            continue
        try:
            if approved and uid == game["recorded_by"]:
                await bot.send_message(
                    uid, body,
                    reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                        [InlineKeyboardButton(
                            text=texts.BTN_POSTER,
                            callback_data=f"rec:poster:{game['id']}")],
                        [InlineKeyboardButton(
                            text=texts.BTN_FANTASY,
                            callback_data=f"rec:fantasy:{game['id']}")],
                    ]))
            else:
                await bot.send_message(uid, body)
        except Exception:
            continue
