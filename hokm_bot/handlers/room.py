"""
گفتگوی گروهی باشگاه.

دو حالت دارد:
  • اگر ربات به یک گروه تلگرام اضافه شود (یا مدیر با /setroom لینک بدهد)،
    پیام‌ها همان‌جا می‌روند و همه می‌بینند — عکس، ویس، ریپلای، همه‌چیز طبیعی.
  • اگر گروهی وصل نباشد، همان پیام با اسم فرستنده برای همه‌ی بازیکن‌ها
    در چت خصوصی ربات کپی می‌شود (اتاق داخل ربات).
"""
from __future__ import annotations

import asyncio
import html
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup,
    KeyboardButton, Message, ReplyKeyboardMarkup,
)

from .. import texts
from ..config import ADMIN_ID
from ..db import db
from ..utils import fa_num
from ..keyboards import MENU_LABELS, main_menu

log = logging.getLogger("hokm.room")
router = Router()


class Room(StatesGroup):
    talking = State()


def room_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        resize_keyboard=True,
        keyboard=[[KeyboardButton(text=texts.BTN_EXIT_CHAT)]],
    )


async def _name(uid: int) -> str:
    u = await db.get_user(uid)
    return u.full_name if u else "یکی از بچه‌ها"


async def room_target() -> int | None:
    """شناسه‌ی گروهِ وصل‌شده (اگر باشد)."""
    gid = await db.get_setting("chat_group")
    try:
        return int(gid) if gid else None
    except (TypeError, ValueError):
        return None


# ── اتصال خودکار: وقتی ربات به گروه اضافه می‌شود ─────────
@router.my_chat_member()
async def bot_added(event: ChatMemberUpdated) -> None:
    chat = event.chat
    if chat.type not in ("group", "supergroup"):
        return
    new_status = event.new_chat_member.status
    if new_status not in ("member", "administrator"):
        return

    await db.set_setting("chat_group", str(chat.id))
    await db.set_setting("chat_title", chat.title or "گروه باشگاه")

    link = None
    try:
        link = await event.bot.export_chat_invite_link(chat.id)
        await db.set_setting("chat_link", link)
    except Exception as e:
        log.info("ساخت لینک دعوت ممکن نشد (ربات ادمین نیست؟): %s", e)

    try:
        await event.bot.send_message(
            ADMIN_ID,
            "✅ <b>گروه گفتگو وصل شد</b>\n\n"
            f"عنوان: <b>{html.escape(chat.title or '')}</b>\n"
            f"شناسه: <code>{chat.id}</code>\n"
            + (f"لینک: {link}" if link else
               "⚠️ برای ساخت لینک دعوت، ربات را در گروه <b>ادمین</b> کن."),
        )
    except Exception:
        return
    try:
        await event.bot.send_message(
            chat.id,
            "🃏 سلام! از این به بعد دکمه‌ی «💬 گفتگوی باشگاه» در ربات، پیام‌ها را "
            "به همین گروه می‌آورد.\n"
            "برای اینکه همه‌ی اعضا بتوانند وارد شوند، ربات را ادمین کن تا لینک دعوت بسازم.",
        )
    except Exception:
        pass


# ── دستی: /setroom <لینک یا شناسه>   و   /setroom off ─────
@router.message(Command("setroom"))
async def cmd_setroom(msg: Message) -> None:
    if msg.from_user.id != ADMIN_ID:
        await msg.answer(texts.ADMIN_ONLY)
        return
    arg = (msg.text or "").split(maxsplit=1)
    if len(arg) < 2:
        link = await db.get_setting("chat_link")
        gid = await room_target()
        await msg.answer(
            "ℹ️ <b>وضعیت گفتگوی گروهی</b>\n\n"
            f"گروه: {'<code>' + str(gid) + '</code>' if gid else 'وصل نشده'}\n"
            f"لینک: {link or '—'}\n\n"
            "برای تنظیم: <code>/setroom https://t.me/+xxxx</code>\n"
            "برای حذف: <code>/setroom off</code>",
        )
        return
    value = arg[1].strip()
    if value.lower() in ("off", "خاموش", "حذف"):
        for k in ("chat_group", "chat_link", "chat_title"):
            await db.del_setting(k)
        await msg.answer("✅ گفتگوی گروهی خاموش شد — از این به بعد اتاق داخل ربات کار می‌کند.")
        return
    await db.set_setting("chat_link", value)
    await msg.answer("✅ لینک گروه ذخیره شد. حالا دکمه‌ی «🔗 ورود به گروه» در منوی چت می‌آید.\n"
                     "برای اتصال کامل، ربات را در همان گروه ادمین کن (خودش شناسه را می‌گیرد).")


