"""پاک‌سازی نهایی قبل از معرفی: حذف بازیکنان آزمایشی، صفر کردن بازی‌ها و سکه‌ها."""
import sqlite3, sys
from pathlib import Path

FAKE = (-900001, -900002, -900003)

db = sqlite3.connect(sys.argv[1] if len(sys.argv) > 1 else "hokm.db")
db.row_factory = sqlite3.Row

print("— قبل —")
print("  کاربران:", db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
      "| بازی:", db.execute("SELECT COUNT(*) FROM games").fetchone()[0],
      "| سکه:", db.execute("SELECT COUNT(*) FROM coin_tx").fetchone()[0])

q = ",".join("?" * len(FAKE))
# ۱) بازی‌های مربوط به بازیکنان آزمایشی
db.execute(f"""DELETE FROM games WHERE team_a_p1 IN ({q}) OR team_a_p2 IN ({q})
                 OR team_b_p1 IN ({q}) OR team_b_p2 IN ({q}) OR recorded_by IN ({q})""", FAKE * 5)
# ۲) سکه‌های آزمایشی و بقیه‌ی سکه‌ها (صفر کردن کامل)
db.execute(f"DELETE FROM coin_tx WHERE user_id IN ({q})", FAKE)
db.execute("DELETE FROM coin_tx")
# ۳) خود بازیکنان آزمایشی
db.execute(f"DELETE FROM users WHERE telegram_id IN ({q})", FAKE)
# ۴) هر بازی باقی‌مانده هم پاک شود (شروع تازه برای لیگ واقعی)
db.execute("DELETE FROM games")
# ۵) وضعیت‌های نیمه‌کاره‌ی گفتگو
db.execute("DELETE FROM fsm_states")
# ۶) شماره‌گذاری از ۱ شروع شود
for t in ("games", "coin_tx"):
    db.execute("DELETE FROM sqlite_sequence WHERE name=?", (t,))
db.commit()

print("\n— بعد —")
print("  کاربران:", db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
      "| بازی:", db.execute("SELECT COUNT(*) FROM games").fetchone()[0],
      "| سکه:", db.execute("SELECT COUNT(*) FROM coin_tx").fetchone()[0])
print("\n— کاربران باقی‌مانده —")
for r in db.execute("SELECT telegram_id, first_name, last_name, photo_file_id IS NOT NULL FROM users"):
    print(f"   {r[1]} {r[2]} — id={r[0]} — عکس={'دارد' if r[3] else 'ندارد'}")
db.close()
