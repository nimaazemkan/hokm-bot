"""
پنل کاربر و جدول سکه‌ها.
هر بازیکن یک پنل شخصی دارد: موجودی سکه، رتبه، آمار و میان‌بُرها.
"""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery, FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup, Message,
)

from .. import texts
from ..coinboard import build_coin_board
from ..coins import coin_icon
from ..config import ADMIN_ID
from ..db import db, leaderboard, user_stats
from ..keyboards import charts_menu_kb, main_menu
from ..utils import fa_money, fa_num

router = Router()
log = logging.getLogger("hokm.panel")


# ── جدول سکه‌ها ───────────────────────────────────────────
async def build_coins_text(uid: int | None = None) -> str:
    balances = await db.coin_balances()
    users = await db.list_users()
    if not balances:
        return texts.COINS_EMPTY

    ranked = sorted(
        ((u, balances.get(u.telegram_id, 0)) for u in users),
        key=lambda x: (-x[1], x[0].first_name),
    )
    lines = [texts.COINS_TITLE]
    for i, (u, coins) in enumerate(ranked, 1):
        medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(i, f"{fa_num(i)}.")
        who = f"<b>{u.full_name}</b>"
        if uid and u.telegram_id == uid:
            who = f"👉 {who} 👈"
        lines.append(f"{medal} {coin_icon(coins)} {who} — <code>{fa_money(coins)}</code> تومان")
    return "\n".join(lines)


async def send_coin_board(bot, target, uid: int) -> None:
    """جدول سکه‌ها را به‌صورت یک عکس می‌فرستد؛ اگر نشد، متن."""
    import tempfile
    from pathlib import Path

    users = await db.list_users()
    balances = await db.coin_balances()
    if not balances or not users:
        await target.answer(texts.COINS_EMPTY)
        return

    ranked = sorted(users, key=lambda u: -balances.get(u.telegram_id, 0))
    rows = [(u, balances.get(u.telegram_id, 0)) for u in ranked]
    out = Path(tempfile.gettempdir()) / "hokm_board" / "coin_board.png"
    try:
        await build_coin_board(bot, rows, out)
        leader, top = rows[0]
        caption = (
            f"💰 <b>جدول حساب‌ها</b> — {fa_num(len(rows))} بازیکن\n"
            f"🥇 صدرنشین: <b>{leader.full_name}</b> با <b>{fa_money(top)}</b> تومان\n\n"
            "هر برد <b>+۲۵۰</b> برای هر نفر | هر باخت <b>−۲۵۰</b>"
        )
        await target.answer_photo(FSInputFile(out), caption=caption)
    except Exception as e:
        log.warning("ساخت عکس جدول ناموفق: %s", e)
        await target.answer(await build_coins_text(uid))


@router.message(F.text == texts.MENU_COINS)
@router.message(Command("coins"))
async def menu_coins(msg: Message, state: FSMContext) -> None:
    await state.clear()
    if await db.get_user(msg.from_user.id) is None:
        await msg.answer(texts.NOT_REGISTERED)
        return
    await send_coin_board(msg.bot, msg, msg.from_user.id)


