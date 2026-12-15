"""پشتیبان‌گیری از دیتابیس به‌صورت JSON — برای ارسال به کانال آرشیو تلگرام."""
from __future__ import annotations

import json
import logging
from datetime import datetime

from .db import db

log = logging.getLogger("hokm.backup")


async def make_backup_json() -> bytes:
    """همه‌ی کاربران و بازی‌ها به‌صورت JSON خوانا."""
    games = await db.export_games()
    users = await db.list_users()
    payload = {
        "bot": "باشگاه حکم بازان میانه",
        "creator": "نیما آزمکان",
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "counts": {"players": len(users), "games": len(games)},
        "players": [
            {
                "telegram_id": u.telegram_id,
                "first_name": u.first_name,
                "last_name": u.last_name,
                "birthdate": u.birthdate,
                "username": u.username,
            }
            for u in users
        ],
        "games": games,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


async def send_backup_to_archive(bot) -> bool:
    """ارسال نسخه‌ی پشتیبان به کانال آرشیو (اگر تنظیم شده باشد)."""
    from aiogram.types import BufferedInputFile

    chat = await db.get_setting("archive_chat")
    if not chat:
        return False
    try:
        data = await make_backup_json()
        stamp = datetime.utcnow().strftime("%Y-%m-%d_%H%M")
        await bot.send_document(
            int(chat),
            BufferedInputFile(data, filename=f"hokm-backup-{stamp}.json"),
            caption=(
                "💾 نسخه‌ی پشتیبان دیتابیس باشگاه حکم بازان میانه\n"
                f"🕐 {stamp} (UTC)\n"
                "این فایل تمام بازیکنان و نتایج را دارد."
            ),
        )
        log.info("💾 پشتیبان دیتابیس در کانال آرشیو ذخیره شد")
        return True
    except Exception as e:
        log.warning("ارسال پشتیبان به کانال ناموفق: %s", e)
        return False
