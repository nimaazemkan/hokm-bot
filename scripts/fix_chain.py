"""زنجیره‌ی همیشه‌روشن + نسخه‌ی روزانه + نگهبان‌های دیتابیس."""
from pathlib import Path

# ── ۱) ورک‌فلو: صف‌کردن اجرای بعدی در «شروع» هر اجرا ──
p = Path("deploy/github-actions/bot.yml"); s = p.read_text(encoding="utf-8")

s = s.replace("""permissions:
  contents: write""", """permissions:
  contents: write
  actions: write          # برای صف‌کردن اجرای بعدی (زنجیره)""")

old = """    steps:
      - uses: actions/checkout@v4
"""
new = """    steps:
      - uses: actions/checkout@v4

      # ── زنجیره‌ی همیشه‌روشن ────────────────────────────────
      # هر اجرا همین اول، اجرای بعدی را در صف می‌گذارد؛ پس اگر این اجرا
      # بترکد، لغو شود یا به سقف ۶ ساعت بخورد، اجرای صف‌شده فوراً جایش
      # را می‌گیرد و ربات هرگز خاموش نمی‌ماند.
      - name: صف‌کردن اجرای بعدی
        env:
          GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}
        run: |
          code=$(curl -sS -o /tmp/resp.json -w "%{http_code}" -X POST \\
            -H "Authorization: Bearer $GH_TOKEN" \\
            -H "Accept: application/vnd.github+json" \\
            -H "X-GitHub-Api-Version: 2022-11-28" \\
            "https://api.github.com/repos/${{ github.repository }}/actions/workflows/bot.yml/dispatches" \\
            -d '{"ref":"main"}')
          echo "dispatch → HTTP $code"
          [ "$code" = "204" ] && echo "✅ اجرای بعدی در صف است" || cat /tmp/resp.json
"""
assert old in s
s = s.replace(old, new, 1)

# ── نگهبان: بدون نسخه‌ی پشتیبان هرگز اجرا نشو ──
old_restore = """      - name: بازیابی دیتابیس
        run: |
          if [ -f hokm.db.bak ]; then
            cp hokm.db.bak hokm.db
            echo "✅ دیتابیس بازیابی شد: $(stat -c%s hokm.db) بایت"
          else
            echo "ℹ️ دیتابیس تازه ساخته می‌شود"
          fi"""
new_restore = """      - name: بازیابی دیتابیس (با نگهبان)
        run: |
          set -e
          if [ ! -f hokm.db.bak ]; then
            echo "::error::hokm.db.bak پیدا نشد — اجرا متوقف شد تا داده پاک نشود"
            exit 1
          fi
          cp hokm.db.bak hokm.db
          echo "✅ دیتابیس بازیابی شد: $(stat -c%s hokm.db) بایت"
          python - <<'EOF'
          import sqlite3, sys
          con = sqlite3.connect("hokm.db")
          n = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
          g = con.execute("SELECT COUNT(*) FROM games").fetchone()[0]
          con.close()
          print(f"👥 کاربران بازیابی‌شده: {n} | بازی: {g}")
          if n == 0:
              print("::error::دیتابیس بازیابی‌شده خالی است — اجرا متوقف شد")
              sys.exit(1)
          EOF"""
assert old_restore in s
s = s.replace(old_restore, new_restore, 1)

# فاصله‌ی نسخه‌برداری
s = s.replace('          CI_SNAPSHOT: "1"', '          CI_SNAPSHOT: "1"\n          SNAPSHOT_MINUTES: "10"')
p.write_text(s, encoding="utf-8")
print("✅ bot.yml")

# ── ۲) ci_snapshot: نسخه‌ی روزانه‌ی دائمی ──
p = Path("hokm_bot/ci_snapshot.py"); s = p.read_text(encoding="utf-8")
old = """    dump_csv()"""
new = """    dump_csv()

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
"""
assert old in s
s = s.replace(old, new, 1)
p.write_text(s, encoding="utf-8")
print("✅ ci_snapshot.py")

# ── ۳) bot.py: فاصله‌ی نسخه‌برداری از env ──
p = Path("bot.py"); s = p.read_text(encoding="utf-8")
s = s.replace("                    await asyncio.sleep(1800)",
              '                    await asyncio.sleep(int(os.getenv("SNAPSHOT_MINUTES", "10")) * 60)')
p.write_text(s, encoding="utf-8")
print("✅ bot.py")
