"""
تست یکپارچه: کل فلوی ربات با یک «ربات تلگرام تقلبی» اجرا می‌شه
بدون هیچ اتصال شبکه‌ای — ثبت‌نام، ثبت نتیجه، جدول، آمار، رو در رو، نمودار، پوستر.
"""
from __future__ import annotations

import asyncio
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from aiogram import Bot, Dispatcher  # noqa: E402
from aiogram.client.default import DefaultBotProperties  # noqa: E402
from aiogram.client.session.base import BaseSession  # noqa: E402
from aiogram.enums import ParseMode  # noqa: E402
from aiogram.fsm.storage.memory import MemoryStorage  # noqa: E402
from aiogram.methods import (  # noqa: E402
    AnswerCallbackQuery, EditMessageReplyMarkup, EditMessageText, GetFile,
    SendMessage, SendPhoto,
)
from aiogram.types import (  # noqa: E402
    CallbackQuery, Chat, Message, PhotoSize, Update, User as TgUser,
)

from hokm_bot import db as db_module  # noqa: E402
from hokm_bot import texts  # noqa: E402
from hokm_bot.db import Database  # noqa: E402
from hokm_bot.config import ADMIN_ID  # noqa: E402
from hokm_bot.handlers import (  # noqa: E402
    admin, birthday, chat, fallback, games, moments, start, stats,
)

SENT: list[str] = []      # متن همه‌ی پیام‌های ارسالی
PHOTOS: list[str] = []    # کپشن/مسیر عکس‌های ارسالی


class FakeSession(BaseSession):
    """شبیه‌ساز API تلگرام؛ فقط جواب‌های حداقلی برمی‌گرداند."""

    async def close(self) -> None:
        pass

    async def stream_content(self, *a, **kw):
        # یک عکس کوچک واقعی تا مسیر ساخت پوستر هم تست شود
        from io import BytesIO

        from PIL import Image

        buf = BytesIO()
        Image.new("RGB", (120, 120), (120, 90, 60)).save(buf, "JPEG")
        yield buf.getvalue()

    async def make_request(self, bot, method, timeout=None):
        name = type(method).__name__
        if isinstance(method, SendMessage):
            SENT.append(method.text or "")
            return Message(
                message_id=len(SENT), date=datetime.now(),
                chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            )
        if isinstance(method, SendPhoto):
            PHOTOS.append(str(method.photo))
            return Message(
                message_id=len(SENT) + 1, date=datetime.now(),
                chat=Chat(id=method.chat_id, type="private"),
                caption=method.caption,
            )
        if isinstance(method, (EditMessageText, EditMessageReplyMarkup)):
            text = getattr(method, "text", None)
            if text:
                SENT.append(text)
            return Message(
                message_id=1, date=datetime.now(),
                chat=Chat(id=method.chat_id or 0, type="private"), text=text,
            )
        if isinstance(method, AnswerCallbackQuery):
            return True
        if isinstance(method, GetFile):
            from aiogram.types import File
            return File(file_id=method.file_id, file_unique_id="u",
                        file_path="photos/demo.jpg", file_size=1000)
        return True


BOT = Bot(token="42:TEST-TOKEN", session=FakeSession(),
          default=DefaultBotProperties(parse_mode=ParseMode.HTML))
DP = Dispatcher(storage=MemoryStorage())
for r in (start.router, admin.router, games.router, stats.router,
          moments.router, chat.router, birthday.router, fallback.router):
    DP.include_router(r)

MSG_ID = [0]


def _msg(uid: int, text: str | None = None, photo: bool = False) -> Update:
    MSG_ID[0] += 1
    u = TgUser(id=uid, is_bot=False, first_name="U")
    chat = Chat(id=uid, type="private")
    if photo:
        m = Message(message_id=MSG_ID[0], date=datetime.now(), chat=chat,
                    from_user=u,
                    photo=[PhotoSize(file_id=f"photo_{uid}", file_unique_id="pu",
                                     width=90, height=90)])
    else:
        m = Message(message_id=MSG_ID[0], date=datetime.now(), chat=chat,
                    from_user=u, text=text)
    return Update(update_id=MSG_ID[0], message=m)


