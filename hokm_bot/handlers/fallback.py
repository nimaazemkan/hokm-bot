"""هندلر پشتیبان: هر پیامی که جای دیگری جواب نگرفته، اینجا راهنمایی می‌شود."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

from .. import texts
from ..db import db
from ..keyboards import main_menu
from .start import Reg

router = Router()


async def _auto_start_registration(msg: Message, state: FSMContext) -> None:
    """کاربر ثبت‌نام‌نشده هر پیامی بفرستد، مستقیم وارد ثبت‌نام می‌شود."""
    await state.clear()
    await state.set_state(Reg.first_name)
    await msg.answer(texts.NOT_REGISTERED_AUTO)


async def _hint(msg: Message, state: FSMContext) -> str:
    """متن راهنمای مناسب با توجه به وضعیت کاربر."""
    user = await db.get_user(msg.from_user.id)
    if user is None:
        return texts.NOT_REGISTERED
    if await state.get_state() is not None:
        return texts.IN_STEP_HINT + "\n\n" + texts.IN_STEP_CANCEL
    return texts.FALLBACK


@router.message(F.text)
async def fallback_text(msg: Message, state: FSMContext) -> None:
    """آخرین هندلر متنی؛ فقط وقتی اجرا می‌شود که هیچ هندلر دیگری پیام را نگیرد."""
    user = await db.get_user(msg.from_user.id)
    if user is None:
        await _auto_start_registration(msg, state)
        return
    hint = await _hint(msg, state)
    if await state.get_state() is not None:
        await msg.answer(hint)
        return
    if await state.get_state() is not None:
        await msg.answer(hint)
        return
    await msg.answer(hint, reply_markup=main_menu())


@router.message()
async def fallback_any(msg: Message, state: FSMContext) -> None:
    """
    هر پیام غیرمتنی: عکس، استیکر، ویس، فایل، لوکیشن…
    هیچ پیامی بی‌جواب نمی‌ماند.
    """
    user = await db.get_user(msg.from_user.id)
    try:
        if user is None:
            await _auto_start_registration(msg, state)
            return
        await msg.answer("🤔 " + await _hint(msg, state), reply_markup=main_menu())
    except Exception:
        pass
