"""
🩺 ابزار عیب‌یابی ربات باشگاه حکم
اجرا:  python doctor.py
خروجی را در فایل doctor-report.txt هم ذخیره می‌کند.
"""
from __future__ import annotations

import asyncio
import os
import platform
import socket
import sys
import traceback
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

REPORT: list[str] = []


def say(line: str = "") -> None:
    print(line)
    REPORT.append(line)


def head(title: str) -> None:
    say("")
    say("=" * 60)
    say(f" {title}")
    say("=" * 60)


async def test_direct() -> tuple[bool, str]:
    """اتصال مستقیم به api.telegram.org"""
    from aiogram import Bot
    from aiogram.client.session.aiohttp import AiohttpSession
    from hokm_bot.config import BOT_TOKEN

    session = AiohttpSession(timeout=15)
    bot = Bot(token=BOT_TOKEN, session=session)
    try:
        me = await bot.get_me()
        return True, f"@{me.username} ({me.first_name})"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:140]}"
    finally:
        await bot.session.close()


async def test_proxy(proxy: str) -> tuple[bool, str]:
    """اتصال از طریق پروکسی"""
    from aiogram import Bot
    from aiogram.client.session.aiohttp import AiohttpSession
    from hokm_bot.config import BOT_TOKEN

    session = AiohttpSession(proxy=proxy, timeout=15)
    bot = Bot(token=BOT_TOKEN, session=session)
    try:
        me = await bot.get_me()
        return True, f"@{me.username} ({me.first_name})"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:140]}"
    finally:
        await bot.session.close()


async def test_queue() -> tuple[bool, str]:
    """آیا نسخه‌ی دیگری از ربات در حال اجراست؟ پیام معطل مانده؟"""
    from aiogram import Bot
    from aiogram.client.session.aiohttp import AiohttpSession
    from hokm_bot.config import API_BASE_URL, BOT_TOKEN, PROXY_URL

    kwargs = {"timeout": 15}
    if PROXY_URL:
        kwargs["proxy"] = PROXY_URL
    if API_BASE_URL:
        from aiogram.client.telegram import TelegramAPIServer
        kwargs["api"] = TelegramAPIServer.from_base(API_BASE_URL.rstrip("/"))

    session = AiohttpSession(**kwargs)
    bot = Bot(token=BOT_TOKEN, session=session)
    try:
        ups = await bot.get_updates(timeout=0, limit=20)
        if ups:
            last = ups[-1]
            msg = last.message or last.callback_query
            who = getattr(msg, "from_user", None)
            return True, (f"{len(ups)} پیام در صف مانده — "
                          f"آخرین: «{getattr(msg, 'text', None) or getattr(msg, 'data', None)}» "
                          f"از {getattr(who, 'first_name', '?')}")
        return True, "صف خالی است (هیچ پیام معطلی نیست)"
    except Exception as e:
        text = str(e)
        if "Conflict" in text or "terminated by other" in text:
            return False, ("⛔️ یک نسخه‌ی دیگر از ربات همین حالا در حال اجراست! "
                           "اول آن پنجره را ببند.")
        return False, f"{type(e).__name__}: {text[:140]}"
    finally:
        await bot.session.close()


