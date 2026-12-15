"""تست سیستم سکه: اعطا، ضدتکرار، برگشت و ریست."""
import asyncio
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_ID"] = "153365407"

from hokm_bot.coins import COIN_LOSS, COIN_WIN, award_for_game, revoke_for_game
from hokm_bot.db import User, db

ok = 0
fail = 0


def check(cond: bool, label: str) -> None:
    global ok, fail
    if cond:
        ok += 1
        print(f"   ✅ {label}")
    else:
        fail += 1
        print(f"   ❌ {label}")


async def main() -> None:
    await db.connect()
    ids = [1001, 1002, 1003, 1004]
    for i, name in enumerate(["نیما", "حسن", "سعید", "علی"]):
        await db.upsert_user(User(telegram_id=ids[i], first_name=name, last_name="آزمکان"))

    # بازی ۱: تیم الف (نیما+حسن) ۷ — تیم ب (سعید+علی) ۳
    g1 = await db.add_game(recorded_by=1001, team_a=(1001, 1002),
                           team_b=(1003, 1004), score_a=7, score_b=3,
                           status="approved")
    game1 = await db.get_game(g1)
    print("\n۱) بازی برده تیم الف:")
    awarded = await award_for_game(game1)
    check(len(awarded) == 4, "چهار تراکنش ثبت شد (۲ برنده، ۲ بازنده)")
    check(await db.coin_balance(1001) == COIN_WIN, f"نیما (برنده) = {COIN_WIN}")
    check(await db.coin_balance(1002) == COIN_WIN, f"حسن (برنده) = {COIN_WIN}")
    check(await db.coin_balance(1003) == -COIN_LOSS, f"سعید (بازنده) = {-COIN_LOSS}")
    check(await db.coin_balance(1004) == -COIN_LOSS, f"علی (بازنده) = {-COIN_LOSS}")

    print("\n۲) ضدتکرار (تأیید دوباره‌ی همان بازی):")
    again = await award_for_game(game1)
    check(again == [], "بار دوم هیچ تراکنشی ثبت نشد")
    check(await db.coin_balance(1001) == COIN_WIN, "موجودی نیما تغییر نکرد")

    # بازی ۲: تیم ب برنده
    g2 = await db.add_game(recorded_by=1003, team_a=(1001, 1002),
                           team_b=(1003, 1004), score_a=4, score_b=7,
                           status="approved")
    game2 = await db.get_game(g2)
    print("\n۳) بازی دوم — برد تیم ب:")
    await award_for_game(game2)
    check(await db.coin_balance(1003) == 0, "سعید: -250 + 250 = 0")
    check(await db.coin_balance(1001) == 0, "نیما: +250 - 250 = 0")

    # بازی ۳: مساوی
    g3 = await db.add_game(recorded_by=1002, team_a=(1001, 1003),
                           team_b=(1002, 1004), score_a=5, score_b=5,
                           status="approved")
    print("\n۴) بازی مساوی:")
    drew = await award_for_game(await db.get_game(g3))
    check(drew == [], "مساوی هیچ سکه‌ای جابه‌جا نمی‌کند")

    print("\n۵) تنظیم دستی توسط مدیر:")
    await db.add_coin_tx(1001, 1000, None, "manual")
    check(await db.coin_balance(1001) == 1000, "۱۰۰۰ سکه دستی اضافه شد")

    print("\n۶) رد کردن بازی تأییدشده (برگشت سکه‌ها):")
    await revoke_for_game(g2)
    check(await db.coin_balance(1003) == -COIN_LOSS, "سکه‌های بازی ۲ برگشت")
    check(not await db.game_has_coins(g2), "بازی ۲ دیگر سکه ندارد")

    print("\n۷) ریست فصل (فقط سکه‌های بازی):")
    n = await db.reset_coins("game")
    check(n > 0, f"{n} تراکنش بازی پاک شد")
    check(await db.coin_balance(1001) == 1000, "سکه‌ی دستی مدیر باقی ماند")
    check(await db.coin_balance(1003) == 0, "سکه‌های بازی صفر شد")

    print("\n۸) سابقه‌ی سکه:")
    hist = await db.coin_history(1001, 5)
    check(len(hist) >= 1, f"{len(hist)} تراکنش در سابقه")

    await db.close()
    print(f"\n{'🎉 همه‌ی تست‌ها موفق' if fail == 0 else '⚠️ چند تست ناموفق'} — {ok} موفق، {fail} ناموفق")
    sys.exit(0 if fail == 0 else 1)


asyncio.run(main())
