"""
عکس‌برداری امن از دیتابیس و ذخیره‌ی آن در مخزن گیت‌هاب.
فقط از کتابخانه‌ی استاندارد پایتون استفاده می‌کند (بدون sqlite3 CLI).

اجرا:  python hokm_bot/ci_snapshot.py
"""
from __future__ import annotations

import csv
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

def _root() -> Path:
    """ریشه‌ی پروژه: محیط Actions، یا پوشه‌ی جاری، یا پوشه‌ی والد اسکریپت."""
    env = os.getenv("GITHUB_WORKSPACE")
    if env:
        return Path(env)
    cwd = Path.cwd()
    if (cwd / "bot.py").exists() or (cwd / "hokm.db").exists():
        return cwd
    return Path(__file__).resolve().parent.parent


ROOT = _root()
DB = ROOT / (os.getenv("DB_PATH") or "hokm.db")
BAK = ROOT / "hokm.db.bak"
CSV_OUT = ROOT / "backup" / "results.csv"
HEART = ROOT / "HEARTBEAT.txt"


def _user_count(path) -> int:
    """تعداد کاربران یک فایل دیتابیس؛ -1 یعنی نشد."""
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        n = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        con.close()
        return int(n)
    except Exception:
        return -1


def log(msg: str) -> None:
    print(f"[snapshot] {msg}", flush=True)


def git(*args: str) -> bool:
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0 and p.stderr.strip():
        log(f"git {args[0]} → {p.stderr.strip()[:160]}")
    return p.returncode == 0


def backup_db() -> bool:
    """کپی سالم از دیتابیس، حتی وقتی ربات در حال نوشتن است."""
    if not DB.exists():
        log(f"دیتابیسی در {DB} نیست")
        return False
    try:
        src = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
        dst = sqlite3.connect(BAK)
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        log(f"نسخه گرفته شد: {BAK.stat().st_size} بایت")
        return True
    except Exception as e:
        log(f"عکس‌برداری ناموفق: {e}")
        return False


def dump_csv() -> None:
    """نسخه‌ی خوانا برای آینده‌ی دور."""
    try:
        con = sqlite3.connect(BAK)
        con.row_factory = sqlite3.Row
        rows = con.execute(
            """
            SELECT g.id, g.played_at,
                   ua1.first_name || ' ' || ua1.last_name AS a1,
                   ua2.first_name || ' ' || ua2.last_name AS a2,
                   ub1.first_name || ' ' || ub1.last_name AS b1,
                   ub2.first_name || ' ' || ub2.last_name AS b2,
                   g.score_a, g.score_b, g.status
              FROM games g
              LEFT JOIN users ua1 ON ua1.telegram_id = g.team_a_p1
              LEFT JOIN users ua2 ON ua2.telegram_id = g.team_a_p2
              LEFT JOIN users ub1 ON ub1.telegram_id = g.team_b_p1
              LEFT JOIN users ub2 ON ub2.telegram_id = g.team_b_p2
             ORDER BY g.id
            """
        ).fetchall()
        con.close()

        CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
        with CSV_OUT.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["شماره", "تاریخ", "تیم الف ۱", "تیم الف ۲",
                        "تیم ب ۱", "تیم ب ۲", "امتیاز الف", "امتیاز ب", "وضعیت"])
            for r in rows:
                w.writerow([r["id"], r["played_at"], r["a1"], r["a2"],
                            r["b1"], r["b2"], r["score_a"], r["score_b"], r["status"]])
        log(f"CSV نوشته شد: {len(rows)} بازی")
    except Exception as e:
        log(f"CSV ناموفق: {e}")


def main() -> int:
    # 🛡 نگهبان داده: اگر نسخه‌ی قبلی کاربر داشت و نسخه‌ی تازه خالی است،
    # اجازه نده نسخه‌ی خالی جای نسخه‌ی سالم را بگیرد.
    prev = ROOT / "hokm.db.bak.prev"
    had_data = False
    if BAK.exists():
        try:
            shutil.copy2(BAK, prev)
            had_data = _user_count(prev) > 0
        except Exception as e:
            log(f"کپی نسخه‌ی قبلی ناموفق: {e}")

    if not backup_db():
        return 0

    now_users = _user_count(BAK)
    if had_data and now_users <= 0:
        log(f"⛔️ بازداشت: نسخه‌ی جدید خالی است (قبلاً کاربر داشت) — بازنویسی نشد")
        try:
            shutil.copy2(prev, BAK)
        except Exception:
            pass
        return 0
    if now_users >= 0:
        log(f"کاربران در نسخه‌ی جدید: {now_users}")

    dump_csv()

    # 📚 نسخه‌ی روزانه: یک فایل برای هر روز، هیچ‌وقت پاک نمی‌شود
    try:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        daily = ROOT / "backup" / "db" / f"{day}.db"
        daily.parent.mkdir(parents=True, exist_ok=True)
        if (not daily.exists()) or daily.stat().st_size != BAK.stat().st_size:
            shutil.copy2(BAK, daily)
            git("add", "-f", str(daily.relative_to(ROOT)))
            log(f"نسخه‌ی روزانه ذخیره شد: backup/db/{day}.db")
    except Exception as e:
        log(f"نسخه‌ی روزانه ناموفق: {e}")

    HEART.write_text(
        datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") + "\n",
        encoding="utf-8",
    )

    git("config", "user.name", "hokm-bot")
    git("config", "user.email", "hokm-bot@users.noreply.github.com")
    git("add", "-f", "hokm.db.bak", "HEARTBEAT.txt")
    if CSV_OUT.exists():
        git("add", "-f", "backup/results.csv")

    if git("diff", "--cached", "--quiet"):
        log("تغییری نبود")
        return 0

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M")
    if not git("commit", "-m", f"db snapshot {stamp} [skip ci]"):
        return 0
    if git("push", "-q", "origin", "HEAD:main"):
        log("✅ در مخزن ذخیره شد")
    else:
        log("تلاش دوباره بعد از همگام‌سازی…")
        git("-c", "rebase.autoStash=true", "pull", "--rebase", "-q", "origin", "main")
        if git("push", "-q", "origin", "HEAD:main"):
            log("✅ در مخزن ذخیره شد (تلاش دوم)")
        else:
            log("⚠️ push ناموفق")
    return 0


if __name__ == "__main__":
    sys.exit(main())
