"""ثبت‌نام کاربران + منوی اصلی + راهنما."""
from __future__ import annotations

from datetime import date

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from .. import texts
from ..config import ADMIN_ID
from ..db import User, db
from ..keyboards import MENU_LABELS, main_menu
from ..utils import fa_num, parse_user_date

router = Router()


class Reg(StatesGroup):
    first_name = State()
    last_name = State()
    birthdate = State()
    photo = State()


@router.message(CommandStart())
async def cmd_start(msg: Message, state: FSMContext) -> None:
    await state.clear()
    existing = await db.get_user(msg.from_user.id)
    if existing:
        extra = ""
        if msg.from_user.id == ADMIN_ID:
            n = await db.count_pending()
            extra = "\n\n" + texts.ADMIN_WELCOME.format(n=fa_num(n))
        await msg.answer(
            texts.WELCOME_BACK.format(name=existing.full_name) + extra,
            reply_markup=main_menu(),
        )
        return
    await state.set_state(Reg.first_name)
    await msg.answer(texts.REG_ASK_NAME)


@router.message(Reg.first_name, F.text, ~F.text.in_(MENU_LABELS))
async def reg_first_name(msg: Message, state: FSMContext) -> None:
    name = msg.text.strip()[:40]
    if len(name) < 2:
        await msg.answer("⚠️ نام خیلی کوتاهه! دوباره بنویس:")
        return
    await state.update_data(first_name=name)
    await state.set_state(Reg.last_name)
    await msg.answer(texts.REG_ASK_LAST.format(name=name))


@router.message(Reg.last_name, F.text, ~F.text.in_(MENU_LABELS))
async def reg_last_name(msg: Message, state: FSMContext) -> None:
    last = msg.text.strip()[:40]
    if len(last) < 2:
        await msg.answer("⚠️ فامیلی خیلی کوتاهه! دوباره بنویس:")
        return
    await state.update_data(last_name=last)
    await state.set_state(Reg.birthdate)
    await msg.answer(texts.REG_ASK_BIRTH)


@router.message(Reg.birthdate, F.text, ~F.text.in_(MENU_LABELS))
async def reg_birthdate(msg: Message, state: FSMContext) -> None:
    d = parse_user_date(msg.text)
    if d is None:
        await msg.answer(texts.REG_BIRTH_INVALID)
        return
    if d > date.today():
        await msg.answer(texts.REG_BIRTH_FUTURE)
        return
    if d.year < 1920:
        await msg.answer(texts.REG_BIRTH_INVALID)
        return
    await state.update_data(birthdate=d.isoformat())
    await state.set_state(Reg.photo)
    await msg.answer(texts.REG_ASK_PHOTO)


@router.message(Reg.photo, F.photo)
async def reg_photo(msg: Message, state: FSMContext) -> None:
    photo = msg.photo[-1]
    await state.update_data(photo_file_id=photo.file_id)
    await _finish_registration(msg, state)


@router.message(Reg.photo, F.text, ~F.text.in_(MENU_LABELS))
async def reg_photo_skip(msg: Message, state: FSMContext) -> None:
    # دکمه «رد شد» یا هر متن دیگه‌ای = رد شدن از عکس
    await _finish_registration(msg, state)


async def _finish_registration(msg: Message, state: FSMContext) -> None:
    data = await state.get_data()
    user = User(
        telegram_id=msg.from_user.id,
        first_name=data.get("first_name", ""),
        last_name=data.get("last_name", ""),
        birthdate=data.get("birthdate"),
        photo_file_id=data.get("photo_file_id"),
        username=msg.from_user.username,
    )
    await db.upsert_user(user)
    await state.clear()
    await msg.answer(texts.REG_DONE.format(name=user.full_name),
                     reply_markup=main_menu())


# ── منوی اصلی (دکمه‌های Reply) ────────────────────────────
@router.message(F.text == texts.MENU_HELP)
@router.message(Command("help"))
async def cmd_help(msg: Message, state: FSMContext) -> None:
    await state.clear()
    await msg.answer(texts.HELP, reply_markup=main_menu())
