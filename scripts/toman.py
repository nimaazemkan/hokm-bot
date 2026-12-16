"""تبدیل واحد سکه به تومان: هر برد +۲۵۰٬۰۰۰ و هر باخت −۲۵۰٬۰۰۰ تومان."""
from pathlib import Path
import re

R = Path(".")

# ── ۱) utils: قالب‌بندی پول با جداکننده‌ی هزارگان فارسی ──
p = R / "hokm_bot/utils.py"; s = p.read_text(encoding="utf-8")
if "def fa_money" not in s:
    s = s.replace('''def en_digits(text: str) -> str:''',
'''def fa_money(value) -> str:
    """مبلغ با جداکننده‌ی هزارگان فارسی: 250000 → ۲۵۰٬۰۰۰"""
    try:
        n = int(round(float(value)))
    except Exception:
        return fa_num(value)
    return fa_num(f"{n:,}").replace(",", "٬")


def en_digits(text: str) -> str:''', 1)
    p.write_text(s, encoding="utf-8")
    print("✅ utils.fa_money")

# ── ۲) سکه‌ها: ۲۵۰٬۰۰۰ تومان ──
p = R / "hokm_bot/coins.py"; s = p.read_text(encoding="utf-8")
s = s.replace('COIN_WIN = abs(int(os.getenv("COIN_WIN", "250")))',
              'COIN_WIN = abs(int(os.getenv("COIN_WIN", "250000")))')
s = s.replace('COIN_LOSS = abs(int(os.getenv("COIN_LOSS", "250")))',
              'COIN_LOSS = abs(int(os.getenv("COIN_LOSS", "250000")))')
s = s.replace('''    if balance >= 2000:
        return "💎"
    if balance >= 1000:''', '''    if balance >= 2_000_000:
        return "💎"
    if balance >= 1_000_000:''')
s = s.replace('''    if balance > 0:
        return "🪙"''', '''    if balance > 0:
        return "💰"''')
s = s.replace('سیستم سکه: هر بازی تأییدشده، برای هر نفر از تیم برنده «+۲۵۰» و\nبرای هر نفر از تیم بازنده «−۲۵۰» سکه ثبت می‌کند.',
              'سیستم حساب: هر بازی تأییدشده، برای هر نفر از تیم برنده «+۲۵۰٬۰۰۰ تومان»\nو برای هر نفر از تیم بازنده «−۲۵۰٬۰۰۰ تومان» ثبت می‌کند.')
p.write_text(s, encoding="utf-8")
print("✅ coins.py → ۲۵۰٬۰۰۰ تومان")

