"""
Connection test — run this first if the bot does not start.
Usage:  python check_network.py
It reads PROXY_URL / API_BASE_URL from .env automatically.
"""
from __future__ import annotations

import asyncio
import sys

from hokm_bot.config import API_BASE_URL, BOT_TOKEN, PROXY_URL
from bot import build_session


async def main() -> int:
    if not BOT_TOKEN:
        print("[ERROR] BOT_TOKEN is empty in .env")
        return 1

    print("=" * 58)
    print(" HOKM BOT - connection test")
    print("=" * 58)
    print(" proxy      :", PROXY_URL or "(none - direct)")
    print(" api base   :", API_BASE_URL or "(official api.telegram.org)")
    print("-" * 58)

    from aiogram import Bot

    session = build_session()
    bot = Bot(token=BOT_TOKEN, session=session)
    try:
        me = await bot.get_me()
        print(" [OK] Connected to Telegram")
        print("      name     :", me.first_name)
        print("      username : @" + (me.username or "-"))
        print("=" * 58)
        print(" Everything is fine. Now run:  python bot.py")
        return 0
    except Exception as e:
        print(" [FAIL] Could not reach Telegram")
        print("        ", type(e).__name__, "-", str(e)[:160])
        print("-" * 58)
        print(" Fix options:")
        print("  1) Turn on your VPN (TUN / system-wide mode), then run again.")
        print("  2) Put your local proxy in .env, e.g.:")
        print("         PROXY_URL=socks5://127.0.0.1:10808")
        print("     (check the port inside your VPN app: v2rayN 10808,")
        print("      Hiddify 12334, Clash 7890 ...)")
        print("  3) Run the bot on a server outside Iran (most stable).")
        print("=" * 58)
        return 1
    finally:
        await bot.session.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
