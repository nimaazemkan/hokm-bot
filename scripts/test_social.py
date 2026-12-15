"""
تست قابلیت‌های جدید: گالری لحظات، پست در گروه، چت رله‌ای، تبریک تولد.
با ربات تلگرام شبیه‌سازی‌شده — بدون هیچ اتصال شبکه‌ای.
"""
from __future__ import annotations

import asyncio
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from aiogram import Bot, Dispatcher  # noqa: E402
from aiogram.client.default import DefaultBotProperties  # noqa: E402
from aiogram.client.session.base import BaseSession  # noqa: E402
from aiogram.enums import ParseMode  # noqa: E402
from aiogram.fsm.storage.memory import MemoryStorage  # noqa: E402
from aiogram.methods import (  # noqa: E402
    AnswerCallbackQuery, CopyMessage, EditMessageReplyMarkup, EditMessageText,
    GetFile, SendAnimation, SendDocument, SendMessage, SendPhoto, SendVideo,
    SendVideoNote, SetMessageReaction,
)
from aiogram.types import (  # noqa: E402
    CallbackQuery, Chat, Message, MessageId, PhotoSize, Sticker, Update,
    User as TgUser,
)

from hokm_bot import db as db_module  # noqa: E402
from hokm_bot import texts  # noqa: E402
from hokm_bot.config import ADMIN_ID  # noqa: E402
from hokm_bot.db import Database, User  # noqa: E402
from hokm_bot.handlers import (  # noqa: E402
    admin, birthday, chat, fallback, games, moments, start, stats,
)

SENT: list[str] = []                       # متن پیام‌های ارسالی
TARGETS: list[tuple[int, str]] = []        # (chat_id, متن/کپشن)


class FakeSession(BaseSession):
    async def close(self) -> None:
        pass

    async def stream_content(self, *a, **kw):
        from io import BytesIO

        from PIL import Image
        buf = BytesIO()
        Image.new("RGB", (100, 100), (90, 120, 90)).save(buf, "JPEG")
        yield buf.getvalue()

    async def make_request(self, bot, method, timeout=None):
        name = type(method).__name__
        if isinstance(method, CopyMessage):
            SENT.append(f"<copy {method.from_chat_id}#{method.message_id}>")
            TARGETS.append((method.chat_id, "<copy>"))
            return MessageId(message_id=len(SENT))
        if isinstance(method, (SendMessage, SendPhoto, SendVideo, SendAnimation,
                               SendDocument, SendVideoNote)):
            body = getattr(method, "text", None) or getattr(method, "caption", None) or ""
            SENT.append(body)
            TARGETS.append((method.chat_id, body))
            return Message(message_id=len(SENT), date=datetime.now(),
                           chat=Chat(id=method.chat_id, type="private"), text=body)
        if isinstance(method, (EditMessageText, EditMessageReplyMarkup)):
            if getattr(method, "text", None):
                SENT.append(method.text)
            return Message(message_id=1, date=datetime.now(),
                           chat=Chat(id=method.chat_id or 0, type="private"),
                           text=getattr(method, "text", None))
        if isinstance(method, (AnswerCallbackQuery, SetMessageReaction)):
            return True
        if isinstance(method, GetFile):
            from aiogram.types import File
            return File(file_id=method.file_id, file_unique_id="u",
                        file_path="photos/x.jpg", file_size=500)
        return True


BOT = Bot(token="42:TEST", session=FakeSession(),
          default=DefaultBotProperties(parse_mode=ParseMode.HTML))
DP = Dispatcher(storage=MemoryStorage())
for r in (start.router, admin.router, games.router, stats.router,
          moments.router, chat.router, birthday.router, fallback.router):
    DP.include_router(r)

MID = [0]


def _u(uid: int) -> TgUser:
    return TgUser(id=uid, is_bot=False, first_name="U")


def _msg(uid: int, text: str | None = None, photo: bool = False,
         caption: str | None = None, chat_id: int | None = None) -> Update:
    MID[0] += 1
    chat = Chat(id=chat_id or uid, type="group" if chat_id else "private",
                title="گروه تست" if chat_id else None)
    kwargs = {}
    if photo:
        kwargs["photo"] = [PhotoSize(file_id=f"ph{uid}", file_unique_id="p",
                                     width=90, height=90)]
    if caption:
        kwargs["caption"] = caption
    return Update(update_id=MID[0], message=Message(
        message_id=MID[0], date=datetime.now(), chat=chat,
        from_user=_u(uid), text=None if photo else text, **kwargs))


def _cb(uid: int, data: str) -> Update:
    MID[0] += 1
    return Update(update_id=MID[0], callback_query=CallbackQuery(
        id=f"c{MID[0]}", from_user=_u(uid), chat_instance="ci", data=data,
        message=Message(message_id=MID[0], date=datetime.now(),
                        chat=Chat(id=uid, type="private"), text="…")))


async def send(uid: int, text=None, photo=False, caption=None, chat_id=None) -> str:
    before = len(SENT)
    await DP.feed_update(BOT, _msg(uid, text, photo, caption, chat_id))
    return SENT[-1] if len(SENT) > before else "<بدون پاسخ>"


async def click(uid: int, data: str) -> str:
    before = len(SENT)
    await DP.feed_update(BOT, _cb(uid, data))
    return SENT[-1] if len(SENT) > before else "<بدون پاسخ>"


