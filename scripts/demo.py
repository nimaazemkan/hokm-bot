"""
دموی کامل باشگاه حکم: دیتابیس نمونه + آمار + نمودارها + پوستر قهرمان.
خروجی‌ها: /home/user/output/
"""
from __future__ import annotations

import asyncio
import random
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from hokm_bot import charts, texts  # noqa: E402
from hokm_bot.champion import build_poster  # noqa: E402
from hokm_bot.db import (  # noqa: E402
    Database, User, head_to_head, leaderboard, monthly_series, user_stats,
)
from hokm_bot.handlers.games import parse_score  # noqa: E402
from hokm_bot.handlers.stats import _lb_text  # noqa: E402
from hokm_bot.utils import fa_date, fa_num, next_birthday, parse_user_date  # noqa: E402

OUT = BASE / "output"
OUT.mkdir(exist_ok=True)
CHARTS_OUT = OUT / "charts"
IMG = BASE / "hokm_bot" / "assets" / "img"


async def main() -> None:
    # ── ۱) تست ابزارها ────────────────────────────────────
    assert parse_score("7-3") == (7, 3)
    assert parse_score("7 بر 3") == (7, 3)
    assert parse_score("۷ بر ۳") == (7, 3)
    assert parse_score("۵:۲") == (5, 2)
    assert parse_score("خالی") is None
    assert parse_user_date("1403/05/12") is not None
    assert parse_user_date("1990-05-12").isoformat() == "1990-05-12"
    nb = next_birthday("1990-05-12", datetime.now().date())
    assert nb is not None
    print("✅ ابزارها (تاریخ/امتیاز/تولد) درست کار می‌کنن")

    # ── ۲) دیتابیس نمونه ──────────────────────────────────
    db_path = OUT / "hokm_demo.db"
    db_path.unlink(missing_ok=True)
    db = Database(db_path)
    await db.connect()

    people = [
        (1001, "سعید", "کریمی", "1990-05-12"),
        (1002, "حسن", "محمدی", "1992-11-03"),
        (1003, "علی", "رضایی", "1988-07-21"),
        (1004, "امیر", "حسینی", "1995-02-14"),
        (1005, "محمد", "جعفری", "1991-09-30"),
        (1006, "رضا", "صادقی", "1993-04-08"),
    ]
    for uid, fn, ln, bd in people:
        await db.upsert_user(User(telegram_id=uid, first_name=fn, last_name=ln,
                                  birthdate=bd))
    users = await db.list_users()

    # بازی‌های شبیه‌سازی‌شده ۶ ماه اخیر با مهارت متفاوت
    skills = {1001: 0.63, 1002: 0.55, 1003: 0.50, 1004: 0.47, 1005: 0.44, 1006: 0.40}
    random.seed(42)
    now = datetime.now()
    for _ in range(60):
        ids = random.sample(list(skills), 4)
        t_a, t_b = ids[:2], ids[2:]
        p = (skills[t_a[0]] + skills[t_a[1]]) / sum(skills[x] for x in ids)
        a_wins = random.random() < p
        sa, sb = (7, random.randint(0, 6)) if a_wins else (random.randint(0, 6), 7)
        played = (now - timedelta(days=random.randint(0, 175),
                                  hours=random.randint(0, 12),
                                  minutes=random.randint(0, 59))
                  ).isoformat(timespec="seconds")
        await db.add_game(random.choice(ids), t_a, t_b, sa, sb, played_at=played)

    games = await db.all_games()
    print(f"✅ {fa_num(len(games))} بازی نمونه ثبت شد")

    # ── ۳) آمار و جدول ────────────────────────────────────
    rows = leaderboard(games, users)
    lb_txt = _lb_text(rows, 0)
    (OUT / "leaderboard.txt").write_text(lb_txt, encoding="utf-8")
    print("\n" + lb_txt + "\n")

    me = 1001
    s = user_stats(games, me)
    print(f"📊 آمار سعید: بازی {fa_num(s['games'])} | برد {fa_num(s['wins'])} | "
          f"٪{fa_num(s['rate'])} | رکورد برد پیاپی {fa_num(s['streak_best'])}")

    h = head_to_head(games, 1001, 1003)
    print(f"⚔️ سعید vs علی: {fa_num(h['games'])} بازی، "
          f"برد سعید {fa_num(h['x_wins'])}، برد علی {fa_num(h['y_wins'])}")

    series = monthly_series(games, 1001)
    print("📈 روند ماهانه سعید:",
          ", ".join(f"{fa_num(m)}:٪{fa_num(round(100 * w / g))}"
                    for m, g, w in series))

    # ── ۴) نمودارها ───────────────────────────────────────
    CHARTS_OUT.mkdir(exist_ok=True)
    made = []
    for fn, name in [
        (charts.leaderboard_chart(rows), "chart_leaderboard.png"),
        (charts.monthly_chart(series, "سعید"), "chart_monthly.png"),
        (charts.results_pie(s["wins"], s["losses"], s["draws"]), "chart_pie.png"),
        (charts.h2h_chart("سعید", "علی", h["x_wins"], h["y_wins"], h["draws"]),
         "chart_h2h.png"),
    ]:
        if fn:
            dst = CHARTS_OUT / name
            shutil.copy(fn, dst)
            made.append(dst)
    print(f"✅ {fa_num(len(made))} نمودار ساخته شد")

    # ── ۵) پوستر قهرمان ───────────────────────────────────
    photo1 = (IMG / "demo_avatar1.jpg").read_bytes()
    photo2 = (IMG / "demo_avatar2.jpg").read_bytes()
    poster = build_poster(
        winners=[{"name": "سعید کریمی", "photo": photo1},
                 {"name": "حسن محمدی", "photo": photo2}],
        score_text=f"{fa_num(7)} بر {fa_num(3)}",
        date_text=fa_date(now.date()),
        out_path=CHARTS_OUT / "poster_champion.png",
    )
    shutil.copy(poster, OUT / "poster_champion.png")
    print(f"✅ پوستر قهرمان ساخته شد: {poster}")

    await db.close()
    print("\n🎉 همه تست‌ها با موفقیت انجام شد. خروجی‌ها در output/")


if __name__ == "__main__":
    asyncio.run(main())