def test_local_port() -> tuple[bool, str]:
    """آیا نسخه‌ای از ربات روی همین کامپیوتر قفل پورت را گرفته؟"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 47123))
        return True, "پورت آزاد است (نسخه‌ای روی این کامپیوتر در حال اجرا نیست)"
    except OSError:
        return False, "پورت اشغال است → یک پنجره‌ی ربات روی این کامپیوتر باز است"
    finally:
        s.close()


def test_db() -> tuple[bool, str]:
    try:
        from hokm_bot.config import DB_PATH
        import sqlite3
        conn = sqlite3.connect(str(DB_PATH), timeout=5)
        conn.execute("CREATE TABLE IF NOT EXISTS _doctor_test (x INTEGER)")
        conn.execute("INSERT INTO _doctor_test VALUES (1)")
        conn.commit()
        n = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] if conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone() else "جدول users ساخته نشده"
        conn.execute("DROP TABLE _doctor_test")
        conn.commit()
        conn.close()
        return True, f"دیتابیس قابل نوشتن است — کاربران ثبت‌شده: {n}"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:140]}"


def test_assets() -> tuple[bool, str]:
    from hokm_bot.config import FONT_BOLD, FONT_REGULAR, CHAMPION_BG
    missing = [p.name for p in (FONT_REGULAR, FONT_BOLD, CHAMPION_BG) if not p.exists()]
    if missing:
        return False, "غایب: " + ", ".join(missing) + " (خودکار دانلود می‌شوند)"
    return True, "فونت و پس‌زمینه‌ی پوستر موجود است"


def mask(token: str) -> str:
    return token[:10] + "…" + token[-4:] if len(token) > 16 else "(خالی)"


async def main() -> int:
    head("🩺 عیب‌یابی ربات باشگاه حکم بازان میانه")
    say(f"زمان: {datetime.now().isoformat(timespec='seconds')}")
    say(f"سیستم: {platform.system()} {platform.release()} | "
        f"پایتون {sys.version.split()[0]}")

    try:
        from hokm_bot.config import (
            ADMIN_ID, API_BASE_URL, BOT_TOKEN, DB_PATH, PROXY_URL,
        )
    except Exception:
        say("❌ خواندن تنظیمات ناموفق بود:")
        say(traceback.format_exc())
        return finish(1)

    head("۱) تنظیمات فایل .env")
    say(f"BOT_TOKEN    : {mask(BOT_TOKEN)}  {'✅' if BOT_TOKEN else '❌ خالی است!'}")
    say(f"ADMIN_ID     : {ADMIN_ID}")
    say(f"PROXY_URL    : {PROXY_URL or '— (تنظیم نشده، اتصال مستقیم)'}")
    say(f"API_BASE_URL : {API_BASE_URL or '— (API رسمی تلگرام)'}")
    say(f"DB_PATH      : {DB_PATH}")

    head("۲) آیا نسخه‌ای از ربات همین حالا در حال اجراست؟")
    ok, msg = test_local_port()
    say(("✅ " if ok else "⚠️ ") + msg)

    head("۳) تست اتصال مستقیم به api.telegram.org")
    ok_direct, msg = await test_direct()
    say(("✅ " if ok_direct else "❌ ") + ("متصل شد: " + msg if ok_direct else msg))

    ok_proxy = False
    if PROXY_URL:
        head(f"۴) تست اتصال از طریق پروکسی ({PROXY_URL})")
        ok_proxy, msg = await test_proxy(PROXY_URL)
        say(("✅ " if ok_proxy else "❌ ") + ("متصل شد: " + msg if ok_proxy else msg))
    else:
        head("۴) پروکسی")
        say("— تنظیم نشده (اگر تست ۳ قرمز بود، راهنمای آخر را بخوان)")

    head("۵) وضعیت صف پیام‌ها و اجرای همزمان")
    if ok_direct or ok_proxy:
        ok_q, msg_q = await test_queue()
        say(("✅ " if ok_q else "⛔️ ") + msg_q)
    else:
        say("— چون اتصال برقرار نشد، این تست انجام نشد")

    head("۶) دیتابیس و فایل‌های گرافیکی")
    ok, msg = test_db()
    say(("✅ " if ok else "❌ ") + msg)
    ok, msg = test_assets()
    say(("✅ " if ok else "⚠️ ") + msg)

    head("📋 نتیجه‌گیری")
    if not (ok_direct or ok_proxy):
        say("مشکل: ربات نمی‌تواند به تلگرام وصل شود (فیلترینگ یا پروکسی اشتباه).")
        say("")
        say("راه‌حل‌ها به ترتیب:")
        say("  ۱) VPN را روی حالت TUN/System Proxy بگذار و دوباره اجرا کن")
        say("  ۲) پورت پروکسی VPN خودت را پیدا کن و در .env بنویس:")
        say("        PROXY_URL=socks5://127.0.0.1:10808")
        say("     (v2rayN=10808، Clash=7890، Hiddify=12334)")
        say("  ۳) ربات را روی سرور خارج از ایران اجرا کن")
        rc = 1
    elif not (ok_q if (ok_direct or ok_proxy) else True):
        say("اتصال سالم است ولی یک نسخه‌ی دیگر از ربات در حال اجراست.")
        say("همه‌ی پنجره‌های ربات را ببند و فقط یکی را اجرا کن.")
        rc = 1
    else:
        say("✅ همه‌چیز سالم است. با  python bot.py  ربات را روشن کن.")
        rc = 0

    return finish(rc)


def finish(rc: int) -> int:
    out = BASE / "doctor-report.txt"
    try:
        out.write_text("\n".join(REPORT) + "\n", encoding="utf-8")
        print()
        print(f"📄 گزارش ذخیره شد در: {out}")
        print("   همین فایل را برای پشتیبانی بفرست.")
    except Exception:
        pass
    return rc


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        sys.exit(130)
