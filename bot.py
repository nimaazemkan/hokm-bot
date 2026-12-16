"""نقطه اجرای ربات تلگرام باشگاه حکم."""
from __future__ import annotations

import asyncio
import logging
import os
import socket
import sys

from aiogram import BaseMiddleware, Bot, Dispatcher
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import CallbackQuery, Message
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage  # noqa: F401  (fallback)

from hokm_bot.config import (ADMIN_ID, API_BASE_URL, BOT_TOKEN, DB_PATH,
                             PROXY_URL)
from hokm_bot.fstorage import SQLiteStorage
from hokm_bot import backup
from hokm_bot.db import db
from hokm_bot.handlers import (admin, adminpanel, birthday, chat, fallback, games, moments, panel, start, stats, room)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("hokm")

NETWORK_HELP = """
════════════════════════════════════════════════════════════
❌  اتصال به تلگرام برقرار نشد.

اگر در ایران هستی، معمولاً به این دلیل است که دسترسی به
api.telegram.org مسدود شده. سه راه حل:

۱) VPN را روشن کن و دوباره اجرا کن
   (بهترین حالت: حالت TUN / سیستم‌گستر v2rayN یا Hiddify)

۲) اگر VPNات فقط پروکسی محلی می‌دهد، آدرسش را در فایل .env بگذار:
       PROXY_URL=socks5://127.0.0.1:10808
       PROXY_URL=http://127.0.0.1:8080
   (پورت را از برنامه‌ی VPN خودت بردار — در v2rayN معمولاً 10808
    و در بعضی برنامه‌ها 10809 یا 7890 است)

۳) ربات را روی یک سرور خارج از ایران اجرا کن (بهترین و پایدارترین).

بعد از هر تغییر، همین فایل را دوباره اجرا کن.
════════════════════════════════════════════════════════════
"""


# برای اجرای دوره‌ای (مثلاً GitHub Actions): بعد از این تعداد ثانیه خودش می‌خوابد
RUN_SECONDS = int(os.getenv("RUN_SECONDS") or 0)

# در GitHub Actions: نسخه‌برداری از دیتابیس را خودِ ربات انجام می‌دهد
# (حلقه‌ی پس‌زمینه‌ی شل در Actions کشته می‌شود، پس این کار درون پروسه است)
CI_SNAPSHOT = os.getenv("CI_SNAPSHOT") == "1"

_LOCK_SOCK: socket.socket | None = None
LOCK_PORT = 47123


def acquire_single_instance() -> bool:
    """
    اجازه نمی‌دهد دو نسخه‌ی ربات همزمان روی یک توکن اجرا شوند؛
    وگرنه پیام‌های کاربران بین دو نسخه گم می‌شوند و «هیچ دکمه‌ای کار نمی‌کند».
    """
    global _LOCK_SOCK
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # نکته: SO_REUSEADDR را عمداً ست نمی‌کنیم (در ویندوز اجازه‌ی اشتراک پورت می‌دهد)
    try:
        s.bind(("127.0.0.1", LOCK_PORT))
        s.listen(1)
        _LOCK_SOCK = s
        return True
    except OSError:
        return False


def build_session() -> AiohttpSession:
    """ساخت session با پشتیبانی پروکسی و آدرس جایگزین API."""
    kwargs = {}
    if PROXY_URL:
        kwargs["proxy"] = PROXY_URL
        log.info("🔌 استفاده از پروکسی: %s", PROXY_URL)
    if API_BASE_URL:
        kwargs["api"] = TelegramAPIServer.from_base(API_BASE_URL.rstrip("/"))
        log.info("🌐 استفاده از API جایگزین: %s", API_BASE_URL)
    return AiohttpSession(**kwargs)


class LogUpdates(BaseMiddleware):
    """همه‌ی پیام‌ها را در لاگ می‌نویسد تا اگر کسی گیر کرد بفهمیم کجاست."""

    async def __call__(self, handler, event, data):
        try:
            kind = type(event).__name__
            inner = (getattr(event, "message", None)
                     or getattr(event, "callback_query", None) or event)
            who = getattr(inner, "from_user", None)
            text = getattr(inner, "text", None) or getattr(inner, "caption", None)
            cbd = getattr(inner, "data", None)
            photo = "📷" if getattr(inner, "photo", None) else ""
            state = "-"
            if isinstance(inner, Message) and "state" in data:
                state = await data["state"].get_state()
            log.info("📨 %s user=%s (%s) text=%r cb=%r photo=%s state=%s",
                     kind, getattr(who, "id", "-"),
                     getattr(who, "first_name", "-"), text, cbd, photo, state)
        except Exception:
            pass
        return await handler(event, data)


