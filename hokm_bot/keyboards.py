"""ساخت کیبوردهای ربات (Reply + Inline)."""
from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)

from . import texts
from .db import User

PAGE_SIZE = 10  # تعداد آیتم در هر صفحه از لیست‌ها

# همه‌ی برچسب‌های دکمه‌های منوی اصلی — برای اینکه وسط یک مرحله،
# فشردن دکمه‌ی منو به‌اشتباه به‌عنوان ورودی (مثلاً اسم) ثبت نشود.
MENU_LABELS: set[str] = {
    texts.MENU_RECORD, texts.MENU_LB, texts.MENU_ME, texts.MENU_H2H,
    texts.MENU_CHARTS, texts.MENU_BIRTHDAYS, texts.MENU_MOMENTS,
    texts.MENU_CHAT, texts.MENU_HELP,
    texts.MENU_COINS, texts.MENU_PANEL, texts.MENU_ADMIN,
}


def main_menu() -> ReplyKeyboardMarkup:
    kb = ReplyKeyboardMarkup(
        resize_keyboard=True,
        keyboard=[
            [KeyboardButton(text=texts.MENU_RECORD), KeyboardButton(text=texts.MENU_LB)],
            [KeyboardButton(text=texts.MENU_COINS), KeyboardButton(text=texts.MENU_PANEL)],
            [KeyboardButton(text=texts.MENU_ME), KeyboardButton(text=texts.MENU_H2H)],
            [KeyboardButton(text=texts.MENU_CHARTS), KeyboardButton(text=texts.MENU_BIRTHDAYS)],
            [KeyboardButton(text=texts.MENU_MOMENTS), KeyboardButton(text=texts.MENU_CHAT)],
            [KeyboardButton(text=texts.MENU_HELP)],
        ],
    )
    return kb


def chat_kb() -> ReplyKeyboardMarkup:
    """کیبورد حالت چت: فقط دکمه‌ی پایان، تا بقیه‌ی پیام‌ها رله شوند."""
    return ReplyKeyboardMarkup(
        resize_keyboard=True,
        keyboard=[[KeyboardButton(text=texts.BTN_EXIT_CHAT)]],
    )


def remove_kb() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


def _user_page_buttons(
    users: list[User], page: int, prefix: str, extra: dict[int, str] | None = None,
) -> InlineKeyboardMarkup:
    """
    لیست کاربران با صفحه‌بندی.
    prefix مثال: 'rec:partner' → دکمه rec:partner:<uid>:<page>
    """
    pages = max(1, (len(users) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    chunk = users[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    rows: list[list[InlineKeyboardButton]] = []
    for u in chunk:
        label = f"👤 {u.full_name}"
        if extra and u.telegram_id in extra:
            label = extra[u.telegram_id]
        rows.append([InlineKeyboardButton(
            text=label, callback_data=f"{prefix}:{u.telegram_id}:{page}")])
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(
            text="▶️ قبلی", callback_data=f"{prefix}:page:{page - 1}"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(
            text="بعدی ⏭", callback_data=f"{prefix}:page:{page + 1}"))
    if nav:
        rows.append(nav)
    if prefix.startswith("rec:"):
        rows.append([InlineKeyboardButton(text="❌ انصراف", callback_data="rec:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def partner_picker(users: list[User], page: int = 0) -> InlineKeyboardMarkup:
    return _user_page_buttons(users, page, "rec:partner")


def opp_picker(users: list[User], page: int = 0, step: str = "opp1") -> InlineKeyboardMarkup:
    return _user_page_buttons(users, page, f"rec:{step}")


def h2h_picker(users: list[User], page: int = 0) -> InlineKeyboardMarkup:
    return _user_page_buttons(users, page, "h2h:pick")


def chat_picker(users: list[User], page: int = 0) -> InlineKeyboardMarkup:
    """انتخاب طرف مقابل برای چت."""
    pages = max(1, (len(users) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    chunk = users[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
    rows = [[InlineKeyboardButton(text=f"💬 {u.full_name}",
                                  callback_data=f"chat:pick:{u.telegram_id}:{page}")]
            for u in chunk]
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="▶️ قبلی",
                                        callback_data=f"chat:pick:page:{page - 1}"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(text="بعدی ⏭",
                                        callback_data=f"chat:pick:page:{page + 1}"))
    if nav:
        rows.append(nav)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=texts.BTN_CONFIRM, callback_data="rec:confirm"),
        InlineKeyboardButton(text=texts.BTN_CANCEL, callback_data="rec:cancel"),
    ]])


def after_save_kb(game_id: int, pending: bool = False) -> InlineKeyboardMarkup:
    rows = []
    if not pending:   # پوستر فقط بعد از تأیید مدیر در دسترس است
        rows.append([InlineKeyboardButton(text=texts.BTN_POSTER,
                                          callback_data=f"rec:poster:{game_id}")])
    rows.append([InlineKeyboardButton(text=texts.BTN_AGAIN,
                                      callback_data="menu:record")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def lb_pager(page: int, pages: int) -> InlineKeyboardMarkup | None:
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="▶️ قبلی", callback_data=f"lb:page:{page - 1}"))
    if page < pages - 1:
        nav.append(InlineKeyboardButton(text="بعدی ⏭", callback_data=f"lb:page:{page + 1}"))
    if not nav:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[nav])


def charts_menu_kb(h2h_uid: int | None = None) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=texts.CHART_LB, callback_data="chart:lb"),
         InlineKeyboardButton(text=texts.CHART_MONTHLY, callback_data="chart:monthly")],
        [InlineKeyboardButton(text=texts.CHART_PIE, callback_data="chart:pie")],
    ]
    if h2h_uid is not None:
        rows.append([InlineKeyboardButton(
            text=texts.CHART_H2H, callback_data=f"chart:h2h:{h2h_uid}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def h2h_result_kb(opponent_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=texts.CHART_H2H, callback_data=f"chart:h2h:{opponent_id}"),
        InlineKeyboardButton(text=texts.MENU_CHARTS, callback_data="menu:charts"),
    ]])
