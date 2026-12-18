"""ثبت نتیجه هر دست بازی + ساخت پوستر قهرمان."""
from __future__ import annotations

import logging
import re
from datetime import date
from io import BytesIO

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import BufferedInputFile, CallbackQuery, FSInputFile, Message

from .. import texts

log = logging.getLogger("hokm.games")
from ..approval import notify_admin_new_game
from ..champion import build_poster, maybe_ai_enhance
from ..config import ADMIN_ID, AUTO_APPROVE_ADMIN, CHARTS_DIR
from ..db import db, side_of, winners_of
from ..keyboards import (
    MENU_LABELS, after_save_kb, confirm_kb, main_menu, opp_picker,
    partner_picker,
)
from ..utils import fa_money, en_digits, fa_date, fa_num

router = Router()


class Rec(StatesGroup):
    partner = State()
    opp1 = State()
    opp2 = State()
    admin_a1 = State()
    admin_a2 = State()
    admin_b1 = State()
    admin_b2 = State()
    score = State()
    confirm = State()


def parse_score(text: str) -> tuple[int, int] | None:
    """«7-3» یا «7 بر 3» یا «۷:۳» → (7, 3)"""
    t = en_digits(text).strip()
    t = re.sub(r"\s*(بر|با|vs|:)\s*", "-", t, flags=re.IGNORECASE)
    t = re.sub(r"[^\d\-/]", "", t)
    parts = [p for p in re.split(r"[-/]", t) if p]
    if len(parts) != 2:
        return None
    if not all(p.isdigit() for p in parts):
        return None
    a, b = int(parts[0]), int(parts[1])
    if a > 99 or b > 99:
        return None
    return a, b


async def _begin(msg: Message, state: FSMContext) -> None:
    """شروع ثبت نتیجه؛ مدیر می‌تواند نتیجه‌ی هر چهار بازیکنی را ثبت کند."""
    await state.clear()
    me = await db.get_user(msg.from_user.id)
    if me is None:
        await msg.answer(texts.NOT_REGISTERED)
        return
    users = await db.list_users()
    if len(users) < 4:
        await msg.answer(texts.REC_NEED_4.format(count=fa_num(len(users))))
        return

    if msg.from_user.id == ADMIN_ID:
        await state.update_data(recorded_by=msg.from_user.id, admin_record=True)
        await state.set_state(Rec.admin_a1)
        await msg.answer("👥 بازیکن اولِ تیم الف را انتخاب کن:",
                         reply_markup=opp_picker(users, 0, "admin_a1"))
        return

    others = [u for u in users if u.telegram_id != msg.from_user.id]
    await state.set_state(Rec.partner)
    await state.update_data(me=msg.from_user.id, recorded_by=msg.from_user.id,
                            admin_record=False)
    await msg.answer(texts.REC_CHOOSE_PARTNER, reply_markup=partner_picker(others, 0))


@router.message(F.text == texts.MENU_RECORD)
async def menu_record(message: Message, state: FSMContext) -> None:
    await state.clear()
    await _begin(message, state)


