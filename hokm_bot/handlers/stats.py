"""آمار: جدول رتبه‌بندی، آمار من، رو در رو، نمودارها، تولدها."""
from __future__ import annotations

from datetime import date

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from .. import charts, texts
from ..db import (
    Database, User, head_to_head, leaderboard, monthly_series, partner_stats,
    rival_stats, user_stats,
)
from ..db import db
from ..keyboards import charts_menu_kb, h2h_picker, h2h_result_kb, lb_pager, main_menu
from ..utils import fa_money, fa_date, fa_num, next_birthday

router = Router()

LB_PAGE_SIZE = 8


# ── ابزارهای کمکی ─────────────────────────────────────────
def _badge(rank: int, stats: dict, max_wins: int) -> str:
    """
    نشان‌های ویژه جدول:
    👑 بیشترین برد کل | 🥈🥉 رتبه ۲ و ۳ | ⭐ درصد برد بالا | 🔥 برد پیاپی
    """
    parts = []
    if max_wins > 0 and stats["wins"] == max_wins:
        parts.append("👑")  # پادشاه برد
    elif rank == 2:
        parts.append("🥈")
    elif rank == 3:
        parts.append("🥉")
    if stats["games"] >= 10 and stats["rate"] >= 70:
        parts.append("⭐")
    if stats["streak_now"] >= 3:
        parts.append(f"🔥{fa_num(stats['streak_now'])}")
    return " ".join(parts) + " " if parts else ""