async def main() -> None:
    if not BOT_TOKEN:
        print(
            "❌ توکن ربات پیدا نشد!\n\n"
            "۱. به @BotFather در تلگرام برو و دستور /newbot بزن\n"
            "۲. توکن رو در فایل .env کنار پروژه بذار:\n"
            "   BOT_TOKEN=123456:ABC-your-token\n"
            "۳. دوباره اجرا کن: python bot.py",
            file=sys.stderr,
        )
        sys.exit(1)

    if not acquire_single_instance():
        print(
            "\n⛔️ یک نسخه‌ی دیگر از ربات همین حالا در حال اجراست!\n\n"
            "همه‌ی پنجره‌های ربات را ببند (یا Ctrl+C بزن) و بعد دوباره اجرا کن.\n"
            "اگر مطمئنی هیچ پنجره‌ای باز نیست، کامپیوتر را یک بار ری‌استارت کن.\n",
            file=sys.stderr,
        )
        sys.exit(1)

    session = build_session()
    bot = Bot(
        token=BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # ── تست اتصال با پیام واضح فارسی ──
    try:
        me = await bot.get_me()
        log.info("🤖 متصل به تلگرام: %s (@%s)", me.first_name, me.username)
    except Exception as e:
        print(NETWORK_HELP, file=sys.stderr)
        log.error("جزئیات خطا: %s: %s", type(e).__name__, e)
        await bot.session.close()
        sys.exit(1)

    await db.connect()
    # وضعیت گفتگوها روی دیسک می‌ماند → با ری‌استارت، کاربر وسط ثبت‌نام نمی‌ماند
    dp = Dispatcher(storage=SQLiteStorage(str(DB_PATH)))
    dp.update.outer_middleware(LogUpdates())   # همه‌ی انواع آپدیت را لاگ کن

    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(adminpanel.router)  # پنل مدیر، تنظیم سکه‌ها
    dp.include_router(panel.router)       # پنل کاربر و جدول سکه‌ها
    dp.include_router(games.router)
    dp.include_router(stats.router)
    dp.include_router(moments.router)   # گالری لحظات (فقط وقتی وسط فلوی دیگری نیست)
    dp.include_router(room.router)   # گفتگوی گروهی (اتاق مشترک)
    dp.include_router(chat.router)      # چت رله‌ای
    dp.include_router(birthday.router)  # /birthday و /setgroup
    dp.include_router(fallback.router)  # آخر از همه

    log.info("ربات حکم روشن شد ✅ — مدیر: %s", ADMIN_ID)
    try:
        # پیام‌های در صف را دور نریز؛ با هر ری‌استارت پیام‌های کاربران گم نشود
        try:
            await bot.delete_webhook(drop_pending_updates=False)
        except Exception as e:
            log.warning("delete_webhook ناموفق بود (%s) — ادامه می‌دهیم", e)
        # زمان‌بند تبریک تولد
        task = asyncio.create_task(birthday.birthday_loop(bot))

        # پشتیبان دیتابیس در کانال آرشیو — در شروع هر اجرا و هر ۶ ساعت
        async def _backup_loop() -> None:
            while True:
                try:
                    await backup.send_backup_to_archive(bot)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    log.warning("پشتیبان‌گیری ناموفق: %s", e)
                await asyncio.sleep(6 * 3600)

        backup_task = asyncio.create_task(_backup_loop())

        snap_task = None
        if CI_SNAPSHOT:
            from hokm_bot import ci_snapshot

            async def _snapshot_loop() -> None:
                while True:
                    try:
                        await asyncio.to_thread(ci_snapshot.main)
                    except asyncio.CancelledError:
                        raise
                    except Exception as e:
                        log.warning("نسخه‌برداری ناموفق: %s", e)
                    await asyncio.sleep(int(os.getenv("SNAPSHOT_MINUTES", "10")) * 60)

            snap_task = asyncio.create_task(_snapshot_loop())
            log.info("💾 نسخه‌برداری خودکار از دیتابیس فعال است (هر ۳۰ دقیقه)")

        # خاموشی نرم برای اجرای دوره‌ای
        if RUN_SECONDS > 0:
            async def _stopper() -> None:
                await asyncio.sleep(RUN_SECONDS)
                log.info("⏱ زمان اجرا تمام شد — خاموشی نرم")
                await dp.stop_polling()

            asyncio.create_task(_stopper())
            log.info("⏱ اجرای محدود: %s ثانیه", RUN_SECONDS)
        try:
            await dp.start_polling(bot)
        finally:
            task.cancel()
            backup_task.cancel()
            if snap_task:
                snap_task.cancel()
    finally:
        await db.close()
        await dp.storage.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
