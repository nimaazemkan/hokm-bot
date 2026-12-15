"""
استقرار خودکار پروژه روی GitHub (آماده‌سازی برای اجرای همیشه‌روشن با Actions).
اجرا:  python deploy_github.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
REPO_NAME = os.getenv("GH_REPO_NAME", "hokm-bot")

# این‌ها هرگز نباید در مخزن بروند
IGNORE = """\
__pycache__/
*.pyc
.env
*.db
*.db-journal
bot.log
doctor-report.txt
output/
hokm_bot/.mplconfig/
hokm_bot/assets/img/charts/
"""


def gh(token: str, method: str, path: str, payload: dict | None = None) -> tuple[int, dict]:
    url = "https://api.github.com" + path
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "hokm-bot-deployer",
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            return e.code, json.loads(body)
        except json.JSONDecodeError:
            return e.code, {"message": body[:200]}



def ask(prompt: str) -> str:
    """گرفتن ورودی؛ اگر ترمینال نبود، رشته‌ی خالی."""
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return ""

def run(cmd: list[str], cwd: Path, quiet: bool = True) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    out = (p.stdout + p.stderr).strip()
    if not quiet and out:
        print(out)
    return p.returncode, out


def main() -> int:
    print("=" * 60)
    print(" استقرار پروژه روی GitHub")
    print("=" * 60)

    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        token = ask("GitHub Personal Access Token: ")
    if not token:
        print("❌ توکن داده نشد.")
        return 1

    print("\n[1/6] بررسی توکن و کاربر…")
    code, me = gh(token, "GET", "/user")
    if code != 200:
        print("❌ توکن معتبر نیست:", me.get("message"))
        return 1
    user = me["login"]
    print(f"      ✅ کاربر: {user}")

    print(f"\n[2/6] ساخت مخزن «{REPO_NAME}»…")
    code, repo = gh(token, "POST", "/user/repos", {
        "name": REPO_NAME,
        "private": False,     # عمومی = دقیقه‌های Actions رایگان و نامحدود
        "description": "باشگاه حکم بازان میانه — ربات تلگرام آمار و لحظات بازی حکم",
        "auto_init": False,
    })
    if code == 201:
        print("      ✅ ساخته شد")
    elif code == 422:
        print("      ℹ️ از قبل وجود دارد — از همان استفاده می‌کنیم")
        code2, repo = gh(token, "GET", f"/repos/{user}/{REPO_NAME}")
        if code2 != 200:
            print("❌ دسترسی به مخزن ممکن نشد:", repo.get("message"))
            return 1
    else:
        print("❌ ساخت مخزن ناموفق:", repo.get("message"))
        return 1

    print("\n[3/6] آماده‌سازی فایل‌های مخزن…")
    gi = BASE / ".gitignore"
    if not gi.exists() or ".env" not in gi.read_text(encoding="utf-8"):
        gi.write_text(IGNORE, encoding="utf-8")
    # فایل ورک‌فلو
    wf_dir = BASE / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    src = BASE / "deploy" / "github-actions" / "bot.yml"
    if src.exists():
        (wf_dir / "bot.yml").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        print("      ✅ ورک‌فلو Actions اضافه شد")
    print("      ✅ .gitignore آماده شد")

    print("\n[4/6] کامیت کردن…")
    run(["git", "init", "-q"], BASE)
    run(["git", "checkout", "-q", "-B", "main"], BASE)
    run(["git", "add", "-A"], BASE)
    code, out = run(["git", "commit", "-q", "-m", "باشگاه حکم بازان میانه — نسخه اول"], BASE)
    if code != 0 and "nothing to commit" not in out:
        print("      ⚠️", out[:200])

    print("\n[5/6] ارسال به GitHub…")
    push_url = f"https://x-access-token:{token}@github.com/{user}/{REPO_NAME}.git"
    code, out = run(["git", "push", "-q", "-u", push_url, "main", "--force"], BASE)
    if code != 0:
        print("❌ ارسال ناموفق:", out[:300])
        return 1
    # پاک کردن توکن از تنظیمات مخزن محلی
    run(["git", "remote", "remove", "origin"], BASE)
    run(["git", "remote", "add", "origin",
         f"https://github.com/{user}/{REPO_NAME}.git"], BASE)
    print(f"      ✅ کد روی GitHub رفت: https://github.com/{user}/{REPO_NAME}")

    print("\n[6/6] مرحله‌ی آخر — افزودن Secretها (دستی، ۲ دقیقه):")
    print(f"   https://github.com/{user}/{REPO_NAME}/settings/secrets/actions")
    print("   این‌ها را اضافه کن:")
    print("     BOT_TOKEN      =  توکن ربات")
    print("     ADMIN_ID       =  153365407")
    print("     API_BASE_URL   =  آدرس پراکسی Cloudflare Worker (اگر ساختی)")
    print("\n   بعد از آن: تب Actions → hokm-bot → Run workflow")
    return 0


if __name__ == "__main__":
    sys.exit(main())
