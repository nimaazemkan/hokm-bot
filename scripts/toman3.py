"""مرحله ۳: جدول عکسی با تومان و اندازه‌ی خودکار فونت."""
from pathlib import Path
p = Path("hokm_bot/coinboard.py"); s = p.read_text(encoding="utf-8")

s = s.replace('''        f_coin = ImageFont.truetype(str(FONT_BOLD), 44) if FONT_BOLD.exists() else f_score''',
'''        f_coin = ImageFont.truetype(str(FONT_BOLD), 40) if FONT_BOLD.exists() else f_score''')

s = s.replace('''    draw.text((W // 2, HEADER // 2 + 6), _fa("جدول سکه‌ها"),''',
'''    draw.text((W // 2, HEADER // 2 + 6), _fa("جدول حساب‌ها"),''')
s = s.replace('''        draw.text((W // 2, HEADER - 34), _fa("هر برد +۲۵۰   |   هر باخت −۲۵۰"),''',
'''        draw.text((W // 2, HEADER - 34), _fa("هر برد +۲۵۰٬۰۰۰ تومان   |   هر باخت −۲۵۰٬۰۰۰"),''')

old_coin = '''        sign = "+" if coins > 0 else ("−" if coins < 0 else "")
        coin_text = fa_num(abs(coins))
        pill_w = 196'''
new_coin = '''        sign = "+" if coins > 0 else ("−" if coins < 0 else "")
        coin_text = fa_money(abs(coins)) if abs(coins) >= 1000 else fa_num(abs(coins))
        pill_w = 236
        # فونت پیل بر اساس طول عدد تا سرریز نکند
        f_pill = f_coin
        try:
            from PIL import ImageFont
            from .config import FONT_BOLD
            size = 40 if len(coin_text) <= 6 else (34 if len(coin_text) <= 8 else 28)
            f_pill = ImageFont.truetype(str(FONT_BOLD), size) if FONT_BOLD.exists() else f_coin
        except Exception:
            pass'''
assert old_coin in s
s = s.replace(old_coin, new_coin)

s = s.replace('''        if sign:
            draw.text((px0 + 22, cy - 8), sign, font=f_coin, fill=color,
                      anchor="lm")
        draw.text((px0 + pill_w // 2 + (10 if sign else 0), cy - 8),
                  coin_text, font=f_coin, fill=color, anchor="mm")''',
'''        if sign:
            draw.text((px0 + 22, cy - 8), sign, font=f_pill, fill=color,
                      anchor="lm")
        draw.text((px0 + pill_w // 2 + (14 if sign else 0), cy - 8),
                  coin_text, font=f_pill, fill=color, anchor="mm")''')

s = s.replace('''                  _fa(f"صدرنشین: {lead_name} با {fa_num(top_coins)} سکه"),''',
'''                  _fa(f"صدرنشین: {lead_name} با {fa_money(top_coins)} تومان"),''')

s = s.replace("جدول سکه‌ها به‌صورت عکس: عکس پروفایل هر بازیکن کنار نام و موجودی سکه.",
              "جدول حساب‌ها به‌صورت عکس: عکس پروفایل هر بازیکن کنار نام و موجودی (تومان).")
s = s.replace("ساخت عکس جدول سکه‌ها.", "ساخت عکس جدول حساب‌ها.")
p.write_text(s, encoding="utf-8")
print("✅ coinboard.py")

# fa_money در import ها
s = p.read_text(encoding="utf-8")
if "fa_money" not in s.split("def ")[0]:
    import re
    m = re.search(r"from \.utils import ([^\n]+)", s)
    if m and "fa_money" not in m.group(1):
        s = s.replace(m.group(0), f"from .utils import {m.group(1).strip()}, fa_money")
        p.write_text(s, encoding="utf-8")
        print("✅ import fa_money اضافه شد:", m.group(1))
    else:
        print("ℹ️ import:", m.group(0) if m else "پیدا نشد")
