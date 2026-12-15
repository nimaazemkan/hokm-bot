"""تست رگرسیون: تأیید خودکار مدیر هم باید برای «هر ۴ نفر» سکه بدهد."""
import asyncio, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_PATH"] = tempfile.mktemp(suffix=".db")
os.environ["ADMIN_ID"] = "153365407"

from hokm_bot.coins import COIN_LOSS, COIN_WIN, award_for_game
from hokm_bot.db import User, db

ok = fail = 0
def check(c, l):
    global ok, fail
    ok, fail = (ok+1, fail) if c else (ok, fail+1)
    print(("   ✅ " if c else "   ❌ ") + l)


async def main():
    await db.connect()
    ids = [153365407, -900001, -900002, -900003]
    for i, n in enumerate(["نیما", "حسن", "سعید", "علی"]):
        await db.upsert_user(User(telegram_id=ids[i], first_name=n, last_name="آزمکان"))

    # همان سناریوی کاربر: مدیر ثبت می‌کند و بازی مستقیم approved می‌شود
    g = await db.add_game(recorded_by=153365407, team_a=(153365407, -900001),
                          team_b=(-900002, -900003), score_a=7, score_b=3, status="approved")
    print("\n۱) تأیید خودکار مدیر (بازی approved بدون عبور از دکمه تأیید):")
    awarded = await award_for_game(await db.get_game(g))
    check(len(awarded) == 4, "هر ۴ نفر تراکنش گرفتند")
    check(await db.coin_balance(153365407) == COIN_WIN, "نیما +۲۵۰")
    check(await db.coin_balance(-900001) == COIN_WIN, "حسن +۲۵۰")
    check(await db.coin_balance(-900002) == -COIN_LOSS, "سعید −۲۵۰")
    check(await db.coin_balance(-900003) == -COIN_LOSS, "علی −۲۵۰")

    print("\n۲) ضدتکرار: اجرای دوباره نباید چیزی اضافه کند:")
    again = await award_for_game(await db.get_game(g))
    check(again == [], "بار دوم خالی برگشت")
    check(await db.coin_balance(153365407) == COIN_WIN, "موجودی تغییر نکرد")

    print("\n۳) ترمیم بازی ناقص (فقط یک نفر سکه گرفته بود):")
    g2 = await db.add_game(recorded_by=153365407, team_a=(153365407, -900001),
                           team_b=(-900002, -900003), score_a=3, score_b=7, status="approved")
    await db.add_coin_tx(-900002, COIN_WIN, g2, "game")   # عمداً فقط یک نفر
    fixed = await award_for_game(await db.get_game(g2))
    check(len(fixed) == 3, f"۳ تراکنش جاافتاده ترمیم شد (شد: {len(fixed)})")
    cur = await db.conn.execute("SELECT COUNT(*) FROM coin_tx WHERE game_id=? AND user_id=?", (g2, -900002))
    check((await cur.fetchone())[0] == 1, "سکه‌ی سعید در این بازی دوباره ثبت نشد (بدون شمارش مضاعف)")
    check(await db.coin_balance(-900002) == 0, "جمع سعید: −۲۵۰ (باخت بازی ۱) + ۲۵۰ (برد بازی ۲) = ۰")
    check(await db.coin_balance(153365407) == COIN_WIN - COIN_LOSS, "نیما ۲۵۰−۲۵۰ = ۰")
    check(await db.coin_balance(-900003) == COIN_WIN - COIN_LOSS, "علی ۲۵۰−۲۵۰ = ۰")

    print(f"\n{'🎉 همه‌ی تست‌ها موفق' if not fail else '❌ خطا'} — {ok} موفق، {fail} ناموفق")
    await db.conn.close()

asyncio.run(main())
