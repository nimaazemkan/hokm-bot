"""
سیستم حساب: هر بازی تأییدشده، برای هر نفر از تیم برنده «+۲۵۰٬۰۰۰ تومان»
و برای هر نفر از تیم بازنده «−۲۵۰٬۰۰۰ تومان» ثبت می‌کند.

سکه‌ها به‌صورت تراکنش ذخیره می‌شوند (نه یک عدد ثابت)، تا سابقه و
امکان اصلاح دستی و ریست فصل وجود داشته باشد.
"""
from __future__ import annotations

import logging
import os

from .db import db

log = logging.getLogger("hokm.coins")

COIN_WIN = abs(int(os.getenv("COIN_WIN", "250000")))
COIN_LOSS = abs(int(os.getenv("COIN_LOSS", "250000")))


async def award_for_game(game: dict) -> list[tuple[int, int]]:
    """
    ثبت سکه‌های یک بازی تأییدشده.
    خروجی: [(user_id, delta), ...] — اگر قبلاً ثبت شده باشد، خالی برمی‌گردد.
    """
    gid = game["id"]
    # توجه: عمداً «اگر بازی سکه دارد، هیچ کاری نکن» را برنداشتیم —
    # add_coin_tx برای هر (بازی، کاربر) یکتا است، پس این تابع هم
    # idempotent است و هم می‌تواند سکه‌های ناقص را ترمیم کند.

    sa, sb = int(game["score_a"]), int(game["score_b"])
    if sa == sb:
        return []  # مساوی: سکه‌ای جابه‌جا نمی‌شود

    if sa > sb:
        winners = (game["team_a_p1"], game["team_a_p2"])
        losers = (game["team_b_p1"], game["team_b_p2"])
    else:
        winners = (game["team_b_p1"], game["team_b_p2"])
        losers = (game["team_a_p1"], game["team_a_p2"])

    result: list[tuple[int, int]] = []
    for uid in winners:
        if await db.add_coin_tx(uid, +COIN_WIN, gid, "game"):
            result.append((int(uid), +COIN_WIN))
    for uid in losers:
        if await db.add_coin_tx(uid, -COIN_LOSS, gid, "game"):
            result.append((int(uid), -COIN_LOSS))

    log.info("🪙 سکه‌های بازی %s ثبت شد: %s", gid, result)
    return result


async def revoke_for_game(game_id: int) -> None:
    """اگر بازیِ تأییدشده رد شود، سکه‌هایش برگردانده می‌شود."""
    await db.revoke_game_coins(game_id)


def coin_icon(balance: int) -> str:
    if balance >= 2_000_000:
        return "💎"
    if balance >= 1_000_000:
        return "👑"
    if balance > 0:
        return "💰"
    if balance == 0:
        return "⚪️"
    return "📉"