# ── ۳) متون ──
p = R / "hokm_bot/texts.py"; s = p.read_text(encoding="utf-8")
pairs = [
    ('MENU_COINS = "🪙 جدول سکه‌ها"', 'MENU_COINS = "💰 جدول حساب‌ها"'),
    ('COINS_TITLE = "🪙 <b>جدول سکه‌ها</b>\\n\\nهر برد: <b>+۲۵۰</b> برای هر نفر — هر باخت: <b>−۲۵۰</b>\\n"',
     'COINS_TITLE = "💰 <b>جدول حساب‌ها</b>\\n\\nهر برد: <b>+۲۵۰٬۰۰۰ تومان</b> برای هر نفر — هر باخت: <b>−۲۵۰٬۰۰۰ تومان</b>\\n"'),
    ('"🪙 هنوز هیچ سکه‌ای جابه‌جا نشده.\\n\\n"', '"💰 هنوز هیچ حسابی جابه‌جا نشده.\\n\\n"'),
    ('"هر نفر از تیم بازنده −۲۵۰ سکه می‌گیرد."', '"هر نفر از تیم بازنده −۲۵۰٬۰۰۰ تومان می‌گیرد."'),
    ('COINS_ROW = "{rank}. {icon} <b>{name}</b> — <code>{coins}</code> سکه"',
     'COINS_ROW = "{rank}. {icon} <b>{name}</b> — <code>{coins}</code> تومان"'),
    ('"🪙 <b>سکه‌های تو</b>\\n\\nموجودی: <code>{coins}</code> سکه\\n"',
     '"💰 <b>حساب تو</b>\\n\\nموجودی: <code>{coins}</code> تومان\\n"'),
    ('"رتبه در جدول سکه‌ها: <b>{rank}</b> از {total}\\n\\n{history}"',
     '"رتبه در جدول حساب‌ها: <b>{rank}</b> از {total}\\n\\n{history}"'),
    ('"🪙 سکه: <code>{coins}</code>  |  🏆 رتبه سکه: <b>{rank}</b> از {total}\\n"',
     '"💰 حساب: <code>{coins}</code>  |  🏆 رتبه: <b>{rank}</b> از {total}\\n"'),
    ('"🪙 سکه: <code>{coins}</code>\\n\\n"', '"💰 حساب: <code>{coins}</code>\\n\\n"'),
    ('"🪙 مجموع سکه‌های در گردش: <b>{coins}</b>\\n\\n"', '"💰 مجموع حساب‌های در گردش: <b>{coins}</b>\\n\\n"'),
    ('ADMIN_COIN_PICK = "🪙 سکه‌ی کدام بازیکن را می‌خواهی تنظیم کنی؟"',
     'ADMIN_COIN_PICK = "💰 حساب کدام بازیکن را می‌خواهی تنظیم کنی؟"'),
    ('ADMIN_COIN_ADJUSTED = "✅ <b>{delta}</b> سکه برای <b>{name}</b> ثبت شد.\\nموجودی جدید: <code>{coins}</code>"',
     'ADMIN_COIN_ADJUSTED = "✅ <b>{delta}</b> تومان برای <b>{name}</b> ثبت شد.\\nموجودی جدید: <code>{coins}</code> تومان"'),
    ('"✏️ مقدار سکه را بنویس (مثلاً <code>300</code> یا <code>-150</code>):\\n"',
     '"✏️ مقدار تومان را بنویس (مثلاً <code>250000</code> یا <code>-150000</code>):\\n"'),
    ('"♻️ <b>ریست فصل سکه‌ها</b>\\n\\n"', '"♻️ <b>ریست فصل حساب‌ها</b>\\n\\n"'),
    ('"همه‌ی سکه‌ها صفر می‌شوند، ولی نتایج بازی‌ها و آمار <b>باقی می‌مانند</b>.\\n"',
     '"همه‌ی حساب‌ها صفر می‌شوند، ولی نتایج بازی‌ها و آمار <b>باقی می‌مانند</b>.\\n"'),
    ('ADMIN_RESET_DONE = "♻️ سکه‌ها ریست شدند — {n} تراکنش پاک شد. فصل جدید شروع شد!"',
     'ADMIN_RESET_DONE = "♻️ حساب‌ها ریست شدند — {n} تراکنش پاک شد. فصل جدید شروع شد!"'),
    ('"🪙 <b>جدول سکه‌ها</b> — هر برد +۲۵۰ برای هر نفر، هر باخت −۲۵۰؛ ببین کی بیشتر داره\\n"',
     '"💰 <b>جدول حساب‌ها</b> — هر برد +۲۵۰٬۰۰۰ تومان، هر باخت −۲۵۰٬۰۰۰؛ ببین کی بیشتر داره\\n"'),
    ('"👤 <b>پنل من</b> — سکه، رتبه، آمار و میان‌بُرهای شخصی\\n\\n"',
     '"👤 <b>پنل من</b> — حساب، رتبه، آمار و میان‌بُرهای شخصی\\n\\n"'),
    ('"دستورات بیشتر: /coins جدول سکه‌ها | /me پنل من\\n"',
     '"دستورات بیشتر: /coins جدول حساب‌ها | /me پنل من\\n"'),
    ('"🪙 هر نفر <b>+۲۵۰</b> سکه گرفت\\n\\n"', '"💰 هر نفر <b>+۲۵۰٬۰۰۰ تومان</b> گرفت\\n\\n"'),
    ('"🪙 هر نفر <b>−۲۵۰</b> سکه — دست بعدی جبران می‌کنید!\\n\\n"',
     '"💰 هر نفر <b>−۲۵۰٬۰۰۰ تومان</b> — دست بعدی جبران می‌کنید!\\n\\n"'),
]
miss = []
for old, new in pairs:
    if old in s:
        s = s.replace(old, new)
    else:
        miss.append(old[:60])
p.write_text(s, encoding="utf-8")
print("✅ texts.py" + (f" — {len(miss)} مورد پیدا نشد:" if miss else ""))
for m in miss:
    print("   ⚠️", m)