async def main() -> None:
    tmp = BASE / "output" / "social_test.db"
    tmp.unlink(missing_ok=True)
    db_module.db.path = str(tmp)
    await db_module.db.connect()

    for uid, fn, ln in [(101, "سعید", "کریمی"), (102, "حسن", "محمدی"),
                        (103, "علی", "رضایی"), (104, "امیر", "حسینی")]:
        await db_module.db.upsert_user(User(telegram_id=uid, first_name=fn,
                                            last_name=ln, birthdate="1990-05-12"))

    # ═══ ۱) گالری لحظات ═══
    print("۱) گالری لحظات…")
    out = await send(101, photo=True, caption="دست آخر، بلوف حسن 😂")
    assert texts.MOMENT_SAVED.format(n="۱") in out, out
    assert await db_module.db.count_moments() == 1
    await send(102, photo=True)
    assert await db_module.db.count_moments() == 2
    print("   ✅ عکس‌ها با کپشن در گالری ثبت شدند")

    before = len(SENT)
    await send(103, texts.MENU_MOMENTS)
    new = SENT[before:]
    assert any(texts.MOMENT_GALLERY_HEAD.format(n="۲") in m for m in new), new
    assert any("🎬 لحظه‌ای از" in m for m in new), new   # خود لحظه هم ارسال شده
    print("   ✅ گالری برای بقیه باز می‌شود و لحظه‌ها را نشان می‌دهد")

    # ═══ ۲) پست خودکار در گروه ═══
    print("۲) پست در گروه…")
    await DP.feed_update(BOT, _msg(ADMIN_ID, "/setgroup", chat_id=-100123))
    assert await db_module.db.get_setting("group_id") == "-100123"
    before = len(TARGETS)
    await send(104, photo=True, caption="لحظه‌ی برد!")
    group_msgs = [t for t in TARGETS[before:] if t[0] == -100123]
    assert group_msgs, "لحظه در گروه پست نشد"
    print("   ✅ /setgroup کار می‌کند و لحظه‌ها در گروه هم پست می‌شوند")

    # ═══ ۳) چت رله‌ای ═══
    print("۳) چت بین اعضا…")
    await send(101, texts.MENU_CHAT)
    before = len(SENT)
    await click(101, "chat:pick:102:0")
    started = SENT[before:]
    assert any("چت با حسن محمدی باز شد" in m for m in started), started
    before = len(TARGETS)
    await send(101, "سلام حسن، بیداری؟")
    relayed = [t for t in TARGETS[before:] if t[0] == 102]
    assert any(texts.CHAT_HEADER.format(name="سعید کریمی", date="")[:12] in t[1]
               or "سعید کریمی" in t[1] for t in relayed), relayed
    assert any("<copy>" in t[1] for t in relayed), "خود پیام رله نشد"
    print("   ✅ پیام با نام فرستنده به طرف مقابل رله شد")

    # پاسخ طرف مقابل با دکمه‌ی ↩️
    await click(102, "chat:open:101")
    before = len(TARGETS)
    await send(102, "آره، چیه؟")
    back = [t for t in TARGETS[before:] if t[0] == 101]
    assert back, "پاسخ به فرستنده‌ی اول نرسید"
    print("   ✅ پاسخ دوطرفه کار می‌کند")

    # خروج
    before = len(SENT)
    await send(102, texts.BTN_EXIT_CHAT)
    assert any(texts.CHAT_ENDED in m for m in SENT[before:]), SENT[before:]
    print("   ✅ خروج از چت درست است")

    # ═══ ۴) تبریک تولد ═══
    print("۴) تبریک تولد…")
    today = birthday.today_tehran()
    await db_module.db.upsert_user(User(
        telegram_id=105, first_name="رضا", last_name="صادقی",
        birthdate=today.isoformat()))
    before = len(TARGETS)
    n = await birthday.run_birthday_checks(BOT, force=True)
    assert n == 1, f"باید ۱ تبریک برود، رفت {n}"
    dm = [t for t in TARGETS[before:] if t[0] == 105]
    assert dm, "تبریک خصوصی نرسید"
    assert texts.BIRTHDAY_DM.format(name="رضا صادقی", from_name="نیما آزمکان")[:20] in dm[0][1], dm
    grp = [t for t in TARGETS[before:] if t[0] == -100123]
    assert grp, "اعلام تولد در گروه نرسید"
    print("   ✅ تبریک خصوصی + کارت + اعلام در گروه ارسال شد")

    # تکراری نباشد
    n2 = await birthday.run_birthday_checks(BOT, force=True)
    assert n2 == 0, "تبریک دوباره فرستاده شد!"
    print("   ✅ تبریک تکراری فرستاده نمی‌شود")

    # کارت ساخته شده؟
    card = Path("hokm_bot/assets/img/charts/birthday_105.png")
    assert card.exists(), "کارت تولد ساخته نشد"
    print(f"   ✅ کارت تولد ساخته شد ({round(card.stat().st_size/1024)} KB)")

    await db_module.db.close()
    print("\n🎉 همه‌ی قابلیت‌های جدید بدون خطا کار می‌کنند.")


if __name__ == "__main__":
    asyncio.run(main())