@router.callback_query(F.data == "menu:record")
async def cb_menu_record(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    assert cb.message is not None
    await _begin(cb.message, state)


# ── ثبت توسط مدیر: انتخاب آزاد چهار بازیکن ────────────────
async def _admin_pick_player(cb: CallbackQuery, state: FSMContext,
                             step: str, key: str, next_step: str | None,
                             next_key: str | None, prompt: str) -> None:
    parts = cb.data.split(":")
    data = await state.get_data()
    keys = ("team_a_p1", "team_a_p2", "team_b_p1", "team_b_p2")
    used = {int(data[k]) for k in keys if k in data}
    users = [u for u in await db.list_users() if u.telegram_id not in used]
    if parts[2] == "page":
        await cb.message.edit_reply_markup(
            reply_markup=opp_picker(users, int(parts[3]), step))
        await cb.answer()
        return

    uid = int(parts[2])
    if uid in used:
        await cb.answer("این بازیکن قبلاً انتخاب شده؛ یک نفر دیگر را بزن.",
                        show_alert=True)
        return
    await state.update_data(**{key: uid})
    if next_step and next_key:
        await state.set_state(getattr(Rec, next_step))
        next_used = used | {uid}
        next_users = [u for u in await db.list_users()
                      if u.telegram_id not in next_used]
        await cb.message.edit_text(
            prompt, reply_markup=opp_picker(next_users, 0, next_step))
    else:
        await state.set_state(Rec.score)
        await cb.message.edit_text(
            "✅ چهار بازیکن انتخاب شدند.\n"
            "حالا امتیاز تیم الف و تیم ب را وارد کن (مثلاً ۷ بر ۳):")
    await cb.answer()


@router.callback_query(Rec.admin_a1, F.data.startswith("rec:admin_a1:"))
async def admin_pick_a1(cb: CallbackQuery, state: FSMContext) -> None:
    await _admin_pick_player(cb, state, "admin_a1", "team_a_p1", "admin_a2",
                             "team_a_p2", "بازیکن دومِ تیم الف را انتخاب کن:")


@router.callback_query(Rec.admin_a2, F.data.startswith("rec:admin_a2:"))
async def admin_pick_a2(cb: CallbackQuery, state: FSMContext) -> None:
    await _admin_pick_player(cb, state, "admin_a2", "team_a_p2", "admin_b1",
                             "team_b_p1", "بازیکن اولِ تیم ب را انتخاب کن:")


@router.callback_query(Rec.admin_b1, F.data.startswith("rec:admin_b1:"))
async def admin_pick_b1(cb: CallbackQuery, state: FSMContext) -> None:
    await _admin_pick_player(cb, state, "admin_b1", "team_b_p1", "admin_b2",
                             "team_b_p2", "بازیکن دومِ تیم ب را انتخاب کن:")


@router.callback_query(Rec.admin_b2, F.data.startswith("rec:admin_b2:"))
async def admin_pick_b2(cb: CallbackQuery, state: FSMContext) -> None:
    await _admin_pick_player(cb, state, "admin_b2", "team_b_p2", None, None, "")


# ── انتخاب همبازی‌ها ──────────────────────────────────────
async def _page_users(state: FSMContext, exclude: set[int]) -> list:
    users = await db.list_users()
    return [u for u in users if u.telegram_id not in exclude]


@router.callback_query(Rec.partner, F.data.startswith("rec:partner:"))
async def pick_partner(cb: CallbackQuery, state: FSMContext) -> None:
    parts = cb.data.split(":")  # rec:partner:<uid|page>:<n>
    data = await state.get_data()
    me = data["me"]
    if parts[2] == "page":
        users = await _page_users(state, {me})
        await cb.message.edit_reply_markup(reply_markup=partner_picker(users, int(parts[3])))
        await cb.answer()
        return
    partner_id = int(parts[2])
    if partner_id == me:
        await cb.answer(texts.H2H_SAME, show_alert=True)
        return
    await state.update_data(partner=partner_id)
    await state.set_state(Rec.opp1)
    users = await _page_users(state, {me, partner_id})
    await cb.message.edit_text(texts.REC_CHOOSE_OPP1, reply_markup=opp_picker(users, 0, "opp1"))
    await cb.answer()


@router.callback_query(Rec.opp1, F.data.startswith("rec:opp1:"))
async def pick_opp1(cb: CallbackQuery, state: FSMContext) -> None:
    parts = cb.data.split(":")
    data = await state.get_data()
    exclude = {data["me"], data["partner"]}
    if parts[2] == "page":
        users = await _page_users(state, exclude)
        await cb.message.edit_reply_markup(
            reply_markup=opp_picker(users, int(parts[3]), "opp1"))
        await cb.answer()
        return
    opp1 = int(parts[2])
    if opp1 in exclude:
        await cb.answer("این نفر قبلاً انتخاب شده! 🚫", show_alert=True)
        return
    await state.update_data(opp1=opp1)
    await state.set_state(Rec.opp2)
    users = await _page_users(state, exclude | {opp1})
    await cb.message.edit_text(texts.REC_CHOOSE_OPP2, reply_markup=opp_picker(users, 0, "opp2"))
    await cb.answer()


@router.callback_query(Rec.opp2, F.data.startswith("rec:opp2:"))
async def pick_opp2(cb: CallbackQuery, state: FSMContext) -> None:
    parts = cb.data.split(":")
    data = await state.get_data()
    exclude = {data["me"], data["partner"], data["opp1"]}
    if parts[2] == "page":
        users = await _page_users(state, exclude)
        await cb.message.edit_reply_markup(
            reply_markup=opp_picker(users, int(parts[3]), "opp2"))
        await cb.answer()
        return
    opp2 = int(parts[2])
    if opp2 in exclude:
        await cb.answer("این نفر قبلاً انتخاب شده! 🚫", show_alert=True)
        return
    await state.update_data(opp2=opp2)
    await state.set_state(Rec.score)
    await cb.message.edit_text(texts.REC_ASK_SCORE)
    await cb.answer()


# ── امتیاز + تأیید ────────────────────────────────────────
@router.message(Rec.score, F.text, ~F.text.in_(MENU_LABELS))
async def ask_score(msg: Message, state: FSMContext) -> None:
    if msg.text.strip() in ("بازگشت", "انصراف", "❌ انصراف"):
        await state.clear()
        await msg.answer(texts.REC_CANCELLED, reply_markup=main_menu())
        return
    score = parse_score(msg.text)
    if score is None:
        await msg.answer(texts.REC_SCORE_INVALID)
        return
    sa, sb = score
    data = await state.get_data()
    if data.get("admin_record"):
        data.update(me=data["team_a_p1"], partner=data["team_a_p2"],
                    opp1=data["team_b_p1"], opp2=data["team_b_p2"])
        await state.update_data(me=data["me"], partner=data["partner"],
                                opp1=data["opp1"], opp2=data["opp2"])
    partner = await db.get_user(data["partner"])
    opp1 = await db.get_user(data["opp1"])
    opp2 = await db.get_user(data["opp2"])
    me = await db.get_user(data["me"])
    if not all((partner, opp1, opp2, me)):
        await state.clear()
        await msg.answer("⚠️ یکی از بازیکنان دیگه ثبت‌نام نیست؛ دوباره شروع کن.",
                         reply_markup=main_menu())
        return

    if sa > sb:
        winners = f"{me.full_name} + {partner.full_name}"
    elif sb > sa:
        winners = f"{opp1.full_name} + {opp2.full_name}"
    else:
        winners = "🤝 مساوی"

    await state.update_data(score_a=sa, score_b=sb)
    await state.set_state(Rec.confirm)
    team_a_label = "تیم الف" if data.get("admin_record") else texts.REC_TEAM_YOU
    team_b_label = "تیم ب" if data.get("admin_record") else texts.REC_TEAM_OPP
    text = (
        f"{texts.REC_CONFIRM_TITLE}\n\n"
        f"{team_a_label}: <b>{me.full_name} + {partner.full_name}</b>\n"
        f"{team_b_label}: <b>{opp1.full_name} + {opp2.full_name}</b>\n"
        f"{texts.REC_RESULT}: <b>{fa_num(sa)} بر {fa_num(sb)}</b>\n"
        f"{texts.REC_WINNER}: <b>{winners}</b>\n"
        f"{texts.REC_DATE}: {fa_date(date_now())}"
    )
    await msg.answer(text, reply_markup=confirm_kb())


def date_now():
    from datetime import date
    return date.today()


async def _send_match_frame(bot, game_id: int, game: dict,
                            users: dict[int, object]) -> None:
    """قاب نتیجه را برای ثبت‌کننده و گروه باشگاه بفرست؛ خطای عکس ثبت نتیجه را مختل نکند."""
    from ..match_frame import build_match_frame

    ids_a = (game["team_a_p1"], game["team_a_p2"])
    ids_b = (game["team_b_p1"], game["team_b_p2"])

    async def player(uid: int) -> dict:
        user = users.get(uid)
        if user is None:
            return {"name": str(uid), "photo": None}
        photo = None
        if user.photo_file_id:
            try:
                buf = BytesIO()
                await bot.download(user.photo_file_id, destination=buf)
                photo = buf.getvalue()
            except Exception as exc:
                log.info("دریافت عکس بازیکن %s نشد: %s", uid, exc)
        return {"name": user.full_name, "photo": photo}

    try:
        team_a = [await player(uid) for uid in ids_a]
        team_b = [await player(uid) for uid in ids_b]
        sa, sb = int(game["score_a"]), int(game["score_b"])
        winner = "a" if sa > sb else ("b" if sb > sa else None)
        score = f"{fa_num(sa)} بر {fa_num(sb)}"
        pending = game.get("status") == "pending"
        state_text = "پیش‌نمایش؛ در انتظار تأیید مدیر" if pending else "نتیجه ثبت و تأیید شد"
        image = build_match_frame(
            team_a, team_b, score, fa_date(date_now()), state_text, winner)
        caption = (f"🃏 قاب نتیجه‌ی بازی #{fa_num(game_id)}\n"
                   f"{score} — " + ("در انتظار تأیید مدیر" if pending else "تأییدشده"))
        targets = {int(game["recorded_by"])}
        group_id = await db.get_setting("archive_chat")
        if group_id:
            try:
                targets.add(int(group_id))
            except (TypeError, ValueError):
                log.warning("شناسه‌ی گروه آرشیو معتبر نیست: %r", group_id)
        for chat_id in targets:
            try:
                await bot.send_photo(
                    chat_id=chat_id,
                    photo=BufferedInputFile(image, filename=f"hokm_result_{game_id}.png"),
                    caption=caption,
                )
            except Exception as exc:
                log.warning("ارسال قاب بازی #%s به %s ناموفق: %s", game_id, chat_id, exc)
    except Exception:
        log.exception("ساخت قاب نتیجه‌ی بازی #%s ناموفق بود", game_id)


@router.callback_query(Rec.confirm, F.data == "rec:confirm")
async def confirm_save(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    sa, sb = data["score_a"], data["score_b"]
    me_id = data["me"]  # بازیکن اول تیم الف
    recorder_id = int(data.get("recorded_by", cb.from_user.id))

    # آیا ثبت‌کننده مدیر است و نتیجه‌ی او تأیید خودکار می‌شود؟
    auto_ok = AUTO_APPROVE_ADMIN and recorder_id == ADMIN_ID
    status = "approved" if auto_ok else "pending"

    game_id = await db.add_game(
        recorded_by=recorder_id,
        team_a=(me_id, data["partner"]),
        team_b=(data["opp1"], data["opp2"]),
        score_a=sa, score_b=sb,
        status=status,
    )
    await state.clear()

    saved_game = {
        "id": game_id, "recorded_by": recorder_id,
        "team_a_p1": me_id, "team_a_p2": data["partner"],
        "team_b_p1": data["opp1"], "team_b_p2": data["opp2"],
        "score_a": sa, "score_b": sb, "status": status,
    }
    users = {u.telegram_id: u for u in await db.list_users()}
    a_name = f"{users[me_id].full_name} + {users[data['partner']].full_name}"
    b_name = f"{users[data['opp1']].full_name} + {users[data['opp2']].full_name}"
    if sa > sb:
        winners, score = a_name, f"{fa_num(sa)} بر {fa_num(sb)}"
    elif sb > sa:
        winners, score = b_name, f"{fa_num(sb)} بر {fa_num(sa)}"
    else:
        winners, score = "🤝 مساوی", f"{fa_num(sa)} بر {fa_num(sb)}"

    if auto_ok:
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
                            f"{'+' if delta > 0 else ''}{fa_money(delta)} → {fa_money(bal)} تومان")
            coin_lines = "\n\n💰 <b>حساب‌ها</b>\n" + "\n".join(rows)
        await cb.message.edit_text(
            f"{texts.REC_AUTO_APPROVED}\n\n"
            f"{texts.REC_WINNER}: <b>{winners}</b>\n"
            f"{texts.REC_RESULT}: {score}{coin_lines}",
            reply_markup=after_save_kb(game_id),
        )
        await cb.answer("✅ ثبت و تأیید شد")
        await _send_match_frame(cb.bot, game_id, saved_game, users)
        return

    await cb.message.edit_text(
        f"{texts.REC_PENDING}\n\n"
        f"{texts.REC_WINNER}: <b>{winners}</b>\n"
        f"{texts.REC_RESULT}: {score}",
        reply_markup=after_save_kb(game_id, pending=True),
    )
    await cb.answer("⏳ ارسال شد برای تأیید مدیر")
    sent = await notify_admin_new_game(cb.bot, game_id)
    if not sent:
        await cb.message.answer(texts.ADMIN_SEND_FAIL)
    await _send_match_frame(cb.bot, game_id, saved_game, users)


# ── پوسترهای فانتزی: قهرمان و بازنده ─────────────────────
@router.callback_query(F.data == "rec:cancel")
async def cancel_record_cb(cb: CallbackQuery, state: FSMContext) -> None:
    """دکمه‌ی شیشه‌ای «انصراف» در جریان ثبت نتیجه."""
    await state.clear()
    try:
        await cb.message.edit_text("❌ ثبت نتیجه لغو شد.")
    except Exception:
        await cb.message.answer("❌ ثبت نتیجه لغو شد.")
    await cb.answer()
    await cb.message.answer(texts.REC_CANCELLED, reply_markup=main_menu())


@router.callback_query(F.data.startswith("rec:fantasy:"))
async def make_fantasy(cb: CallbackQuery, state: FSMContext) -> None:
    """ساخت و ارسال دو پوستر فانتزی (برنده طلایی، بازنده بارانی)."""
    from ..fantasy import send_posters

    await state.clear()
    game_id = int(cb.data.split(":")[2])
    game = await db.get_game(game_id)
    if game is None:
        await cb.answer("بازی پیدا نشد", show_alert=True)
        return
    if game.get("status") != "approved":
        await cb.answer("پوستر فقط برای بازی تأییدشده ساخته می‌شود", show_alert=True)
        return
    if int(game["score_a"]) == int(game["score_b"]):
        await cb.answer("بازی مساوی بوده — پوستر ندارد", show_alert=True)
        return

    await cb.answer(texts.FANTASY_BUSY)
    users = {u.telegram_id: u for u in await db.list_users()}
    try:
        await send_posters(cb.bot, cb.message.chat.id, game, users)
    except Exception as e:
        log.warning("پوستر فانتزی ناموفق: %s", e)
        await cb.message.answer("⚠️ ساخت پوستر ناموفق بود. دوباره تلاش کن.")


# ── پوستر قهرمان ─────────────────────────────────────────
@router.callback_query(F.data.startswith("rec:poster:"))
async def make_poster(cb: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    game_id = int(cb.data.split(":")[2])
    game = await db.get_game(game_id)
    if game is None:
        await cb.answer("بازی پیدا نشد", show_alert=True)
        return
    if game.get("status") == "pending":
        await cb.answer(texts.POSTER_WAIT_APPROVAL, show_alert=True)
        return
    if game.get("status") == "rejected":
        await cb.answer(texts.POSTER_REJECTED, show_alert=True)
        return
    await cb.answer(texts.POSTER_BUSY)

    w1, w2 = winners_of(game)
    users = {u.telegram_id: u for u in await db.list_users()}
    winners_info = []
    for uid in (w1, w2):
        u = users.get(uid)
        if u is None:
            continue
        photo_bytes = None
        if u.photo_file_id:
            try:
                buf = BytesIO()
                await cb.bot.download(u.photo_file_id, destination=buf)
                photo_bytes = buf.getvalue()
            except Exception:
                photo_bytes = None
        winners_info.append({"name": u.full_name, "photo": photo_bytes})

    if not winners_info:
        await cb.answer("⚠️ برنده‌ها پیدا نشدند", show_alert=True)
        return

    sa, sb = game["score_a"], game["score_b"]
    if sa >= sb:
        score_text = f"{fa_num(sa)} بر {fa_num(sb)}"
    else:
        score_text = f"{fa_num(sb)} بر {fa_num(sa)}"

    played = game["played_at"][:10]
    date_text = fa_date(date.fromisoformat(played)) if _valid_date(played) else fa_num(played)

    try:
        out = CHARTS_DIR / f"poster_{game_id}.png"
        build_poster(winners_info, score_text, date_text, out)
        out = await maybe_ai_enhance(out, CHARTS_DIR / f"poster_ai_{game_id}.png")
        await cb.message.answer_photo(
            FSInputFile(str(out)), caption=texts.POSTER_DONE)
    except Exception:
        await cb.message.answer(texts.POSTER_FAIL)


def _valid_date(s: str) -> bool:
    try:
        date.fromisoformat(s)
        return True
    except ValueError:
        return False
