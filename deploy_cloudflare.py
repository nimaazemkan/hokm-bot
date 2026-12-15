"""
استقرار خودکار پراکسی Cloudflare Worker (رفع فیلترینگ).
اجرا:  python deploy_cloudflare.py
کلید API را از .env می‌خواند یا از ورودی می‌پرسد.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import aiohttp

BASE = Path(__file__).resolve().parent
API = "https://api.cloudflare.com/client/v4"
SCRIPT_NAME = os.getenv("CF_WORKER_NAME", "hokm-tg")
WORKER_FILE = BASE / "cloudflare-worker.js"


async def api(session: aiohttp.ClientSession, method: str, path: str, **kw) -> dict:
    async with session.request(method, API + path, **kw) as r:
        try:
            return await r.json()
        except Exception:
            return {"success": False, "errors": [{"message": f"HTTP {r.status}"}]}



def ask(prompt: str) -> str:
    """گرفتن ورودی؛ اگر ترمینال نبود، رشته‌ی خالی."""
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return ""

def err(data: dict) -> str:
    msgs = [e.get("message", str(e)) for e in (data.get("errors") or [])]
    return " | ".join(msgs) or "خطای نامشخص"


async def main() -> int:
    token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()

    print("=" * 60)
    print(" استقرار پراکسی تلگرام روی Cloudflare Worker")
    print("=" * 60)

    if not token:
        token = ask("Cloudflare API Token: ")
    if not token:
        print("❌ کلید API داده نشد.")
        return 1
    if not WORKER_FILE.exists():
        print(f"❌ فایل {WORKER_FILE.name} پیدا نشد.")
        return 1

    headers = {"Authorization": f"Bearer {token}"}
    src = WORKER_FILE.read_text(encoding="utf-8")

    async with aiohttp.ClientSession(headers=headers) as session:
        # ۱) بررسی کلید
        print("\n[1/5] بررسی کلید API…")
        chk = await api(session, "GET", "/user/tokens/verify")
        if not chk.get("success"):
            print("❌ کلید معتبر نیست:", err(chk))
            return 1
        print("      ✅ کلید معتبر است")

        # ۲) پیدا کردن حساب
        if not account:
            print("\n[2/5] پیدا کردن حساب کاربری…")
            accs = await api(session, "GET", "/accounts")
            if not accs.get("success") or not accs.get("result"):
                print("❌ حسابی پیدا نشد:", err(accs))
                return 1
            account = accs["result"][0]["id"]
            print(f"      ✅ حساب: {accs['result'][0].get('name')} ({account})")
        else:
            print(f"\n[2/5] استفاده از Account ID داده‌شده: {account}")

        # ۳) آپلود اسکریپت
        print(f"\n[3/5] آپلود Worker با نام «{SCRIPT_NAME}»…")
        form = aiohttp.FormData()
        form.add_field(
            "metadata",
            json.dumps({"main_module": "worker.js",
                        "compatibility_date": "2024-11-01"}),
            content_type="application/json",
        )
        form.add_field(
            "worker.js", src, filename="worker.js",
            content_type="application/javascript+module",
        )
        up = await api(session, "PUT",
                       f"/accounts/{account}/workers/scripts/{SCRIPT_NAME}",
                       data=form)
        if not up.get("success"):
            print("❌ آپلود ناموفق:", err(up))
            print("   مطمئن شو کلید دسترسی «Workers Scripts: Edit» دارد.")
            return 1
        print("      ✅ آپلود شد")

        # ۴) فعال‌سازی آدرس workers.dev
        print("\n[4/5] فعال‌سازی آدرس عمومی…")
        await api(session, "PUT",
                  f"/accounts/{account}/workers/scripts/{SCRIPT_NAME}/subdomain",
                  json={"enabled": True, "previews_enabled": False})
        sub = await api(session, "GET", f"/accounts/{account}/workers/subdomain")
        subdomain = (sub.get("result") or {}).get("subdomain")
        if not subdomain:
            print("⚠️ زیردامنه‌ی workers.dev پیدا نشد.")
            print("   یک بار در داشبورد Cloudflare → Workers → Subdomain را فعال کن.")
            return 1

        url = f"https://{SCRIPT_NAME}.{subdomain}.workers.dev"
        print(f"      ✅ آدرس پراکسی: {url}")

        # ۵) تست واقعی پراکسی
        print("\n[5/5] تست سلامت پراکسی…")
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as r:
                body = (await r.text())[:80]
            print(f"      پاسخ: HTTP {r.status} — {body.strip()[:60]}")
        except Exception as e:
            print("      ⚠️ تست انجام نشد:", type(e).__name__, str(e)[:80])

    # ذخیره در .env
    env = BASE / ".env"
    if env.exists():
        text = env.read_text(encoding="utf-8")
        lines = [ln for ln in text.splitlines() if not ln.startswith("API_BASE_URL=")]
        lines.append(f"API_BASE_URL={url}")
        env.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n✅ در فایل .env ذخیره شد:  API_BASE_URL={url}")
    else:
        print(f"\nدر فایل .env این خط را بگذار:\n  API_BASE_URL={url}")

    print("\nمرحله‌ی بعد:")
    print("   python check_network.py     ← باید [OK] بدهد، بدون VPN")
    print("   python bot.py               ← روشن کردن ربات")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        sys.exit(130)
