from pathlib import Path

# ── ۱) متون ──
p = Path("hokm_bot/texts.py"); s = p.read_text(encoding="utf-8")
if "BTN_ROOM_ENTER" not in s:
    s += '''

# ── گفتگوی گروهی ──────────────────────────────────────────
BTN_ROOM_ENTER = "🏠 گفتگوی همه"
BTN_ROOM_GROUP = "🔗 ورود به گروه تلگرام"
BTN_CHAT_PRIVATE = "✍️ چت خصوصی با یک نفر"
ROOM_MENU_TITLE = (
    "💬 <b>گفتگوی باشگاه</b>\\n\\n"
    "هر چیزی اینجا بفرستی، <b>همه‌ی بچه‌ها</b> می‌بینند — متن، عکس، ویدیو، ویس، استیکر.\\n\\n"
    "🏠 <b>گفتگوی همه</b> — وارد اتاق می‌شوی و هر پیامت به همه می‌رسد\\n"
    "✍️ <b>چت خصوصی</b> — فقط با یک نفر حرف می‌زنی (شماره‌ها هم لو نمی‌رود)\\n\\n"
    "هر وقت خواستی بیرون بیایی: دکمه‌ی «🚪 پایان چت» یا هر دکمه‌ی منو."
)
ROOM_ENTERED = (
    "🔴 <b>در گفتگوی گروهی هستی</b>\\n\\n"
    "هر چیزی بفرستی برای <b>{where}</b> می‌رود.\\n"
    "برای خروج: «🚪 پایان چت» یا هر دکمه‌ی منو."
)
ROOM_EXITED = "✅ از گفتگوی گروهی بیرون آمدی."
ROOM_SENT_DM = "✅ برای {n} نفر فرستاده شد."
ROOM_SENT_GROUP = "✅ در گروه فرستاده شد."
ROOM_SEND_FAIL = "⚠️ فرستادن پیام ناموفق بود. یک بار دیگر تلاش کن."
ROOM_ALONE = "هنوز کسی جز تو ثبت‌نام نکرده — اول بقیه را دعوت کن. 🙏"
'''
    p.write_text(s, encoding="utf-8")
    print("✅ texts.py")

# ── ۲) chat.py: منوی چت حالا اول اتاق مشترک را پیشنهاد می‌دهد ──
p = Path("hokm_bot/handlers/chat.py"); s = p.read_text(encoding="utf-8")
old = '''@router.message(F.text == texts.MENU_CHAT)
async def open_chat_menu(msg: Message, state: FSMContext) -> None:
    await state.clear()
    me = await db.get_user(msg.from_user.id)
    if me is None:
        await msg.answer(texts.NOT_REGISTERED_AUTO)
        return

    chats = await db.list_chats(msg.from_user.id)
    if chats:
        rows = []
        for c in chats[:8]:
            nm = await _name(c["peer"])
            rows.append([InlineKeyboardButton(
                text=f"💬 {nm}", callback_data=f"chat:open:{c['peer']}")])
        rows.append([InlineKeyboardButton(text=texts.BTN_NEW_CHAT,
                                          callback_data="chat:pick:0")])
        await msg.answer(texts.CHAT_LIST_TITLE,
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        return

    users = [u for u in await db.list_users() if u.telegram_id != msg.from_user.id]
    if not users:
        await msg.answer(texts.CHAT_NO_PEERS)
        return
    await msg.answer(texts.CHAT_PICK_PEER, reply_markup=chat_picker(users, 0))'''

new = '''async def _private_view(uid: int):
    """(متن، کیبورد) بخش چت خصوصی یک‌به‌یک."""
    chats = await db.list_chats(uid)
    if chats:
        rows = []
        for c in chats[:8]:
            nm = await _name(c["peer"])
            rows.append([InlineKeyboardButton(
                text=f"💬 {nm}", callback_data=f"chat:open:{c['peer']}")])
        rows.append([InlineKeyboardButton(text=texts.BTN_NEW_CHAT,
                                          callback_data="chat:pick:0")])
        return texts.CHAT_LIST_TITLE, InlineKeyboardMarkup(inline_keyboard=rows)

    users = [u for u in await db.list_users() if u.telegram_id != uid]
    if not users:
        return texts.CHAT_NO_PEERS, None
    return texts.CHAT_PICK_PEER, chat_picker(users, 0)


@router.message(F.text == texts.MENU_CHAT)
async def open_chat_menu(msg: Message, state: FSMContext) -> None:
    """منوی چت: گفتگوی همه (اتاق مشترک) یا چت خصوصی."""
    await state.clear()
    me = await db.get_user(msg.from_user.id)
    if me is None:
        await msg.answer(texts.NOT_REGISTERED_AUTO)
        return

    from .room import room_menu_kb

    link = await db.get_setting("chat_link")
    await msg.answer(texts.ROOM_MENU_TITLE, reply_markup=room_menu_kb(link))


@router.callback_query(F.data == "chat:private")
async def cb_chat_private(cb: CallbackQuery, state: FSMContext) -> None:
    """ورود به بخش چت خصوصی یک‌به‌یک."""
    await state.clear()
    text, kb = await _private_view(cb.from_user.id)
    if kb is None:
        await cb.message.edit_text(text)
    else:
        await cb.message.edit_text(text, reply_markup=kb)
    await cb.answer()'''

assert old in s, "بدنه‌ی open_chat_menu پیدا نشد"
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("✅ chat.py")

# ── ۳) bot.py: ثبت روتر اتاق ──
p = Path("bot.py"); s = p.read_text(encoding="utf-8")
if "room.router" not in s:
    s = s.replace("    dp.include_router(chat.router)",
                  "    dp.include_router(room.router)   # گفتگوی گروهی (اتاق مشترک)\n    dp.include_router(chat.router)", 1)
    if "from hokm_bot.handlers import" in s:
        import re
        m = re.search(r"from hokm_bot\.handlers import \(([^)]*)\)", s)
        if m:
            names = [n.strip() for n in m.group(1).replace("\n", " ").split(",") if n.strip()]
            if "room" not in names:
                names.append("room")
                s = s[:m.start()] + "from hokm_bot.handlers import (" + ", ".join(names) + ")" + s[m.end():]
        else:
            m2 = re.search(r"from hokm_bot\.handlers import ([^\n]+)", s)
            names = [n.strip() for n in m2.group(1).split(",") if n.strip()]
            if "room" not in names:
                names.append("room")
                s = s[:m2.start()] + "from hokm_bot.handlers import " + ", ".join(names) + s[m2.end():]
    p.write_text(s, encoding="utf-8")
    print("✅ bot.py")