# ── پنل من ────────────────────────────────────────────────
def panel_kb(uid: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="💰 حساب من", callback_data="panel:coins"),
         InlineKeyboardButton(text="🏆 جدول حساب‌ها", callback_data="panel:board")],
        [InlineKeyboardButton(text="📊 آمار کامل", callback_data="panel:stats"),
         InlineKeyboardButton(text="⚔️ رو در رو", callback_data="panel:h2h")],
        [InlineKeyboardButton(text="📈 نمودارهای من", callback_data="panel:charts"),
         InlineKeyboardButton(text="🎭 قهرمان امروز", callback_data="panel:fantasy")],
    ]
    if uid == ADMIN_ID:
        rows.append([InlineKeyboardButton(text=texts.MENU_ADMIN,
                                          callback_data="admin:open")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _panel_text(user) -> str:
    games = await db.all_games()
    balance = await db.coin_balance(user.telegram_id)
    balances = await db.coin_balances()
    users = await db.list_users()
    ranked = sorted(((u.telegram_id, balances.get(u.telegram_id, 0)) for u in users),
                    key=lambda x: (-x[1], x[0]))
    rank = next((i for i, (uid, _) in enumerate(ranked, 1)
                 if uid == user.telegram_id), 1)

    s = user_stats(games, user.telegram_id)
    if s["games"] == 0:
        body = texts.PANEL_NO_GAMES.format(name=user.first_name,
                                           coins=fa_money(balance))
    else:
        partners = s.get("partners") or {}
        best = ""
        if partners:
            best_id = max(partners, key=lambda k: partners[k]["wins"])
            u2 = next((u for u in users if u.telegram_id == best_id), None)
            if u2:
                best = f"{u2.first_name} ({fa_num(partners[best_id]['wins'])} برد)"
        body = texts.PANEL_TITLE.format(
            name=user.first_name, coins=fa_money(balance),
            rank=fa_num(rank), total=fa_num(len(users)),
            games=fa_num(s["games"]), wins=fa_num(s["wins"]),
            rate=fa_num(s["rate"]), partner=best or "—",
        )
    if user.telegram_id == ADMIN_ID:
        body += texts.PANEL_ADMIN_EXTRA
    return body


@router.message(F.text == texts.MENU_PANEL)
@router.message(Command("me"))
async def menu_panel(msg: Message, state: FSMContext) -> None:
    await state.clear()
    user = await db.get_user(msg.from_user.id)
    if user is None:
        await msg.answer(texts.NOT_REGISTERED)
        return
    await msg.answer(await _panel_text(user),
                     reply_markup=panel_kb(user.telegram_id))


# ── دکمه‌های پنل ──────────────────────────────────────────
@router.callback_query(F.data == "panel:coins")
async def panel_coins(cb: CallbackQuery) -> None:
    uid = cb.from_user.id
    balance = await db.coin_balance(uid)
    balances = await db.coin_balances()
    users = await db.list_users()
    ranked = sorted(((u.telegram_id, balances.get(u.telegram_id, 0)) for u in users),
                    key=lambda x: (-x[1], x[0]))
    rank = next((i for i, (x, _) in enumerate(ranked, 1) if x == uid), 1)

    hist = await db.coin_history(uid, 8)
    if hist:
        rows = []
        for h in hist:
            sign = "➕" if h["delta"] > 0 else "➖"
            rows.append(f"{sign} {fa_money(abs(h['delta']))} تومان — "
                        f"بازی #{fa_num(h['game_id']) if h['game_id'] else '—'}")
        history = "\n".join(rows)
    else:
        history = texts.COINS_NO_HISTORY

    await cb.message.answer(
        texts.COINS_MINE.format(coins=fa_money(balance), rank=fa_num(rank),
                                total=fa_num(len(users)), history=history),
    )
    await cb.answer()


@router.callback_query(F.data == "panel:board")
async def panel_board(cb: CallbackQuery) -> None:
    await send_coin_board(cb.bot, cb.message, cb.from_user.id)
    await cb.answer()


@router.callback_query(F.data == "panel:stats")
async def panel_stats(cb: CallbackQuery) -> None:
    user = await db.get_user(cb.from_user.id)
    if user is None:
        await cb.answer(texts.NOT_REGISTERED, show_alert=True)
        return
    games = await db.all_games()
    users = await db.list_users()
    s = user_stats(games, user.telegram_id)
    if s["games"] == 0:
        await cb.message.answer(texts.ME_NO_GAMES)
    else:
        rows = [r for r in leaderboard(games, users) if r["games"] > 0]
        rank = next((i for i, r in enumerate(rows, 1)
                     if r["user"].telegram_id == user.telegram_id), None)
        streak = s.get("best_streak", 0)
        await cb.message.answer(
            f"📊 <b>{user.full_name}</b>\n\n"
            f"🎮 بازی: {fa_num(s['games'])} | ✅ برد: {fa_num(s['wins'])} | "
            f"❌ باخت: {fa_num(s['losses'])}\n"
            f"📈 درصد برد: <b>{fa_num(s['rate'])}٪</b>\n"
            f"🔥 بهترین رشته‌ی برد: {fa_num(streak)}\n"
            f"🏆 رتبه در جدول: {fa_num(rank) if rank else '—'}",
        )
    await cb.answer()


@router.callback_query(F.data == "panel:h2h")
async def panel_h2h(cb: CallbackQuery) -> None:
    from ..keyboards import h2h_picker

    users = [u for u in await db.list_users() if u.telegram_id != cb.from_user.id]
    if not users:
        await cb.answer("هنوز بازیکن دیگری نیست.", show_alert=True)
        return
    await cb.message.answer(texts.H2H_PICK, reply_markup=h2h_picker(users, 0))
    await cb.answer()


@router.callback_query(F.data == "panel:charts")
async def panel_charts(cb: CallbackQuery) -> None:
    await cb.message.answer(texts.CHARTS_MENU, reply_markup=charts_menu_kb(cb.from_user.id))
    await cb.answer()


@router.callback_query(F.data == "panel:fantasy")
async def panel_fantasy(cb: CallbackQuery) -> None:
    """پوستر فانتزی آخرین بازی تأییدشده‌ی امروز."""
    from datetime import date as _date

    from ..fantasy import send_posters

    games = await db.all_games()
    today = _date.today().isoformat()
    todays = [g for g in games if str(g["played_at"]).startswith(today)]
    if not todays:
        await cb.answer(texts.FANTASY_NONE_TODAY, show_alert=True)
        return
    game = todays[-1]
    if int(game["score_a"]) == int(game["score_b"]):
        await cb.answer("بازی امروز مساوی بوده — پوستر ندارد", show_alert=True)
        return
    await cb.answer(texts.FANTASY_BUSY)
    users = {u.telegram_id: u for u in await db.list_users()}
    try:
        await send_posters(cb.bot, cb.message.chat.id, game, users)
    except Exception:
        await cb.message.answer("⚠️ ساخت پوستر ناموفق بود.")