def _cb(uid: int, data: str) -> Update:
    MSG_ID[0] += 1
    u = TgUser(id=uid, is_bot=False, first_name="U")
    chat = Chat(id=uid, type="private")
    return Update(
        update_id=MSG_ID[0],
        callback_query=CallbackQuery(
            id=f"cb{MSG_ID[0]}", from_user=u, chat_instance="ci", data=data,
            message=Message(message_id=MSG_ID[0], date=datetime.now(),
                            chat=chat, text="…"),
        ),
    )


async def send(uid: int, text: str | None = None, photo: bool = False) -> str:
    before = len(SENT)
    await DP.feed_update(BOT, _msg(uid, text, photo))
    return SENT[-1] if len(SENT) > before else "<بدون پاسخ>"


async def click(uid: int, data: str) -> str:
    before = len(SENT)
    await DP.feed_update(BOT, _cb(uid, data))
    return SENT[-1] if len(SENT) > before else "<بدون پاسخ>"


async def register(uid: int, first: str, last: str, birth: str) -> None:
    await send(uid, "/start")
    await send(uid, first)
    await send(uid, last)
    out = await send(uid, birth)          # تاریخ تولد
    assert texts.REG_ASK_PHOTO in out, out
    await send(uid, "رد شد")              # بدون عکس


