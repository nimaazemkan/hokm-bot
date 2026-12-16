"""پنل مدیر: مدیریت بازیکنان، سکه‌ها، پیام همگانی، ریست فصل، تنظیمات."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message,
)

from .. import texts
from ..approval import game_card, review_kb, users_map
from ..coins import COIN_LOSS, COIN_WIN
from ..config import ADMIN_ID
from ..db import db
import time

from ..utils import fa_date, fa_money, fa_num

log = logging.getLogger("hokm.admin")
router = Router()


class Adm(StatesGroup):
    broadcast = State()
    coin_amount = State()


def _admin(uid: int) -> bool:
    return uid == ADMIN_ID


# ── پنل اصلی مدیر ─────────────────────────────────────────
def admin_kb(pending: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"⏳ در انتظار تأیید ({fa_num(pending)})",
                              callback_data="admin:pending")],
        [InlineKeyboardButton(text="👥 بازیکنان و حساب‌ها", callback_data="admin:players"),
         InlineKeyboardButton(text="💰 تنظیم حساب", callback_data="admin:coins")],
        [InlineKeyboardButton(text="📣 پیام همگانی", callback_data="admin:broadcast"),
         InlineKeyboardButton(text="💾 خروجی آمار", callback_data="admin:export")],
        [InlineKeyboardButton(text="🔧 بازبینی حساب‌ها", callback_data="admin:fixcoins")],
        [InlineKeyboardButton(text="♻️ ریست فصل حساب‌ها", callback_data="admin:reset")],
        [InlineKeyboardButton(text="⚙️ تنظیمات باشگاه", callback_data="admin:settings")],
        [InlineKeyboardButton(text="👤 پنل من", callback_data="panel:back")],
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def _panel_text() -> str:
    users = await db.list_users()
    games = await db.all_games()
    pending = await db.pending_games()
    moments = await db.count_moments()
    balances = await db.coin_balances()
    return texts.ADMIN_PANEL.format(
        users=fa_num(len(users)), games=fa_num(len(games)),
        pending=fa_num(len(pending)), moments=fa_num(moments),
        coins=fa_money(sum(balances.values())),
    )


@router.message(Command("admin"))
@router.message(F.text == texts.MENU_ADMIN)
async def open_admin(msg: Message, state: FSMContext) -> None:
    await state.clear()
    if not _admin(msg.from_user.id):
        await msg.answer(texts.ADMIN_ONLY_PANEL)
        return
    pending = await db.pending_games()
    await msg.answer(await _panel_text(), reply_markup=admin_kb(len(pending)))


@router.callback_query(F.data == "admin:open")
async def admin_open_cb(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    pending = await db.pending_games()
    await cb.message.answer(await _panel_text(), reply_markup=admin_kb(len(pending)))
    await cb.answer()


@router.callback_query(F.data == "panel:back")
async def back_to_panel(cb: CallbackQuery) -> None:
    user = await db.get_user(cb.from_user.id)
    if user is None:
        await cb.answer(texts.NOT_REGISTERED, show_alert=True)
        return
    from .panel import _panel_text as user_panel_text, panel_kb

    await cb.message.answer(await user_panel_text(user),
                            reply_markup=panel_kb(user.telegram_id))
    await cb.answer()


# ── در انتظار تأیید ───────────────────────────────────────
@router.callback_query(F.data == "admin:pending")
async def admin_pending(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    pending = await db.pending_games()
    if not pending:
        await cb.answer("چیزی در انتظار نیست ✅", show_alert=True)
        return
    users = await users_map()
    await cb.message.answer(texts.ADMIN_PENDING_TITLE +
                            "\n" + texts.ADMIN_PENDING_COUNT.format(n=len(pending)))
    for g in pending[:20]:
        await cb.message.answer(game_card(g, users), reply_markup=review_kb(g["id"]))
    await cb.answer()


# ── بازیکنان و سکه‌ها ─────────────────────────────────────
@router.callback_query(F.data == "admin:players")
async def admin_players(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    users = await db.list_users()
    balances = await db.coin_balances()
    if not users:
        await cb.answer("هنوز کسی ثبت‌نام نکرده.", show_alert=True)
        return
    ranked = sorted(users, key=lambda u: -balances.get(u.telegram_id, 0))
    lines = ["👥 <b>بازیکنان و حساب‌ها</b>\n"]
    for i, u in enumerate(ranked, 1):
        coins = balances.get(u.telegram_id, 0)
        lines.append(f"{i}. {u.full_name} — <code>{fa_money(coins)}</code> تومان"
                     f"  (id: {u.telegram_id})")
    await cb.message.answer("\n".join(lines))
    await cb.answer()


# ── تنظیم دستی سکه ────────────────────────────────────────
def _coin_user_kb(users) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=u.full_name, callback_data=f"admin:cuser:{u.telegram_id}")]
            for u in users]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _coin_amount_kb(uid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"+{COIN_WIN}", callback_data=f"admin:cadd:{uid}:{COIN_WIN}"),
         InlineKeyboardButton(text=f"−{COIN_LOSS}", callback_data=f"admin:cadd:{uid}:-{COIN_LOSS}")],
        [InlineKeyboardButton(text="+۱۰۰۰", callback_data=f"admin:cadd:{uid}:1000"),
         InlineKeyboardButton(text="« مقدار دلخواه »", callback_data=f"admin:ccustom:{uid}")],
    ])


@router.callback_query(F.data == "admin:coins")
async def admin_coins(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    users = await db.list_users()
    if not users:
        await cb.answer("هنوز بازیکنی نیست.", show_alert=True)
        return
    await cb.message.answer(texts.ADMIN_COIN_PICK, reply_markup=_coin_user_kb(users))
    await cb.answer()


@router.callback_query(F.data.startswith("admin:cuser:"))
async def admin_coin_user(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    uid = int(cb.data.split(":")[2])
    user = await db.get_user(uid)
    if user is None:
        await cb.answer("کاربر پیدا نشد.", show_alert=True)
        return
    coins = await db.coin_balance(uid)
    await cb.message.answer(
        f"💰 <b>{user.full_name}</b>\nموجودی فعلی: <code>{fa_money(coins)}</code> تومان\n\n"
        "چقدر تغییر کند؟",
        reply_markup=_coin_amount_kb(uid),
    )
    await cb.answer()


@router.callback_query(F.data.startswith("admin:cadd:"))
async def admin_coin_add(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    _, _, uid, delta = cb.data.split(":")
    uid, delta = int(uid), int(delta)
    await db.add_coin_tx(uid, delta, None, "manual")
    user = await db.get_user(uid)
    coins = await db.coin_balance(uid)
    sign = "+" if delta > 0 else ""
    await cb.message.answer(texts.ADMIN_COIN_ADJUSTED.format(
        delta=f"{sign}{fa_num(delta)}", name=user.full_name if user else uid,
        coins=fa_money(coins)))
    await cb.answer("✅ ثبت شد")


@router.callback_query(F.data.startswith("admin:ccustom:"))
async def admin_coin_custom(cb: CallbackQuery, state: FSMContext) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    uid = int(cb.data.split(":")[2])
    await state.set_state(Adm.coin_amount)
    await state.update_data(target=uid)
    await cb.message.answer(texts.ADMIN_COIN_ASK_AMOUNT)
    await cb.answer()


@router.message(Adm.coin_amount, F.text)
async def admin_coin_amount(msg: Message, state: FSMContext) -> None:
    if not _admin(msg.from_user.id):
        await state.clear()
        return
    raw = (msg.text or "").strip().replace("+", "").replace("−", "-")
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    raw = raw.translate(trans)
    try:
        delta = int(raw)
    except ValueError:
        await msg.answer("❗️ عدد معتبر بنویس (مثلاً 300 یا -150).")
        return
    data = await state.get_data()
    uid = int(data.get("target", 0))
    await state.clear()
    await db.add_coin_tx(uid, delta, None, "manual")
    user = await db.get_user(uid)
    coins = await db.coin_balance(uid)
    sign = "+" if delta > 0 else ""
    await msg.answer(texts.ADMIN_COIN_ADJUSTED.format(
        delta=f"{sign}{fa_num(delta)}", name=user.full_name if user else uid,
        coins=fa_money(coins)))


# ── پیام همگانی ───────────────────────────────────────────
@router.callback_query(F.data == "admin:broadcast")
async def admin_broadcast(cb: CallbackQuery, state: FSMContext) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    await state.set_state(Adm.broadcast)
    await cb.message.answer(texts.ADMIN_BROADCAST_ASK)
    await cb.answer()


@router.message(Adm.broadcast, F.text)
async def admin_broadcast_send(msg: Message, state: FSMContext) -> None:
    if not _admin(msg.from_user.id):
        await state.clear()
        return
    if (msg.text or "").strip() in ("انصراف", "/cancel", "لغو"):
        await state.clear()
        await msg.answer("لغو شد.")
        return
    await state.clear()
    users = await db.list_users()
    sent = 0
    for u in users:
        try:
            await msg.bot.send_message(u.telegram_id,
                                       f"📣 <b>پیام از مدیر باشگاه</b>\n\n{msg.html_text}",
                                       parse_mode="HTML")
            sent += 1
        except Exception:
            continue
    await msg.answer(texts.ADMIN_BROADCAST_DONE.format(
        sent=fa_num(sent), total=fa_num(len(users))))


# ── خروجی ─────────────────────────────────────────────────
@router.callback_query(F.data == "admin:fixcoins")
async def admin_fixcoins(cb: CallbackQuery) -> None:
    """ترمیم سکه‌ها: اگر بازی تأییدشده‌ای سکه‌ی ناقص دارد، کاملش می‌کند."""
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY, show_alert=True)
        return
    await cb.answer("در حال بازبینی…")
    from ..coins import award_for_game

    games = await db.all_games(status="approved")
    users = {u.telegram_id: u for u in await db.list_users()}
    fixed, lines = 0, []
    for g in games:
        if int(g["score_a"]) == int(g["score_b"]):
            continue
        awarded = await award_for_game(dict(g))
        if awarded:
            fixed += 1
            for uid, delta in awarded:
                u = users.get(uid)
                lines.append(f"بازی #{fa_num(g['id'])} — {u.full_name if u else uid}: "
                             f"{'+' if delta > 0 else ''}{fa_num(delta)}")
    if fixed:
        body = "\n".join(lines[:40])
        await cb.message.answer(
            f"🔧 <b>{fa_num(fixed)} بازی ترمیم شد</b>\n\n{body}")
    else:
        await cb.message.answer("✅ همه‌ی بازی‌های تأییدشده سکه‌هایشان کامل است.")


@router.callback_query(F.data == "admin:export")
async def admin_export(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    from .admin import cmd_export

    await cmd_export(cb.message, from_cb=True)
    await cb.answer()


# ── ریست فصل ──────────────────────────────────────────────
@router.callback_query(F.data == "admin:reset")
async def admin_reset(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    await cb.message.answer(
        texts.ADMIN_RESET_ASK,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="✅ بله، صفر کن", callback_data="admin:reset:yes"),
            InlineKeyboardButton(text="❌ نه", callback_data="admin:reset:no"),
        ]]),
    )
    await cb.answer()


@router.callback_query(F.data == "admin:reset:yes")
async def admin_reset_yes(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    # فقط سکه‌های ناشی از بازی پاک می‌شوند؛ تنظیم دستی هم پاک می‌شود اگر بخواهی
    n1 = await db.reset_coins("game")
    n2 = await db.reset_coins("manual")
    await cb.message.edit_text(texts.ADMIN_RESET_DONE.format(n=fa_num(n1 + n2)))
    await cb.answer("♻️ ریست شد")


@router.callback_query(F.data == "admin:reset:no")
async def admin_reset_no(cb: CallbackQuery) -> None:
    await cb.message.edit_text("باشه، چیزی تغییر نکرد.")
    await cb.answer()


# ── تنظیمات ───────────────────────────────────────────────
@router.callback_query(F.data == "admin:settings")
async def admin_settings(cb: CallbackQuery) -> None:
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY_PANEL, show_alert=True)
        return
    group = await db.get_setting("group_id")
    archive = await db.get_setting("archive_chat")
    await cb.message.answer(texts.ADMIN_SETTINGS_SHOW.format(
        group=group or "تنظیم نشده", archive=archive or "تنظیم نشده",
        win=fa_money(COIN_WIN), loss=fa_money(COIN_LOSS)))
    await cb.answer()


@router.message(Command("fixcoins"))
async def cmd_fixcoins(msg: Message) -> None:
    """دستور مستقیم ترمیم سکه‌ها."""
    if not _admin(msg.from_user.id):
        await msg.answer(texts.ADMIN_ONLY)
        return
    from ..coins import award_for_game

    games = await db.all_games(status="approved")
    users = {u.telegram_id: u for u in await db.list_users()}
    fixed, lines = 0, []
    for g in games:
        if int(g["score_a"]) == int(g["score_b"]):
            continue
        awarded = await award_for_game(dict(g))
        if awarded:
            fixed += 1
            for uid, delta in awarded:
                u = users.get(uid)
                lines.append(f"بازی #{fa_num(g['id'])} — {u.full_name if u else uid}: "
                             f"{'+' if delta > 0 else ''}{fa_num(delta)}")
    if fixed:
        await msg.answer(f"🔧 <b>{fa_num(fixed)} بازی ترمیم شد</b>\n\n" + "\n".join(lines[:40]))
    else:
        await msg.answer("✅ همه‌ی بازی‌های تأییدشده سکه‌هایشان کامل است.")


_STARTED_AT = time.time()

@router.message(Command("status"))
async def cmd_status(msg: Message) -> None:
    """وضعیت سلامت ربات: چند نفر، چند بازی، از کی روشن است."""
    if not _admin(msg.from_user.id):
        await msg.answer(texts.ADMIN_ONLY)
        return
    import os
    import time
    from datetime import datetime

    users = await db.list_users()
    games = await db.all_games(status="approved")
    balances = await db.coin_balances()
    started = _STARTED_AT
    up_min = int((time.time() - started) / 60)
    run_left = int(os.getenv("RUN_SECONDS") or 0)
    lines = [
        "🩺 <b>وضعیت ربات</b>\n",
        f"👥 بازیکنان: <b>{fa_num(len(users))}</b>",
        f"🃏 بازی‌های تأییدشده: <b>{fa_num(len(games))}</b>",
        f"💰 مجموع حساب‌ها: <b>{fa_money(sum(balances.values()))}</b> تومان",
        f"⏱ روشن از: <b>{fa_num(up_min)}</b> دقیقه پیش",
    ]
    if run_left:
        left_h = max(0, (run_left - up_min * 60)) // 60
        lines.append(f"⏳ تا اجرای بعدی: حدود <b>{fa_num(left_h)}</b> دقیقه")
    lines.append(f"🗓 {fa_date(datetime.now().date())}")
    lines.append("\n<i>اگر عددها با چیزی که می‌بینی نمی‌خورد، خبرم کن.</i>")
    await msg.answer("\n".join(lines))
