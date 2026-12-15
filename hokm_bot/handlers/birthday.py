"""
تبریک تولد خودکار: هر روز ساعت‌های مشخص، تولدهای آن روز پیدا و تبریک می‌شوند.
• پیام خصوصی + کارت تصویری برای خود شخص
• اعلام در گروه (اگر تنظیم شده باشد)
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

import jdatetime
from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import FSInputFile, Message

from .. import texts
from ..birthday import build_birthday_card
from ..config import ADMIN_ID, CHARTS_DIR, CREATOR_NAME
from ..db import db
from ..utils import fa_num, next_birthday

log = logging.getLogger("hokm.birthday")
router = Router()

TEHRAN = ZoneInfo("Asia/Tehran")
CHECK_EVERY = 30 * 60          # هر ۳۰ دقیقه چک کن
SEND_HOUR_RANGE = (8, 23)      # بین ۸ صبح تا ۱۱ شب


def today_tehran() -> date:
    return datetime.now(TEHRAN).date()


async def _photo_bytes(bot: Bot, file_id: str | None) -> bytes | None:
    if not file_id:
        return None
    try:
        buf = BytesIO()
        await bot.download(file_id, destination=buf)
        return buf.getvalue()
    except Exception:
        return None


async def greet_user(bot: Bot, user_id: int, name: str, age: int) -> bool:
    """تبریک خصوصی + کارت تصویری."""
    user = await db.get_user(user_id)
    text = texts.BIRTHDAY_DM.format(name=name, from_name=CREATOR_NAME)
    try:
        photo = await _photo_bytes(bot, user.photo_file_id if user else None)
        card = CHARTS_DIR / f"birthday_{user_id}.png"
        build_birthday_card(name, age, photo, card, CREATOR_NAME)
        await bot.send_photo(user_id, FSInputFile(str(card)), caption=text)
        return True
    except Exception as e:
        log.warning("کارت تولد برای %s ساخته نشد (%s) — پیام متنی می‌فرستم", user_id, e)
        try:
            await bot.send_message(user_id, text)
            return True
        except Exception as e2:
            log.warning("تبریک خصوصی به %s نرسید: %s", user_id, e2)
            return False


async def announce_group(bot: Bot, name: str) -> None:
    group_id = await db.get_setting("group_id")
    if not group_id:
        return
    try:
        await bot.send_message(
            int(group_id), texts.BIRTHDAY_GROUP.format(name=name, from_name=CREATOR_NAME))
    except Exception as e:
        log.warning("اعلام تولد در گروه ناموفق: %s", e)


async def run_birthday_checks(bot: Bot, force: bool = False) -> int:
    """
    تولدهای امروز را پیدا و (اگر قبلاً تبریک نگفته) تبریک می‌گوید.
    خروجی: تعداد تبریک‌های ارسال‌شده
    """
    today = today_tehran()
    if not force:
        hour = datetime.now(TEHRAN).hour
        if not (SEND_HOUR_RANGE[0] <= hour < SEND_HOUR_RANGE[1]):
            return 0

    jyear = jdatetime.date.fromgregorian(date=today).year
    sent = 0
    for u in await db.list_users():
        if not u.birthdate:
            continue
        nb = next_birthday(u.birthdate, today)
        if nb is None:
            continue
        when, age = nb
        if when != today:
            continue
        if await db.has_birthday_greeting(u.telegram_id, jyear):
            continue
        ok = await greet_user(bot, u.telegram_id, u.full_name, age)
        if ok:
            await db.mark_birthday_greeting(u.telegram_id, jyear)
            await announce_group(bot, u.full_name)
            sent += 1
            log.info("🎂 تبریک تولد برای %s فرستاده شد", u.full_name)
    return sent


async def birthday_loop(bot: Bot) -> None:
    """حلقه‌ی همیشگی که هر نیم ساعت چک می‌کند."""
    await asyncio.sleep(20)  # صبر تا بالا آمدن کامل ربات
    while True:
        try:
            await run_birthday_checks(bot)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.error("خطا در چک تولدها: %s", e)
        await asyncio.sleep(CHECK_EVERY)


# ── دستور تست برای مدیر ──────────────────────────────────
@router.message(Command("birthday"))
async def birthday_test(msg: Message) -> None:
    if msg.from_user.id != ADMIN_ID:
        return
    n = await run_birthday_checks(msg.bot, force=True)
    if n == 0:
        await msg.answer(texts.BIRTHDAY_TEST_NONE)
    else:
        await msg.answer(texts.BIRTHDAY_TEST_DONE.format(n=fa_num(n)))


# ── تنظیم گروه ───────────────────────────────────────────
@router.message(Command("setgroup"))
async def set_group(msg: Message) -> None:
    if msg.from_user.id != ADMIN_ID:
        await msg.answer(texts.ADMIN_ONLY)
        return
    if msg.chat.type not in ("group", "supergroup"):
        await msg.answer("⚠️ این دستور را باید داخل خودِ گروه بزنی.")
        return
    await db.set_setting("group_id", str(msg.chat.id))
    await msg.answer(texts.GROUP_SET_OK.format(title=msg.chat.title or "گروه"))


@router.message(Command("unsetgroup"))
async def unset_group(msg: Message) -> None:
    if msg.from_user.id != ADMIN_ID:
        await msg.answer(texts.ADMIN_ONLY)
        return
    await db.del_setting("group_id")
    await msg.answer(texts.GROUP_UNSET_OK)
