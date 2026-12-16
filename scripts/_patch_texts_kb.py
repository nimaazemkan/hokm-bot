from pathlib import Path

NEW_TEXTS = '''MENU_HELP = "❓ راهنما"
MENU_COINS = "🪙 جدول سکه‌ها"
MENU_PANEL = "👤 پنل من"
MENU_ADMIN = "👑 پنل مدیر"

# ── سکه‌ها ───────────────────────────────────────────────
COINS_TITLE = "🪙 <b>جدول سکه‌ها</b>\\n\\nهر برد: <b>+۲۵۰</b> برای هر نفر — هر باخت: <b>−۲۵۰</b>\\n"
COINS_EMPTY = (
    "🪙 هنوز هیچ سکه‌ای جابه‌جا نشده.\\n\\n"
    "به‌محض اینکه اولین بازی تأیید شود، هر نفر از تیم برنده +۲۵۰ و "
    "هر نفر از تیم بازنده −۲۵۰ سکه می‌گیرد."
)
COINS_ROW = "{rank}. {icon} <b>{name}</b> — <code>{coins}</code> سکه"
COINS_MINE = (
    "🪙 <b>سکه‌های تو</b>\\n\\nموجودی: <code>{coins}</code> سکه\\n"
    "رتبه در جدول سکه‌ها: <b>{rank}</b> از {total}\\n\\n{history}"
)
COINS_NO_HISTORY = "هنوز تراکنشی نداری."

PANEL_TITLE = (
    "👤 <b>پنل {name}</b>\\n\\n"
    "🪙 سکه: <code>{coins}</code>  |  🏆 رتبه سکه: <b>{rank}</b> از {total}\\n"
    "🎮 بازی‌ها: <b>{games}</b>  |  ✅ بردها: <b>{wins}</b>  |  📈 درصد برد: <b>{rate}٪</b>\\n"
    "👫 بهترین هم‌تیمی: <b>{partner}</b>"
)
PANEL_NO_GAMES = (
    "👤 <b>پنل {name}</b>\\n\\n"
    "🪙 سکه: <code>{coins}</code>\\n\\n"
    "هنوز بازی‌ای ثبت نکردی — اولین بازی رو که ثبت کنیم، آمارت اینجا زنده می‌شه."
)
PANEL_ADMIN_EXTRA = "\\n\\n👑 تو مدیر باشگاه هستی — پنل مدیریت پایین آماده است."

ADMIN_PANEL = (
    "👑 <b>پنل مدیریت باشگاه</b>\\n\\n"
    "👥 بازیکنان: <b>{users}</b>\\n"
    "🎮 بازی‌های تأییدشده: <b>{games}</b>\\n"
    "⏳ در انتظار تأیید: <b>{pending}</b>\\n"
    "🎬 لحظات گالری: <b>{moments}</b>\\n"
    "🪙 مجموع سکه‌های در گردش: <b>{coins}</b>\\n\\n"
    "یکی از گزینه‌ها را انتخاب کن:"
)
ADMIN_ONLY_PANEL = "⛔️ این بخش فقط برای مدیر باشگاه است."

ADMIN_COIN_PICK = "🪙 سکه‌ی کدام بازیکن را می‌خواهی تنظیم کنی؟"
ADMIN_COIN_ADJUSTED = "✅ <b>{delta}</b> سکه برای <b>{name}</b> ثبت شد.\\nموجودی جدید: <code>{coins}</code>"
ADMIN_COIN_ASK_AMOUNT = (
    "✏️ مقدار سکه را بنویس (مثلاً <code>300</code> یا <code>-150</code>):\\n"
    "برای لغو «انصراف» بزن."
)
ADMIN_BROADCAST_ASK = (
    "📣 متن پیام همگانی را بنویس — برای همه‌ی بازیکنان فرستاده می‌شود.\\n"
    "برای لغو «انصراف» بزن."
)
ADMIN_BROADCAST_DONE = "📣 پیام برای {sent} از {total} بازیکن فرستاده شد."
ADMIN_RESET_ASK = (
    "♻️ <b>ریست فصل سکه‌ها</b>\\n\\n"
    "همه‌ی سکه‌ها صفر می‌شوند، ولی نتایج بازی‌ها و آمار <b>باقی می‌مانند</b>.\\n"
    "مطمئنی؟"
)
ADMIN_RESET_DONE = "♻️ سکه‌ها ریست شدند — {n} تراکنش پاک شد. فصل جدید شروع شد!"
ADMIN_SETTINGS_SHOW = (
    "⚙️ <b>تنظیمات باشگاه</b>\\n\\n"
    "👥 گروه پست لحظات: <code>{group}</code>\\n"
    "🗄 کانال آرشیو: <code>{archive}</code>\\n"
    "🪙 هر برد: +{win}  |  هر باخت: −{loss}"
)'''

p = Path("hokm_bot/texts.py")
s = p.read_text(encoding="utf-8")
if "MENU_COINS" not in s:
    s = s.replace('MENU_HELP = "❓ راهنما"', NEW_TEXTS)
    p.write_text(s, encoding="utf-8")
    print("✅ texts: متن‌های سکه/پنل")
else:
    print("ℹ️ texts از قبل بود")

p = Path("hokm_bot/keyboards.py")
s = p.read_text(encoding="utf-8")
s = s.replace(
    "    texts.MENU_CHAT, texts.MENU_HELP,\n}",
    "    texts.MENU_CHAT, texts.MENU_HELP,\n"
    "    texts.MENU_COINS, texts.MENU_PANEL, texts.MENU_ADMIN,\n}",
)
s = s.replace(
    "            [KeyboardButton(text=texts.MENU_RECORD), KeyboardButton(text=texts.MENU_LB)],\n"
    "            [KeyboardButton(text=texts.MENU_ME), KeyboardButton(text=texts.MENU_H2H)],",
    "            [KeyboardButton(text=texts.MENU_RECORD), KeyboardButton(text=texts.MENU_LB)],\n"
    "            [KeyboardButton(text=texts.MENU_COINS), KeyboardButton(text=texts.MENU_PANEL)],\n"
    "            [KeyboardButton(text=texts.MENU_ME), KeyboardButton(text=texts.MENU_H2H)],",
)
p.write_text(s, encoding="utf-8")
print("✅ keyboards: منوی جدید")
