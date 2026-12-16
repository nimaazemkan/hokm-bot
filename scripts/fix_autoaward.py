from pathlib import Path

# ── ۱) coins.py: حذف شرط کلی «این بازی سکه دارد» تا ثبت جزئی هم قابل ترمیم باشد ──
p = Path("hokm_bot/coins.py"); s = p.read_text(encoding="utf-8")
s = s.replace('''    gid = game["id"]
    if await db.game_has_coins(gid):
        return []

''', '''    gid = game["id"]
    # توجه: عمداً «اگر بازی سکه دارد، هیچ کاری نکن» را برنداشتیم —
    # add_coin_tx برای هر (بازی، کاربر) یکتا است، پس این تابع هم
    # idempotent است و هم می‌تواند سکه‌های ناقص را ترمیم کند.

''')
p.write_text(s, encoding="utf-8")
print("✅ coins.award_for_game → idempotent در سطح هر بازیکن")

# ── ۲) games.py: تأیید خودکار مدیر هم باید سکه بدهد ──
p = Path("hokm_bot/handlers/games.py"); s = p.read_text(encoding="utf-8")
old = '''    if auto_ok:
        await cb.message.edit_text(
            f"{texts.REC_AUTO_APPROVED}\\n\\n"
            f"{texts.REC_WINNER}: <b>{winners}</b>\\n"
            f"{texts.REC_RESULT}: {score}",
            reply_markup=after_save_kb(game_id),
        )
        await cb.answer("✅ ثبت و تأیید شد")
        return'''
new = '''    if auto_ok:
        # 🪙 سکه‌ها برای تأیید خودکار هم باید ثبت شوند
        from ..coins import award_for_game

        game = await db.get_game(game_id)
        awarded = await award_for_game(game) if game else []
        coin_lines = ""
        if awarded:
            rows = []
            for uid, delta in awarded:
                u = users.get(uid)
                bal = await db.coin_balance(uid)
                sign = "➕" if delta > 0 else "➖"
                rows.append(f"{sign} <b>{u.full_name if u else uid}</b>: "
                            f"{'+' if delta > 0 else ''}{fa_num(delta)} → {fa_num(bal)}")
            coin_lines = "\\n\\n🪙 <b>سکه‌ها</b>\\n" + "\\n".join(rows)
        await cb.message.edit_text(
            f"{texts.REC_AUTO_APPROVED}\\n\\n"
            f"{texts.REC_WINNER}: <b>{winners}</b>\\n"
            f"{texts.REC_RESULT}: {score}{coin_lines}",
            reply_markup=after_save_kb(game_id),
        )
        await cb.answer("✅ ثبت و تأیید شد")
        return'''
assert old in s, "الگوی تأیید خودکار پیدا نشد"
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("✅ مسیر تأیید خودکار مدیر حالا سکه می‌دهد")