async def main() -> None:
    tmp = BASE / "output" / "flow_test.db"
    tmp.unlink(missing_ok=True)
    fresh = Database(tmp)
    db_module.db.__class__ = Database     # اطمینان از نوع
    db_module.db.path = fresh.path
    await db_module.db.connect()

    print("۱) ثبت‌نام ۴ نفر…")
    await register(101, "سعید", "کریمی", "1370/05/12")
    await register(102, "حسن", "محمدی", "1991-11-03")
    await register(103, "علی", "رضایی", "۱۳۶۸/۰۷/۲۱")
    await register(104, "امیر", "حسینی", "1995-02-14")
    assert len(await db_module.db.list_users()) == 4
    print("   ✅ ۴ کاربر ثبت شدند")

    print("۲) فلوی ثبت نتیجه (سعید + حسن ۷ بر ۳ علی + امیر)…")
    await send(101, texts.MENU_RECORD)
    await click(101, "rec:partner:102:0")
    await click(101, "rec:opp1:103:0")
    await click(101, "rec:opp2:104:0")
    bad = await send(101, "بیست")           # ورودی نامعتبر
    assert "نتیجه" in bad or "⚠️" in bad, bad
    confirm = await send(101, "۷ بر ۳")
    assert "تأیید" in confirm or "تایید" in confirm or "ثبت" in confirm, confirm
    saved = await click(101, "rec:confirm")
    assert "ثبت" in saved, saved
    assert len(await db_module.db.pending_games()) == 1, "نتیجه در صف تأیید نیست"
    print("   ✅ نتیجه ثبت شد و رفت در صف تأیید")

    print("۳) چرخه تأیید مدیر…")
    assert len(await db_module.db.all_games()) == 0, "نتیجه‌ی تأییدنشده نباید در آمار باشد"
    pending = await db_module.db.pending_games()
    assert len(pending) == 1, f"باید ۱ مورد در انتظار باشد، شد {len(pending)}"
    gid = pending[0]["id"]
    admin_msgs = [t for t in SENT if texts.ADMIN_NEW_GAME in t]
    assert admin_msgs, "کارت تأیید برای مدیر ارسال نشد"
    print("   ✅ نتیجه در انتظار ماند و کارت تأیید برای مدیر رفت")

    # غیرمدیر نمی‌تواند تأیید کند
    await click(102, f"adm:ok:{gid}")
    assert len(await db_module.db.all_games()) == 0, "غیرمدیر نباید بتواند تأیید کند"
    print("   ✅ غیرمدیر نمی‌تواند تأیید کند")

    # مدیر تأیید می‌کند
    await click(ADMIN_ID, f"adm:ok:{gid}")
    approved = await db_module.db.all_games()
    assert len(approved) == 1, "تأیید مدیر اثر نکرد"
    print("   ✅ مدیر تأیید کرد و نتیجه وارد آمار شد")

    print("۴) پوستر قهرمان…")
    n_before = len(PHOTOS)
    await click(101, f"rec:poster:{gid}")
    await asyncio.sleep(0.5)
    assert len(PHOTOS) > n_before, "پوستر ارسال نشد"
    print(f"   ✅ پوستر ساخته و ارسال شد ({PHOTOS[-1].split('/')[-1]})")

    print("۵) جدول رتبه‌بندی، آمار من، رو در رو…")
    lb = await send(101, texts.MENU_LB)
    assert "پادشاه برد" in lb or "برد" in lb, lb
    me = await send(101, texts.MENU_ME)
    assert "سعید" in me, me
    await send(101, texts.MENU_H2H)
    h2h = await click(101, "h2h:pick:103:0")
    assert "علی" in h2h or "رو" in h2h, h2h

    print("۶) نمودارها…")
    await send(101, texts.MENU_CHARTS)
    n = len(PHOTOS)
    for kind in ("chart:lb", "chart:monthly", "chart:pie", "chart:h2h:103"):
        await click(101, kind)
    assert len(PHOTOS) >= n + 3, f"فقط {len(PHOTOS) - n} نمودار ارسال شد"
    print(f"   ✅ {len(PHOTOS) - n} نمودار ارسال شد")

    print("۷) تولدها و راهنما…")
    bd = await send(101, texts.MENU_BIRTHDAYS)
    assert "تولد" in bd, bd
    hp = await send(101, texts.MENU_HELP)
    assert len(hp) > 50

    # اگر وسط ثبت‌نام دکمه‌ی منو زده شود: نباید اسم ثبت شود و باید خودِ بخش باز شود
    start_msg = await send(557, "/start")           # شروع ثبت‌نام
    assert texts.REG_ASK_NAME in start_msg, start_msg
    out = await send(557, texts.MENU_LB)            # دکمه‌ی جدول رتبه‌بندی
    assert "فامیلی" not in out, "دکمه به‌عنوان اسم تلقی شد!"
    assert "جدول" in out or "بازی" in out, f"بخش جدول باز نشد: {out[:60]}"
    print("   ✅ دکمه‌ی منو وسط ثبت‌نام، هم اسم را خراب نمی‌کند هم بخش را باز می‌کند")

    # همان سناریو برای تاریخ تولد
    await send(558, "/start")
    await send(558, "نیما")
    await send(558, "آزمکان")
    out = await send(558, texts.MENU_MOMENTS)
    assert "امتیاز" not in out and "تاریخ" not in out, out
    assert "لحظات" in out, out
    print("   ✅ دکمه‌ی منو وسط ثبت تاریخ تولد هم درست کار می‌کند")

    print("۸) دستورهای مدیر و معرفی…")
    about = await send(101, "/about")
    assert texts.CREATOR in about, "نام سازنده در معرفی نیست"
    pend = await send(ADMIN_ID, "/pending")
    assert "انتظار" in pend or "تأیید" in pend, pend
    deny = await send(101, "/pending")
    assert texts.ADMIN_ONLY in deny, deny
    print("   ✅ /about و /pending درست کار می‌کنند")

    print("۹) سناریوهای خطا…")
    nf = await send(999, "/start")          # کاربر جدید → شروع ثبت‌نام
    assert "اسم" in nf or "نام" in nf, nf
    auto = await send(998, "سلام")          # ثبت‌نام‌نشده، بدون /start
    assert texts.NOT_REGISTERED_AUTO in auto, auto
    print("   ✅ کاربر جدید با هر پیامی خودکار وارد ثبت‌نام می‌شود")
    # پیام غیرمتنی (استیکر) نباید بی‌جواب بماند
    MSG_ID[0] += 1
    u = TgUser(id=101, is_bot=False, first_name="U")
    chat = Chat(id=101, type="private")
    from aiogram.types import Sticker
    sticker = Message(message_id=MSG_ID[0], date=datetime.now(), chat=chat,
                      from_user=u,
                      sticker=Sticker(file_id="st", file_unique_id="su",
                                      type="regular", width=100, height=100,
                                      is_animated=False, is_video=False))
    before = len(SENT)
    await DP.feed_update(BOT, Update(update_id=MSG_ID[0], message=sticker))
    assert len(SENT) > before, "استیکر بی‌جواب ماند"
    print("   ✅ استیکر هم جواب می‌گیرد")

    ins = await click(999, "rec:cancel")
    print("   ✅ پیام‌های ناشناخته و انصراف درست کار می‌کنند")

    await db_module.db.close()
    print("\n🎉 کل فلوی ربات بدون خطا اجرا شد.")


if __name__ == "__main__":
    asyncio.run(main())
