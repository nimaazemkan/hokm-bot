"""
چت خصوصی بین اعضا از طریق ربات (رله‌ای).
هر نوع پیامی — متن، عکس، ویدیو، ویس، استیکر، فایل — بین دو نفر رد و بدل می‌شود.
"""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message,
    ReactionTypeEmoji,
)

from .. import texts
from ..db import db
from ..keyboards import MENU_LABELS, chat_kb, chat_picker, main_menu
from ..utils import fa_datetime

log = logging.getLogger("hokm.chat")
router = Router()


class Chat(StatesGroup):
    talking = State()


def _reply_kb(peer_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=texts.BTN_REPLY, callback_data=f"chat:open:{peer_id}"),
        InlineKeyboardButton(text=texts.BTN_EXIT_CHAT, callback_data="chat:exit"),
    ]])


async def _name(uid: int) -> str:
    u = await db.get_user(uid)
    return u.full_name if u else "یکی از بچه‌ها"


# ── شروع چت: انتخاب طرف مقابل ────────────────────────────
async def _private_view(uid: int):
    """(متن، کیبورد) بخش چت خصوصی یک‌به‌یک."""
    chats = await db.list_chats(uid)
    if chats:
        rows = []
        for c in chats[:8]:
            nm = await _name(c["peer"])
            rows.append([InlineKeyboardButton(
                text=f"💬 {nm}", callback_data=f"chat:open:{c['peer']}")])
        rows.append([InlineKeyboardButton(text=texts.BTN_NEW_CHAT,
                                          callback_data="chat:pick:0")])
        return texts.CHAT_LIST_TITLE, InlineKeyboardMarkup(inline_keyboard=rows)

    users = [u for u in await db.list_users() if u.telegram_id != uid]
    if not users:
        return texts.CHAT_NO_PEERS, None
    return texts.CHAT_PICK_PEER, chat_picker(users, 0)


@router.message(F.text == texts.MENU_CHAT)
async def open_chat_menu(msg: Message, state: FSMContext) -> None:
    """منوی چت: گفتگوی همه (اتاق مشترک) یا چت خصوصی."""
    await state.clear()
    me = await db.get_user(msg.from_user.id)
    if me is None:
        await msg.answer(texts.NOT_REGISTERED_AUTO)
        return

    from .room import room_menu_kb

    link = await db.get_setting("chat_link")
    await msg.answer(texts.ROOM_MENU_TITLE, reply_markup=room_menu_kb(link))


@router.callback_query(F.data == "chat:private")
async def cb_chat_private(cb: CallbackQuery, state: FSMContext) -> None:
    """ورود به بخش چت خصوصی یک‌به‌یک."""
    await state.clear()
    text, kb = await _private_view(cb.from_user.id)
    if kb is None:
        await cb.message.edit_text(text)
    else:
        await cb.message.edit_text(text, reply_markup=kb)
    await cb.answer()


@router.callback_query(F.data.startswith("chat:pick:"))
async def pick_peer(cb: CallbackQuery, state: FSMContext) -> None:
    parts = cb.data.split(":")
    if parts[2] == "page":
        users = [u for u in await db.list_users()
                 if u.telegram_id != cb.from_user.id]
        await cb.message.edit_reply_markup(
            reply_markup=chat_picker(users, int(parts[3])))
        await cb.answer()
        return
    peer_id = int(parts[2])
    if peer_id == cb.from_user.id:
        await cb.answer(texts.H2H_SAME, show_alert=True)
        return
    await _start_chat(cb.bot, cb.from_user.id, peer_id, state)
    await cb.message.edit_text(texts.CHAT_STARTED.format(name=await _name(peer_id)))
    await cb.message.answer("⌨️ حالا هر چی می‌خوای بفرست:", reply_markup=chat_kb())
    await cb.answer()


async def _start_chat(bot: Bot, me: int, peer: int, state: FSMContext) -> None:
    await state.set_state(Chat.talking)
    await state.update_data(peer=peer)
    await db.touch_chat(me, peer)


@router.message(Chat.talking, F.text == texts.BTN_EXIT_CHAT)
async def exit_by_button(msg: Message, state: FSMContext) -> None:
    await state.clear()
    await msg.answer(texts.CHAT_ENDED, reply_markup=main_menu())


@router.callback_query(F.data.startswith("chat:open:"))
async def open_existing(cb: CallbackQuery, state: FSMContext) -> None:
    peer_id = int(cb.data.split(":")[2])
    await _start_chat(cb.bot, cb.from_user.id, peer_id, state)
    await cb.message.edit_text(texts.CHAT_STARTED.format(name=await _name(peer_id)))
    await cb.message.answer("⌨️ حالا هر چی می‌خوای بفرست:", reply_markup=chat_kb())
    await cb.answer()


@router.callback_query(F.data == "chat:exit")
async def exit_chat(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    try:
        await cb.message.edit_text(texts.CHAT_ENDED)
    except Exception:
        pass
    await cb.message.answer(texts.CHAT_ENDED, reply_markup=main_menu())
    await cb.answer()


# ── رله‌ی پیام‌ها ────────────────────────────────────────
@router.message(Chat.talking, ~F.text.in_(MENU_LABELS))
async def relay(msg: Message, state: FSMContext) -> None:
    """هر پیامی در حالت چت، به طرف مقابل رله می‌شود (همه‌ی انواع رسانه)."""
    data = await state.get_data()
    peer_id = data.get("peer")
    if not peer_id:
        await state.clear()
        await msg.answer(texts.CHAT_ENDED, reply_markup=main_menu())
        return

    sender_name = await _name(msg.from_user.id)
    kb = _reply_kb(msg.from_user.id)

    # سرصفحه‌ی «از طرف کی»
    header = texts.CHAT_HEADER.format(
        name=sender_name, date=fa_datetime(_now_iso()))

    kind = ("text" if msg.text else "photo" if msg.photo else
            "video" if msg.video else "voice" if msg.voice else
            "sticker" if msg.sticker else "document" if msg.document else
            "animation" if msg.animation else "other")

    try:
        await msg.bot.send_message(peer_id, header, reply_markup=kb)
        # کپی کامل پیام (همه‌ی مدیاها بدون کاهش کیفیت حفظ می‌شوند)
        await msg.bot.copy_message(
            chat_id=peer_id,
            from_chat_id=msg.chat.id,
            message_id=msg.message_id,
            reply_markup=kb if kind != "text" else None,
        )
    except Exception as e:
        log.warning("رله‌ی پیام به %s ناموفق: %s", peer_id, e)
        await msg.answer(texts.CHAT_SEND_FAIL)
        return

    await db.log_chat(msg.from_user.id, peer_id, kind,
                      msg.text or msg.caption)
    await db.touch_chat(msg.from_user.id, peer_id)
    # بی‌صدا تأیید کن (بدون پیام اضافه که چت رو شلوغ کنه)
    try:
        await msg.bot.set_message_reaction(
            chat_id=msg.chat.id, message_id=msg.message_id,
            reaction=[ReactionTypeEmoji(emoji="👍")])
    except Exception:
        pass


def _now_iso() -> str:
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")
