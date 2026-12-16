"""مرحله ۲: قالب‌بندی مبالغ با جداکننده در همه‌ی هندلرها و پوستر جدول."""
from pathlib import Path

def edit(path, pairs, add_import=None):
    p = Path(path); s = p.read_text(encoding="utf-8")
    miss = []
    for old, new in pairs:
        if old in s:
            s = s.replace(old, new)
        else:
            miss.append(old[:70])
    if add_import and add_import[0] not in s:
        s = s.replace(add_import[1], add_import[2], 1)
    p.write_text(s, encoding="utf-8")
    print(f"{'✅' if not miss else '⚠️'} {path}" + (f" — {len(miss)} پیدا نشد" if miss else ""))
    for m in miss:
        print("    ", m)

# ── panel.py ──
edit("hokm_bot/handlers/panel.py", [
    ('lines.append(f"{medal} {coin_icon(coins)} {who} — <code>{fa_num(coins)}</code>")',
     'lines.append(f"{medal} {coin_icon(coins)} {who} — <code>{fa_money(coins)}</code> تومان")'),
    ('f"🥇 صدرنشین: <b>{leader.full_name}</b> با <b>{fa_num(top)}</b> سکه\\n\\n"',
     'f"🥇 صدرنشین: <b>{leader.full_name}</b> با <b>{fa_money(top)}</b> تومان\\n\\n"'),
    ('coins=fa_num(balance))', 'coins=fa_money(balance))'),
    ('name=user.first_name, coins=fa_num(balance),', 'name=user.first_name, coins=fa_money(balance),'),
    ('rows.append(f"{sign} {fa_num(abs(h[\'delta\']))} سکه — "',
     'rows.append(f"{sign} {fa_money(abs(h[\'delta\']))} تومان — "'),
    ('texts.COINS_MINE.format(coins=fa_num(balance), rank=fa_num(rank),',
     'texts.COINS_MINE.format(coins=fa_money(balance), rank=fa_num(rank),'),
    ('[InlineKeyboardButton(text="🪙 سکه‌های من", callback_data="panel:coins"),\n         InlineKeyboardButton(text="🏆 جدول سکه‌ها", callback_data="panel:board")],',
     '[InlineKeyboardButton(text="💰 حساب من", callback_data="panel:coins"),\n         InlineKeyboardButton(text="🏆 جدول حساب‌ها", callback_data="panel:board")],'),
    ('f"🪙 <b>جدول سکه‌ها</b> — {fa_num(len(rows))} بازیکن\\n"',
     'f"💰 <b>جدول حساب‌ها</b> — {fa_num(len(rows))} بازیکن\\n"'),
], add_import=("fa_money", "from ..utils import", "from ..utils import fa_money, "))

# ── adminpanel.py ──
edit("hokm_bot/handlers/adminpanel.py", [
    ('coins=fa_num(sum(balances.values())),', 'coins=fa_money(sum(balances.values())),'),
    ('lines.append(f"{i}. {u.full_name} — <code>{fa_num(coins)}</code>")',
     'lines.append(f"{i}. {u.full_name} — <code>{fa_money(coins)}</code> تومان")'),
    ('f"🪙 <b>{user.full_name}</b>\\nموجودی فعلی: <code>{fa_num(coins)}</code>\\n\\n"',
     'f"💰 <b>{user.full_name}</b>\\nموجودی فعلی: <code>{fa_money(coins)}</code> تومان\\n\\n"'),
    ('coins=fa_num(coins)))', 'coins=fa_money(coins)))'),
    ('win=fa_num(COIN_WIN), loss=fa_num(COIN_LOSS)))', 'win=fa_money(COIN_WIN), loss=fa_money(COIN_LOSS)))'),
    ('text="👥 بازیکنان و سکه‌ها"', 'text="👥 بازیکنان و حساب‌ها"'),
    ('text="🪙 تنظیم سکه"', 'text="💰 تنظیم حساب"'),
    ('text="🔧 بازبینی سکه‌ها"', 'text="🔧 بازبینی حساب‌ها"'),
    ('text="♻️ ریست فصل سکه‌ها"', 'text="♻️ ریست فصل حساب‌ها"'),
    ('lines = ["👥 <b>بازیکنان و سکه‌ها</b>\\n"]', 'lines = ["👥 <b>بازیکنان و حساب‌ها</b>\\n"]'),
], add_import=("fa_money", "from ..utils import", "from ..utils import fa_money, "))

# ── games.py (تأیید خودکار) ──
edit("hokm_bot/handlers/games.py", [
    ('f"{\'+\' if delta > 0 else \'\'}{fa_num(delta)} → {fa_num(bal)}")',
     'f"{\'+\' if delta > 0 else \'\'}{fa_money(delta)} → {fa_money(bal)} تومان")'),
    ('coin_lines = "\\n\\n🪙 <b>سکه‌ها</b>\\n"', 'coin_lines = "\\n\\n💰 <b>حساب‌ها</b>\\n"'),
])

# ── admin.py (تأیید دستی) ──
edit("hokm_bot/handlers/admin.py", [
    ('f"موجودی {fa_num(bal)}")', 'f"موجودی {fa_money(bal)} تومان")'),
    ('"🪙 <b>سکه‌های این بازی ثبت شد</b>\\n\\n"', '"💰 <b>حساب این بازی ثبت شد</b>\\n\\n"'),
], add_import=("fa_money", "from ..utils import", "from ..utils import fa_money, "))

# ── stats.py (جدول رتبه‌بندی) ──
edit("hokm_bot/handlers/stats.py", [
    ('coin_part = f" | 🪙 {fa_num(coins)}"', 'coin_part = f" | 💰 {fa_money(coins)}"'),
], add_import=("fa_money", "from ..utils import", "from ..utils import fa_money, "))
