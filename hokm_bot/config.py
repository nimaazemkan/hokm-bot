"""پیکربندی ربات حکم — بارگذاری متغیرهای محیطی و مسیرها."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# توکن ربات از BotFather — اجباری
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "").strip()

# مسیر دیتابیس (پیش‌فرض: کنار پروژه)
DB_PATH: Path = Path(os.getenv("DB_PATH") or (BASE_DIR / "hokm.db"))

# پوشه دارایی‌ها (فونت، پس‌زمینه پوستر، نمودارها)
ASSETS_DIR: Path = Path(__file__).resolve().parent / "assets"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
IMG_DIR: Path = ASSETS_DIR / "img"
CHARTS_DIR: Path = IMG_DIR / "charts"
CHAMPION_BG: Path = IMG_DIR / "champion_bg.png"

FONTS_DIR.mkdir(parents=True, exist_ok=True)
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

# فونت‌ها
FONT_REGULAR: Path = FONTS_DIR / "Vazirmatn-Regular.ttf"
FONT_BOLD: Path = FONTS_DIR / "Vazirmatn-Bold.ttf"

# پروکسی برای اتصال به تلگرام (اگر api.telegram.org مسدود باشد)
# نمونه: socks5://127.0.0.1:10808  یا  http://127.0.0.1:8080
PROXY_URL: str = os.getenv("PROXY_URL", "").strip()

# آدرس جایگزین API تلگرام (مثلاً دامنه‌ی Cloudflare Worker خودت)
# نمونه: https://tg-api.myworker.workers.dev
API_BASE_URL: str = os.getenv("API_BASE_URL", "").strip()

# نام سازنده (در تبریک تولد و کارت‌ها استفاده می‌شود)
CREATOR_NAME: str = os.getenv("CREATOR_NAME") or "نیما آزمکان"

# شناسه‌ی تلگرام مدیر (نیما آزمکان) — نتایج باید توسط ایشان تأیید شوند
ADMIN_ID: int = int(os.getenv("ADMIN_ID") or "153365407")

# اگر خود مدیر نتیجه‌ای ثبت کند، خودکار تأیید شود؟ (پیش‌فرض: بله)
AUTO_APPROVE_ADMIN: bool = (os.getenv("AUTO_APPROVE_ADMIN", "true").lower()
                            in ("1", "true", "yes", "بله"))

# کلید اختیاری هوش مصنوعی برای تبدیل عکس برنده به پوستر قهرمان
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()

# آدرس دانلود فونت وازیرمتن (در صورت نبود محلی)
FONT_URLS = {
    "Vazirmatn-Regular.ttf": [
        "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/ttf/Vazirmatn-Regular.ttf",
        "https://github.com/rastikerdar/vazirmatn/raw/master/fonts/ttf/Vazirmatn-Regular.ttf",
    ],
    "Vazirmatn-Bold.ttf": [
        "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/ttf/Vazirmatn-Bold.ttf",
        "https://github.com/rastikerdar/vazirmatn/raw/master/fonts/ttf/Vazirmatn-Bold.ttf",
    ],
}
