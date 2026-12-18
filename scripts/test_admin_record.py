"""تست مستقل: مدیر می‌تواند نتیجه‌ی چهار بازیکن دیگر را ثبت کند."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "scripts"))

from test_flow import BOT, DP, PHOTOS, SENT, _cb, _msg, register  # noqa: E402
from hokm_bot import db as db_module  # noqa: E402
from hokm_bot.config import ADMIN_ID  # noqa: E402
from hokm_bot.db import Database  # noqa: E402
from hokm_bot import texts  # noqa: E402


async def main() -> None:
    path = BASE / "output" / "admin_record_test.db"
    path.unlink(missing_ok=True)
    fresh = Database(path)
    db_module.db.__class__ = Database
    db_module.db.path = fresh.path
    await db_module.db.connect()

    await register(ADMIN_ID, "نیما", "آزمکان", "1983-09-11")
    for uid, first, last in (
        (801, "بازیکن", "یک"), (802, "بازیکن", "دو"),
        (803, "بازیکن", "سه"), (804, "بازیکن", "چهار"),
    ):
        await register(uid, first, last, "1990-01-01")

    await DP.feed_update(BOT, _msg(ADMIN_ID, texts.MENU_RECORD))
    assert "تیم الف" in SENT[-1], SENT[-1]

    for callback in (
        "rec:admin_a1:801:0", "rec:admin_a2:802:0",
        "rec:admin_b1:803:0", "rec:admin_b2:804:0",
    ):
        await DP.feed_update(BOT, _cb(ADMIN_ID, callback))
    await DP.feed_update(BOT, _msg(ADMIN_ID, "۷ بر ۳"))
    assert any("تیم الف" in t and "تیم ب" in t for t in SENT[-3:]), SENT[-3:]
    await DP.feed_update(BOT, _cb(ADMIN_ID, "rec:confirm"))

    games = await db_module.db.all_games()
    assert len(games) == 1, games
    g = games[0]
    assert g["recorded_by"] == ADMIN_ID, g
    assert (g["team_a_p1"], g["team_a_p2"], g["team_b_p1"], g["team_b_p2"]) == (801, 802, 803, 804), g
    assert g["status"] == "approved", g
    assert len(PHOTOS) >= 1, "قاب نتیجه ارسال نشد"
    print("✅ مدیر بدون حضور در تیم‌ها، چهار بازیکن را انتخاب و نتیجه را ثبت کرد.")
    print("✅ نتیجه با recorded_by مدیر ذخیره و خودکار تأیید شد.")
    print("✅ مسیر ارسال قاب نتیجه هم اجرا شد.")
    await db_module.db.conn.close()


if __name__ == "__main__":
    asyncio.run(main())
