"""افزودن/حذف بازیکنان آزمایشی به دیتابیس ربات.

    python scripts/add_test_users.py --db /tmp/live.db          # افزودن
    python scripts/add_test_users.py --db /tmp/live.db --clean  # حذف کامل
"""
import argparse, json, sqlite3, sys, urllib.request
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
BOT_TOKEN = None
for line in Path("/home/user/.env").read_text(encoding="utf-8").splitlines():
    if line.startswith("BOT_TOKEN="):
        BOT_TOKEN = line.split("=", 1)[1].strip()
ARCHIVE = -1005992068761

FAKES = [
    (900000001, "حسن", "آزمکان", "hokm_bot/assets/img/demo_avatar1.jpg", "1985-04-22"),
    (900000002, "سعید", "آزمکان", "hokm_bot/assets/img/demo_avatar2.jpg", "1990-11-03"),
    (900000003, "علی", "آزمکان", None, "1993-07-15"),
]


def upload(path: str) -> str | None:
    """عکس را به کانال آرشیو می‌فرستد و file_id برمی‌گرداند."""
    import mimetypes, uuid
    boundary = uuid.uuid4().hex
    data = Path(path).read_bytes()
    parts = []
    for k, v in {"chat_id": str(ARCHIVE), "caption": "عکس آزمایشی"}.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="a.jpg"\r\n'
        f'Content-Type: image/jpeg\r\n\r\n'.encode() + data + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto",
                                 data=b"".join(parts),
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read())
        return res["result"]["photo"][-1]["file_id"]
    except Exception as e:
        print("   ⚠️ آپلود عکس ناموفق:", type(e).__name__, str(e)[:80])
        return None


def add(db_path: str) -> None:
    db = sqlite3.connect(db_path)
    now = datetime.now()
    for tid, fn, ln, img, birth in FAKES:
        if db.execute("SELECT 1 FROM users WHERE telegram_id=?", (tid,)).fetchone():
            print(f"   • {fn} {ln} از قبل هست — رد شد")
            continue
        fid = upload(img) if img else None
        db.execute(
            "INSERT INTO users(telegram_id, first_name, last_name, birthdate, photo_file_id, username, created_at)"
            " VALUES(?,?,?,?,?,?,?)",
            (tid, fn, ln, birth, fid, None, now.isoformat(timespec="seconds")))
        print(f"   ✅ {fn} {ln} اضافه شد {'(با عکس)' if fid else '(بدون عکس — حرف اول)'}")

    # دو بازی نمونه‌ی تأییدشده تا جدول سکه و پوسترها هم قابل تست باشد
    admin = 153365407
    if not db.execute("SELECT 1 FROM games WHERE status='approved'").fetchone():
        samples = [((admin, 900000001), (900000002, 900000003), 7, 3, 1),
                   ((admin, 900000002), (900000001, 900000003), 3, 7, 2)]
        for (a1, a2), (b1, b2), sa, sb, back in samples:
            at = (now - timedelta(days=back)).isoformat(timespec="seconds")
            cur = db.execute(
                "INSERT INTO games(recorded_by, played_at, team_a_p1, team_a_p2, team_b_p1, team_b_p2,"
                " score_a, score_b, status, approved_by, approved_at) VALUES(?,?,?,?,?,?,?,?,'approved',?,?)",
                (admin, at, a1, a2, b1, b2, sa, sb, admin, at))
            gid = cur.lastrowid
            win, lose = ((a1, a2), (b1, b2)) if sa > sb else ((b1, b2), (a1, a2))
            for uid in win:
                db.execute("INSERT INTO coin_tx(user_id, delta, game_id, reason, created_at)"
                           " VALUES(?,?,?,?,?)", (uid, 250, gid, "game", at))
            for uid in lose:
                db.execute("INSERT INTO coin_tx(user_id, delta, game_id, reason, created_at)"
                           " VALUES(?,?,?,?,?)", (uid, -250, gid, "game", at))
            print(f"   ✅ بازی نمونه {sa}–{sb}{' (تأییدشده)' if back==1 else ''} ثبت شد → سکه ±۲۵۰")
    else:
        print("   • بازی تأییدشده از قبل هست — بازی نمونه اضافه نشد")
    db.commit()
    print("\n— وضعیت نهایی —")
    for r in db.execute("SELECT telegram_id, first_name, last_name, photo_file_id IS NOT NULL FROM users"):
        print(f"   {r[1]} {r[2]:10s} id={r[0]}  عکس={'دارد' if r[3] else 'ندارد'}")
    print("   سکه‌ها:", db.execute(
        "SELECT u.first_name, SUM(c.delta) FROM users u LEFT JOIN coin_tx c ON c.user_id=u.telegram_id"
        " GROUP BY u.telegram_id ORDER BY 2 DESC").fetchall())
    db.close()


def clean(db_path: str) -> None:
    db = sqlite3.connect(db_path)
    ids = [t[0] for t in FAKES]
    q = ",".join("?" * len(ids))
    db.execute(f"DELETE FROM coin_tx WHERE user_id IN ({q})", ids)
    db.execute(f"DELETE FROM games WHERE team_a_p1 IN ({q}) OR team_a_p2 IN ({q}) OR team_b_p1 IN ({q}) OR team_b_p2 IN ({q})",
               ids * 4)
    db.execute(f"DELETE FROM users WHERE telegram_id IN ({q})", ids)
    db.commit()
    print("✅ بازیکنان آزمایشی و بازی‌هایشان حذف شدند")
    print("   کاربران باقی‌مانده:", db.execute("SELECT COUNT(*) FROM users").fetchone()[0])
    db.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--clean", action="store_true")
    a = ap.parse_args()
    (clean if a.clean else add)(a.db)