async def _lb_text(rows: list[dict], page: int) -> str:
    total_pages = max(1, (len(rows) + LB_PAGE_SIZE - 1) // LB_PAGE_SIZE)
    start = page * LB_PAGE_SIZE
    chunk = rows[start:start + LB_PAGE_SIZE]
    max_wins = max((r["wins"] for r in rows), default=0)
    balances = await db.coin_balances()
    lines = [f"{texts.LB_TITLE}", ""]
    for i, r in enumerate(chunk, start=start + 1):
        name = f"{r['user'].first_name} {r['user'].last_name}"
        if r["games"] == 0:
            lines.append(texts.LB_EMPTY_LINE.format(rank=fa_num(i), name=name))
            continue
        streak = f"🔥{fa_num(r['streak_now'])}" if r["streak_now"] >= 3 else ""
        coins = balances.get(r["user"].telegram_id, 0)
        coin_part = f" | 💰 {fa_money(coins)}"
        badge = _badge(i, r, max_wins)
        lines.append(texts.LB_LINE.format(
            rank=fa_num(i), badge=badge, name=name,
            wins=fa_num(r["wins"]), games=fa_num(r["games"]),
            rate=fa_num(r["rate"]), streak=streak,
        ).rstrip() + coin_part)
    if page == 0 and max_wins > 0:
        kings = [r for r in rows if r["wins"] == max_wins]
        if len(kings) == 1:
            k = kings[0]
            lines.append(texts.LB_KING.format(
                name=k["user"].full_name, wins=fa_num(max_wins)))
        else:
            lines.append(texts.LB_KING_SHARED.format(
                names="، ".join(k["user"].full_name for k in kings)))
        lines.append(texts.LB_LEGEND)
    lines.append(f"\nصفحه {fa_num(page + 1)} از {fa_num(total_pages)}")
    return "\n".join(lines)


# ── جدول رتبه‌بندی ────────────────────────────────────────
async def _send_lb(target, page: int = 0) -> None:
    games = await db.all_games()
    users = await db.list_users()
    rows = leaderboard(games, users)
    if not any(r["games"] > 0 for r in rows):
        await target.answer(texts.LB_EMPTY, reply_markup=main_menu())
        return
    pages = max(1, (len(rows) + LB_PAGE_SIZE - 1) // LB_PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    await target.answer(await _lb_text(rows, page), reply_markup=lb_pager(page, pages))


@router.message(F.text == texts.MENU_LB)
async def menu_lb(msg: Message, state: FSMContext) -> None:
    await state.clear()
    await _send_lb(msg, 0)


@router.callback_query(F.data.startswith("lb:page:"))
async def lb_page(cb: CallbackQuery) -> None:
    page = int(cb.data.split(":")[2])
    games = await db.all_games()
    users = await db.list_users()
    rows = leaderboard(games, users)
    pages = max(1, (len(rows) + LB_PAGE_SIZE - 1) // LB_PAGE_SIZE)
    page = max(0, min(page, pages - 1))
    await cb.message.edit_text(await _lb_text(rows, page), reply_markup=lb_pager(page, pages))
    await cb.answer()


# ── آمار من ───────────────────────────────────────────────
@router.message(F.text == texts.MENU_ME)
async def menu_me(msg: Message, state: FSMContext) -> None:
    await state.clear()
    me = await db.get_user(msg.from_user.id)
    if me is None:
        await msg.answer(texts.NOT_REGISTERED)
        return
    games = await db.all_games()
    users = await db.list_users()
    s = user_stats(games, me.telegram_id)
    if s["games"] == 0:
        await msg.answer(texts.ME_NO_GAMES, reply_markup=main_menu())
        return

    rows = [r for r in leaderboard(games, users) if r["games"] > 0]
    rank = next((i for i, r in enumerate(rows, 1)
                 if r["user"].telegram_id == me.telegram_id), None)

    lines = [
        texts.ME_TITLE.format(name=me.full_name), "",
        f"{texts.ME_GAMES}: {fa_num(s['games'])} | "
        f"{texts.ME_WINS}: {fa_num(s['wins'])} | "
        f"{texts.ME_LOSSES}: {fa_num(s['losses'])} | "
        f"{texts.ME_DRAWS}: {fa_num(s['draws'])}",
        f"{texts.ME_RATE}: ٪{fa_num(s['rate'])}",
        f"{texts.ME_STREAK_NOW}: {fa_num(s['streak_now'])} | "
        f"{texts.ME_STREAK_BEST}: {fa_num(s['streak_best'])}",
    ]
    if rank:
        lines.append(f"{texts.ME_RANK}: {texts.ME_OF.format(rank=fa_num(rank), total=fa_num(len(rows)))}")

    # بهترین همبازی
    partners = partner_stats(games, me.telegram_id)
    if partners:
        best_p = max(partners.items(),
                     key=lambda kv: (kv[1]["wins"] / kv[1]["games"], kv[1]["games"]))
        name_p = await _name_of(best_p[0], users)
        rate_p = round(100 * best_p[1]["wins"] / best_p[1]["games"])
        lines.append(f"{texts.ME_BEST_PARTNER}: " + texts.ME_BEST_PARTNER_LINE.format(
            name=name_p, wins=fa_num(best_p[1]["wins"]),
            games=fa_num(best_p[1]["games"]), rate=fa_num(rate_p)))

    # پرحجم‌ترین حریفی که برده‌ام
    rivals = rival_stats(games, me.telegram_id)
    if rivals:
        best_r = max(rivals.items(), key=lambda kv: (kv[1]["wins"], kv[1]["games"]))
        name_r = await _name_of(best_r[0], users)
        rate_r = round(100 * best_r[1]["wins"] / best_r[1]["games"])
        lines.append(f"{texts.ME_BEST_RIVAL}: " + texts.ME_BEST_RIVAL_LINE.format(
            name=name_r, wins=fa_num(best_r[1]["wins"]),
            games=fa_num(best_r[1]["games"]), rate=fa_num(rate_r)))

    await msg.answer("\n".join(lines), reply_markup=main_menu())


async def _name_of(uid: int, users: list[User]) -> str:
    for u in users:
        if u.telegram_id == uid:
            return u.full_name
    return "؟"


# ── رو در رو ──────────────────────────────────────────────
@router.message(F.text == texts.MENU_H2H)
async def menu_h2h(msg: Message, state: FSMContext) -> None:
    await state.clear()
    users = [u for u in await db.list_users() if u.telegram_id != msg.from_user.id]
    if not users:
        await msg.answer("هنوز کسی جز تو ثبت‌نام نکرده. 👥")
        return
    await msg.answer(texts.H2H_PICK, reply_markup=h2h_picker(users, 0))


@router.callback_query(F.data.startswith("h2h:pick:"))
async def h2h_pick(cb: CallbackQuery) -> None:
    parts = cb.data.split(":")  # h2h:pick:<uid|page>:<n>
    if parts[2] == "page":
        users = [u for u in await db.list_users() if u.telegram_id != cb.from_user.id]
        await cb.message.edit_reply_markup(reply_markup=h2h_picker(users, int(parts[3])))
        await cb.answer()
        return
    other_id = int(parts[2])
    if other_id == cb.from_user.id:
        await cb.answer(texts.H2H_SAME, show_alert=True)
        return
    users = {u.telegram_id: u for u in await db.list_users()}
    other = users.get(other_id)
    me = users.get(cb.from_user.id)
    if other is None or me is None:
        await cb.answer("کاربر پیدا نشد", show_alert=True)
        return
    games = await db.all_games()
    h = head_to_head(games, me.telegram_id, other_id)
    if h["games"] == 0:
        await cb.message.edit_text(
            texts.H2H_NONE, reply_markup=h2h_result_kb(other_id))
        await cb.answer()
        return
    x, y = me.first_name, other.first_name
    text = "\n".join([
        texts.H2H_TITLE.format(x=x, y=y), "",
        texts.H2H_GAMES.format(n=fa_num(h["games"])),
        texts.H2H_X_WINS.format(x=x, n=fa_num(h["x_wins"]), rate=fa_num(h["rate"])),
        texts.H2H_Y_WINS.format(y=y, n=fa_num(h["y_wins"])),
        texts.H2H_DRAW.format(n=fa_num(h["draws"])),
    ])
    if h["together"]:
        text += "\n" + texts.H2H_TOGETHER.format(
            n=fa_num(h["together"]), w=fa_num(h["together_wins"]),
            rate=fa_num(h["together_rate"]))
    await cb.message.edit_text(text, reply_markup=h2h_result_kb(other_id))
    await cb.answer()


# ── نمودارها ──────────────────────────────────────────────
@router.message(F.text == texts.MENU_CHARTS)
async def menu_charts(msg: Message, state: FSMContext) -> None:
    await state.clear()
    me = await db.get_user(msg.from_user.id)
    if me is None:
        await msg.answer(texts.NOT_REGISTERED)
        return
    await msg.answer(texts.CHARTS_MENU, reply_markup=charts_menu_kb())


@router.callback_query(F.data == "menu:charts")
async def back_to_charts(cb: CallbackQuery) -> None:
    """دکمه‌ی «نمودارها» در صفحه‌ی رو‌در‌رو."""
    await cb.message.edit_text(texts.CHARTS_MENU,
                               reply_markup=charts_menu_kb(cb.from_user.id))
    await cb.answer()


@router.callback_query(F.data.startswith("chart:"))
async def send_chart(cb: CallbackQuery) -> None:
    kind = cb.data.split(":")[1]
    games = await db.all_games()
    users = await db.list_users()
    uid = cb.from_user.id
    me = next((u for u in users if u.telegram_id == uid), None)

    path = None
    if kind == "lb":
        path = charts.leaderboard_chart(leaderboard(games, users))
    elif kind == "monthly" and me:
        series = monthly_series(games, uid)
        path = charts.monthly_chart(series, me.first_name)
    elif kind == "pie" and me:
        s = user_stats(games, uid)
        path = charts.results_pie(s["wins"], s["losses"], s["draws"])
    elif kind == "h2h":
        other_id = int(cb.data.split(":")[2])
        if me:
            h = head_to_head(games, uid, other_id)
            other = next((u for u in users if u.telegram_id == other_id), None)
            if other:
                path = charts.h2h_chart(me.first_name, other.first_name,
                                        h["x_wins"], h["y_wins"], h["draws"])

    if path is None:
        await cb.answer(texts.CHART_EMPTY, show_alert=True)
        return
    await cb.answer()
    await cb.message.answer_photo(FSInputFile(str(path)))


# ── تولدها ────────────────────────────────────────────────
@router.message(F.text == texts.MENU_BIRTHDAYS)
async def menu_birthdays(msg: Message, state: FSMContext) -> None:
    await state.clear()
    users = await db.list_users()
    today = date.today()
    today_list, upcoming = [], []
    for u in users:
        if not u.birthdate:
            continue
        nb = next_birthday(u.birthdate, today)
        if nb is None:
            continue
        nxt, age = nb
        delta = (nxt - today).days
        if delta == 0:
            today_list.append((u, age))
        elif 0 < delta <= 7:
            upcoming.append((delta, u, age, nxt))

    lines = [texts.BIRTH_TITLE]
    if today_list:
        lines.append("")
        lines.append(texts.BIRTH_TODAY)
        for u, age in today_list:
            lines.append(texts.BIRTH_TODAY_LINE.format(
                name=u.full_name, age=fa_num(age)))
    if upcoming:
        lines.append("")
        lines.append(texts.BIRTH_UPCOMING)
        for delta, u, age, nxt in sorted(upcoming):
            lines.append(texts.BIRTH_LINE.format(
                name=u.full_name, age=fa_num(age), date=fa_date(nxt)))
    if not today_list and not upcoming:
        lines.append("")
        lines.append(texts.BIRTH_NONE)
    await msg.answer("\n".join(lines), reply_markup=main_menu())
