from pathlib import Path

# ── دکمه در پنل مدیر ──
p = Path("hokm_bot/handlers/adminpanel.py"); s = p.read_text(encoding="utf-8")
old_btn = '''        [InlineKeyboardButton(text="♻️ ریست فصل سکه‌ها", callback_data="admin:reset")],'''
new_btn = '''        [InlineKeyboardButton(text="🔧 بازبینی سکه‌ها", callback_data="admin:fixcoins")],
        [InlineKeyboardButton(text="♻️ ریست فصل سکه‌ها", callback_data="admin:reset")],'''
assert old_btn in s
s = s.replace(old_btn, new_btn)

# ── هندلر ترمیم: هر بازی تأییدشده را می‌بیند و سکه‌ی جاافتاده را می‌گذارد ──
anchor = '''@router.callback_query(F.data == "admin:export")'''
assert anchor in s, "جای درج پیدا نشد"
fix = '''@router.callback_query(F.data == "admin:fixcoins")
async def admin_fixcoins(cb: CallbackQuery) -> None:
    """ترمیم سکه‌ها: اگر بازی تأییدشده‌ای سکه‌ی ناقص دارد، کاملش می‌کند."""
    if not _admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY, show_alert=True)
        return
    await cb.answer("در حال بازبینی…")
    from ..coins import award_for_game

    games = await db.all_games(status="approved")
    users = {u.telegram_id: u for u in await db.list_users()}
    fixed, lines = 0, []
    for g in games:
        if int(g["score_a"]) == int(g["score_b"]):
            continue
        awarded = await award_for_game(dict(g))
        if awarded:
            fixed += 1
            for uid, delta in awarded:
                u = users.get(uid)
                lines.append(f"بازی #{fa_num(g['id'])} — {u.full_name if u else uid}: "
                             f"{'+' if delta > 0 else ''}{fa_num(delta)}")
    if fixed:
        body = "\\n".join(lines[:40])
        await cb.message.answer(
            f"🔧 <b>{fa_num(fixed)} بازی ترمیم شد</b>\\n\\n{body}")
    else:
        await cb.message.answer("✅ همه‌ی بازی‌های تأییدشده سکه‌هایشان کامل است.")


@router.callback_query(F.data == "admin:export")'''
s = s.replace(anchor, fix, 1)

# ── دستور /fixcoins هم داشته باشیم ──
s += '''

@router.message(Command("fixcoins"))
async def cmd_fixcoins(msg: Message) -> None:
    """دستور مستقیم ترمیم سکه‌ها."""
    if not _admin(msg.from_user.id):
        await msg.answer(texts.ADMIN_ONLY)
        return
    from ..coins import award_for_game

    games = await db.all_games(status="approved")
    users = {u.telegram_id: u for u in await db.list_users()}
    fixed, lines = 0, []
    for g in games:
        if int(g["score_a"]) == int(g["score_b"]):
            continue
        awarded = await award_for_game(dict(g))
        if awarded:
            fixed += 1
            for uid, delta in awarded:
                u = users.get(uid)
                lines.append(f"بازی #{fa_num(g['id'])} — {u.full_name if u else uid}: "
                             f"{'+' if delta > 0 else ''}{fa_num(delta)}")
    if fixed:
        await msg.answer(f"🔧 <b>{fa_num(fixed)} بازی ترمیم شد</b>\\n\\n" + "\\n".join(lines[:40]))
    else:
        await msg.answer("✅ همه‌ی بازی‌های تأییدشده سکه‌هایشان کامل است.")
'''
p.write_text(s, encoding="utf-8")
print("✅ دکمه و دستور /fixcoins اضافه شد")
