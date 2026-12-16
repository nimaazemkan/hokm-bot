"""تست گفتگوی گروهی: اتاق مشترک، پخش پیام، و خروج با دکمه‌های منو."""
from __future__ import annotations
import asyncio, os, sys, tempfile
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage, SendPhoto, SendVideo, SendSticker, SendVoice
from aiogram.types import CallbackQuery, Chat, Message, Update, User as TgUser

from hokm_bot import texts
from hokm_bot.config import ADMIN_ID
from hokm_bot.db import User, db
from hokm_bot.handlers import chat, room, start, stats

SENT: list[tuple[int, str]] = []   # (مقصد، متن)

class FakeSession(BaseSession):
    async def close(self): pass
    async def stream_content(self, *a, **kw):
        yield b""
    async def make_request(self, bot, method, timeout=None):
        name = type(method).__name__
        if isinstance(method, SendMessage):
            SENT.append((int(method.chat_id), method.text or ""))
            return Message(message_id=len(SENT), date=datetime.now(),
                           chat=Chat(id=method.chat_id, type="private"), text=method.text)
        if isinstance(method, (SendPhoto, SendVideo, SendVoice, SendSticker)):
            SENT.append((int(method.chat_id), f"[{name}]"))
            return Message(message_id=len(SENT), date=datetime.now(),
                           chat=Chat(id=method.chat_id, type="private"))
        if isinstance(method, EditMessageText):
            SENT.append((int(method.chat_id or 0), method.text or ""))
            return Message(message_id=1, date=datetime.now(),
                           chat=Chat(id=method.chat_id or 0, type="private"), text=method.text)
        if isinstance(method, AnswerCallbackQuery):
            return True
        return True

BOT = Bot(token="42:T", session=FakeSession(), default=DefaultBotProperties(parse_mode=ParseMode.HTML))
DP = Dispatcher(storage=MemoryStorage())
for r in (start.router, room.router, chat.router, stats.router):
    DP.include_router(r)

N = [0]
def _u(uid, text=None):
    N[0] += 1
    return Update(update_id=N[0], message=Message(
        message_id=N[0], date=datetime.now(), chat=Chat(id=uid, type="private"),
        from_user=TgUser(id=uid, is_bot=False, first_name="U"), text=text))

def _cb(uid, data):
    N[0] += 1
    return Update(update_id=N[0], callback_query=CallbackQuery(
        id=f"c{N[0]}", from_user=TgUser(id=uid, is_bot=False, first_name="U"),
        chat_instance="ci", data=data,
        message=Message(message_id=N[0], date=datetime.now(),
                        chat=Chat(id=uid, type="private"), text="…")))

ok = fail = 0
def check(c, l):
    global ok, fail
    ok, fail = (ok+1, fail) if c else (ok, fail+1)
    print(("   ✅ " if c else "   ❌ ") + l)

async def main():
    await db.connect()
    ids = [ADMIN_ID, -900001, -900002]
    for i, n in enumerate(["نیما", "حسن", "سعید"]):
        await db.upsert_user(User(telegram_id=ids[i], first_name=n, last_name="آزمکان"))

    print("\n۱) منوی چت:")
    SENT.clear()
    await DP.feed_update(BOT, _u(ADMIN_ID, texts.MENU_CHAT))
    txt = SENT[-1][1] if SENT else ""
    check("گفتگوی باشگاه" in txt, "منوی گفتگو آمد")
    check("گفتگوی همه" in txt and "چت خصوصی" in txt, "هر دو گزینه معرفی شدند")

    print("\n۲) ورود به اتاق:")
    SENT.clear()
    await DP.feed_update(BOT, _cb(ADMIN_ID, "room:open"))
    txt = " ".join(t for _, t in SENT)
    check("در گفتگوی گروهی هستی" in txt, "پیام ورود آمد")
    check("۲ بازیکن" in txt, "تعداد افراد حاضر گفته شد")

    print("\n۳) فرستادن پیام به همه:")
    SENT.clear()
    await DP.feed_update(BOT, _u(ADMIN_ID, "سلام بچه‌ها، امشب بازی داریم؟"))
    targets = [c for c, t in SENT if "سلام بچه‌ها" in t]
    check(sorted(targets) == sorted([-900001, -900002]),
          f"پیام برای هر دو نفر رفت (مقصدها: {targets})")
    check(all("نیما آزمکان" in t for _, t in SENT if "سلام بچه‌ها" in t),
          "اسم فرستنده بالای پیام هست")
    check(any("✅ برای ۲ نفر" in t for _, t in SENT), "تأیید ارسال آمد")
    check(all(c != ADMIN_ID for c, t in SENT if "سلام بچه‌ها" in t),
          "برای خودِ فرستنده پیام تکراری نرفت")

    print("\n۴) دکمه‌های منو در حین چت (نباید پیام پخش شود):")
    SENT.clear()
    await DP.feed_update(BOT, _u(ADMIN_ID, texts.MENU_ME))
    check(not any("👤" in t for _, t in SENT), "دکمه‌ی منو به‌عنوان پیام چت پخش نشد")
    check(len(SENT) > 0, "خودِ منو جواب داد (کار خودش را کرد)")

    print("\n۵) خروج با دکمه:")
    await DP.feed_update(BOT, _cb(ADMIN_ID, "room:open"))   # دوباره وارد شو
    SENT.clear()
    await DP.feed_update(BOT, _u(ADMIN_ID, texts.BTN_EXIT_CHAT))
    check(any("بیرون آمدی" in t for _, t in SENT), "خروج با دکمه‌ی پایان انجام شد")
    SENT.clear()
    await DP.feed_update(BOT, _u(ADMIN_ID, "این پیام دیگر نباید پخش شود"))
    check(not any("👤" in t for _, t in SENT), "بعد از خروج پیامی پخش نمی‌شود")

    print("\n۶) لینک گروه (دستی):")
    await db.set_setting("chat_link", "https://t.me/+TESTLINK")
    SENT.clear()
    await DP.feed_update(BOT, _u(ADMIN_ID, texts.MENU_CHAT))
    check(len(SENT) > 0, "منو با لینک گروه ساخته شد")

    print(f"\n{'🎉 همه‌ی تست‌ها موفق' if not fail else '❌ خطا'} — {ok} موفق، {fail} ناموفق")
    await db.conn.close()

asyncio.run(main())
