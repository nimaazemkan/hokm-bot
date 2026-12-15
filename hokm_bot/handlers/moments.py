"""گالری «لحظات شیرین»: عکس/ویدیو بفرست، آرشیو می‌شود و (در صورت تنظیم) در گروه هم پست می‌شود."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from .. import texts
from ..db import db
from ..keyboards import main_menu
from ..utils import fa_datetime

log = logging.getLogger("hokm.moments")
router = Router()

PAGE = 1  # هر بار یک لحظه نشان داده می‌شود (چون ویدیو حجم دارد)


# ── تشخیص نوع رسانه ──────────────────────────────────────
def _media_of(msg: Message) -> tuple[str, str] | None:
    """(نوع، file_id) یا None"""
    if msg.photo:
        return "photo", msg.photo[-1].file_id
    if msg.video:
        return "video", msg.video.file_id
    if msg.animation:
        return "animation", msg.animation.file_id
    if msg.video_note:
        return "video_note", msg.video_note.file_id
    if msg.document:
        return "document", msg.document.file_id
    return None


async def _send_moment(bot: Bot, chat_id: int, moment: dict, sender_name: str,
                       extra_kb: InlineKeyboardMarkup | None = None) -> None:
    """ارسال یک لحظه با کپشن فارسی."""
    caption = texts.MOMENT_CAPTION.format(
        name=sender_name, date=fa_datetime(moment["created_at"]))
    if moment.get("text"):
        caption += f"\n💬 {moment['text']}"
    fid, kind = moment.get("file_id"), moment["kind"]
    try:
        if kind == "photo":
            await bot.send_photo(chat_id, fid, caption=caption, reply_markup=extra_kb)
        elif kind == "video":
            await bot.send_video(chat_id, fid, caption=caption, reply_markup=extra_kb)
        elif kind == "animation":
            await bot.send_animation(chat_id, fid, caption=caption, reply_markup=extra_kb)
        elif kind == "video_note":
            await bot.send_video_note(chat_id, fid)
            if caption:
                await bot.send_message(chat_id, caption, reply_markup=extra_kb)
        else:
            await bot.send_document(chat_id, fid, caption=caption, reply_markup=extra_kb)
    except Exception as e:  # فایل حذف شده یا خیلی قدیمی
        log.warning("ارسال لحظه %s ناموفق: %s", moment.get("id"), e)
        await bot.send_message(chat_id, caption + "\n\n⚠️ (فایل اصلی در دسترس نیست)",
                               reply_markup=extra_kb)


# ── ثبت لحظه‌ی جدید ──────────────────────────────────────
@router.message(StateFilter(None), F.photo | F.video | F.animation
                | F.video_note | F.document)
async def capture_moment(msg: Message, state: FSMContext) -> None:
    """
    هر عکس/ویدیویی که کاربر خارج از مراحل ربات بفرستد، در گالری ثبت می‌شود.
    """
    user = await db.get_user(msg.from_user.id)
    if user is None:
        return  # ثبت‌نام‌نشده‌ها را fallback راهنمایی می‌کند

    media = _media_of(msg)
    if media is None:
        return
    kind, file_id = media
    text = (msg.caption or "").strip()[:400] or None
    moment_id = await db.add_moment(msg.from_user.id, kind, file_id, text)

    group_id = await db.get_setting("group_id")
    posted = False
    if group_id:
        try:
            await _send_moment(msg.bot, int(group_id),
                               {"id": moment_id, "kind": kind, "file_id": file_id,
                                "text": text, "created_at": _now_iso()},
                               user.full_name)
            posted = True
        except Exception as e:
            log.warning("پست لحظه در گروه ناموفق: %s", e)

    count = await db.count_moments()
    await msg.answer(
        texts.MOMENT_SAVED.format(n=__import__("hokm_bot.utils", fromlist=["fa_num"]).fa_num(count))
        + ("\n" + texts.MOMENT_POSTED_GROUP if posted else ""),
        reply_markup=main_menu(),
    )


def _now_iso() -> str:
    from datetime import datetime
    return datetime.now().isoformat(timespec="seconds")


# ── دیدن گالری ───────────────────────────────────────────
def _nav_kb(index: int, total: int) -> InlineKeyboardMarkup | None:
    rows = []
    nav = []
    if index > 0:
        nav.append(InlineKeyboardButton(text="▶️ جدیدتر", callback_data=f"mom:show:{index - 1}"))
    if index < total - 1:
        nav.append(InlineKeyboardButton(text="قدیمی‌تر ⏭", callback_data=f"mom:show:{index + 1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton(text="🎬 گالری لحظات", callback_data="mom:show:0")])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None


@router.message(F.text == texts.MENU_MOMENTS)
@router.message(Command("moments"))
async def open_gallery(msg: Message, state: FSMContext) -> None:
    await state.clear()
    total = await db.count_moments()
    if total == 0:
        await msg.answer(texts.MOMENT_EMPTY, reply_markup=main_menu())
        return
    await msg.answer(texts.MOMENT_GALLERY_HEAD.format(n=_fa(total)),
                     reply_markup=main_menu())
    await _show(msg.bot, msg.chat.id, 0, total)


async def _show(bot: Bot, chat_id: int, index: int, total: int | None = None) -> None:
    if total is None:
        total = await db.count_moments()
    if total == 0:
        await bot.send_message(chat_id, texts.MOMENT_EMPTY)
        return
    index = max(0, min(index, total - 1))
    items = await db.list_moments(limit=1, offset=index)
    if not items:
        await bot.send_message(chat_id, texts.MOMENT_EMPTY)
        return
    moment = items[0]
    user = await db.get_user(moment["sender_id"])
    name = user.full_name if user else "یکی از بچه‌ها"
    await _send_moment(bot, chat_id, moment, name, _nav_kb(index, total))


@router.callback_query(F.data.startswith("mom:show:"))
async def gallery_nav(cb: CallbackQuery) -> None:
    index = int(cb.data.split(":")[2])
    await _show(cb.bot, cb.message.chat.id, index)
    await cb.answer()


def _fa(v) -> str:
    from ..utils import fa_num
    return fa_num(v)