# ── ورود به گفتگوی گروهی ─────────────────────────────────
@router.callback_query(F.data == "room:open")
async def enter_room(cb: CallbackQuery, state: FSMContext) -> None:
    me = await db.get_user(cb.from_user.id)
    if me is None:
        await cb.answer(texts.NOT_REGISTERED_AUTO, show_alert=True)
        return
    others = [u for u in await db.list_users() if u.telegram_id != me.telegram_id]
    if not others and not await room_target():
        await cb.answer(texts.ROOM_ALONE, show_alert=True)
        return

    await state.set_state(Room.talking)
    gid = await room_target()
    where = "گروه تلگرام" if gid else f"{fa_num(len(others))} بازیکن دیگر"
    await cb.message.answer(
        texts.ROOM_ENTERED.format(where=where),
        reply_markup=room_kb(),
    )
    await cb.answer("🔴 گفتگو باز شد")


@router.message(Room.talking, F.text == texts.BTN_EXIT_CHAT)
async def exit_room_btn(msg: Message, state: FSMContext) -> None:
    await state.clear()
    await msg.answer(texts.ROOM_EXITED, reply_markup=main_menu())


@router.callback_query(F.data == "room:exit")
async def exit_room_cb(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await cb.message.answer(texts.ROOM_EXITED, reply_markup=main_menu())
    await cb.answer()


# ── رله‌ی پیام در اتاق ───────────────────────────────────
def _caption(head: str, msg: Message) -> str:
    cap = head
    if msg.caption:
        cap += "\n" + html.escape(msg.caption)
    return cap[:1000]


async def _send_one(bot, target: int, msg: Message, head: str) -> None:
    """یک پیام را برای یک مقصد می‌فرستد (متن با نام، رسانه‌ها با کپشن نام)."""
    if msg.text:
        await bot.send_message(f"{target}", f"{head}\n{html.escape(msg.text)}")
    elif msg.photo:
        await bot.send_photo(target, msg.photo[-1].file_id, caption=_caption(head, msg))
    elif msg.video:
        await bot.send_video(target, msg.video.file_id, caption=_caption(head, msg))
    elif msg.animation:
        await bot.send_animation(target, msg.animation.file_id, caption=_caption(head, msg))
    elif msg.document:
        await bot.send_document(target, msg.document.file_id, caption=_caption(head, msg))
    elif msg.voice:
        await bot.send_voice(target, msg.voice.file_id, caption=_caption(head, msg))
    elif msg.audio:
        await bot.send_audio(target, msg.audio.file_id, caption=_caption(head, msg))
    elif msg.sticker:
        await bot.send_message(target, head)
        await bot.send_sticker(target, msg.sticker.file_id)
    else:
        await bot.send_message(target, head)
        await bot.copy_message(chat_id=target, from_chat_id=msg.chat.id,
                               message_id=msg.message_id)


@router.message(Room.talking, ~F.text.in_(MENU_LABELS))
async def relay_room(msg: Message, state: FSMContext) -> None:
    name = await _name(msg.from_user.id)
    head = f"👤 <b>{html.escape(name)}</b>"

    gid = await room_target()
    if gid:
        # حالت گروه: همه در گروه می‌بینند
        try:
            if msg.text:
                await msg.bot.send_message(
                    gid, f"{head}\n{html.escape(msg.text)}",
                    reply_markup=None)
            else:
                await msg.bot.copy_message(chat_id=gid, from_chat_id=msg.chat.id,
                                           message_id=msg.message_id)
                await msg.bot.send_message(gid, head)
        except Exception as e:
            log.warning("ارسال به گروه ناموفق: %s", e)
            await msg.answer(texts.ROOM_SEND_FAIL)
            return
        await msg.answer(texts.ROOM_SENT_GROUP)
        return

    # حالت اتاق داخل ربات: برای همه‌ی بازیکنان
    users = [u for u in await db.list_users() if u.telegram_id != msg.from_user.id]
    if not users:
        await msg.answer(texts.ROOM_ALONE)
        return
    sent = 0
    for u in users:
        try:
            await _send_one(msg.bot, u.telegram_id, msg, head)
            sent += 1
        except Exception as e:
            log.info("ارسال اتاق به %s ناموفق: %s", u.telegram_id, e)
        await asyncio.sleep(0.05)
    if sent:
        await msg.answer(texts.ROOM_SENT_DM.format(n=fa_num(sent)))
    else:
        await msg.answer(texts.ROOM_SEND_FAIL)


def room_menu_kb(link: str | None) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=texts.BTN_ROOM_ENTER, callback_data="room:open")],
            [InlineKeyboardButton(text=texts.BTN_CHAT_PRIVATE, callback_data="chat:private")]]
    if link:
        rows.insert(0, [InlineKeyboardButton(text=texts.BTN_ROOM_GROUP, url=link)])
    return InlineKeyboardMarkup(inline_keyboard=rows)
