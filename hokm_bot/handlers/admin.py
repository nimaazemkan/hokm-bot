"""هندلرهای مدیر: تأیید/رد نتایج، لیست در انتظار، معرفی پروژه."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from .. import texts
from ..approval import game_card, notify_players, review_kb, users_map
from ..config import ADMIN_ID
from ..db import db
from ..utils import fa_money, fa_num

router = Router()


def _is_admin(uid: int) -> bool:
    return uid == ADMIN_ID


@router.message(Command("about"))
async def cmd_about(msg: Message, state: FSMContext) -> None:
    await state.clear()
    await msg.answer(texts.ABOUT)


@router.message(Command("pending"))
async def cmd_pending(msg: Message, state: FSMContext) -> None:
    if not _is_admin(msg.from_user.id):
        await msg.answer(texts.ADMIN_ONLY)
        return
    pending = await db.pending_games()
    if not pending:
        await msg.answer(texts.ADMIN_NOTHING_PENDING)
        return
    users = await users_map()
    await msg.answer(texts.ADMIN_PENDING_TITLE + "\n" +
                     texts.ADMIN_PENDING_COUNT.format(n=len(pending)))
    for g in pending[:20]:
        await msg.answer(game_card(g, users), reply_markup=review_kb(g["id"]))


@router.message(Command("export"))
async def cmd_export(msg: Message, from_cb: bool = False) -> None:
    """ارسال کل آمار به‌صورت CSV و JSON (فقط مدیر)."""
    if not from_cb and not _is_admin(msg.from_user.id):
        await msg.answer(texts.ADMIN_ONLY)
        return

    import csv
    import io
    import json
    from datetime import datetime

    games = await db.export_games()
    users = await db.list_users()
    balances = await db.coin_balances()

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["شماره", "تاریخ بازی", "تیم الف", "تیم ب",
                "امتیاز الف", "امتیاز ب", "برنده", "وضعیت", "ثبت‌کننده"])
    for g in games:
        winner = g["a1"] and (g["a1"] if g["score_a"] > g["score_b"] else g["b1"]) or ""
        w.writerow([
            g["id"], g["played_at"],
            f'{g["a1"]} و {g["a2"]}', f'{g["b1"]} و {g["b2"]}',
            g["score_a"], g["score_b"], winner, g["status"], g["recorded_by"],
        ])

    # BOM تا اکسل فارسی را درست نشان دهد
    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    await msg.answer_document(
        BufferedInputFile(csv_bytes, filename="hokm-results.csv"),
        caption=f"📊 {len(games)} بازی — خروجی CSV (در اکسل باز کن)",
    )

    payload = {
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "users": [
            {"telegram_id": u.telegram_id, "first_name": u.first_name,
             "last_name": u.last_name, "birthdate": u.birthdate,
             "username": u.username,
             "coins": balances.get(u.telegram_id, 0),
             "created_at": getattr(u, "created_at", None)}
            for u in users
        ],
        "games": games,
    }
    json_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    await msg.answer_document(
        BufferedInputFile(json_bytes, filename="hokm-backup.json"),
        caption=f"💾 نسخه‌ی کامل: {len(users)} بازیکن و {len(games)} بازی",
    )


@router.callback_query(F.data.startswith("adm:"))
async def review_game(cb: CallbackQuery, state: FSMContext) -> None:
    if not _is_admin(cb.from_user.id):
        await cb.answer(texts.ADMIN_ONLY, show_alert=True)
        return
    _, action, gid = cb.data.split(":")
    game_id = int(gid)
    game = await db.get_game(game_id)
    if game is None:
        await cb.answer("این بازی پیدا نشد.", show_alert=True)
        return
    if game.get("status") != "pending":
        await cb.answer("این مورد قبلاً بررسی شده.", show_alert=True)
        return

    if action == "ok":
        await db.set_game_status(game_id, "approved", by=cb.from_user.id)
        game["status"] = "approved"
        try:
            await cb.message.edit_text(
                (cb.message.text or "") + "\n\n✅ <b>تأیید شد</b>")
        except Exception:
            pass
        # 🪙 سکه‌ها: برنده +۲۵۰ برای هر نفر، بازنده −۲۵۰
        from ..coins import award_for_game

        awarded = await award_for_game(game)
        await cb.answer("✅ تأیید شد")
        await notify_players(cb.bot, game, approved=True)
        if awarded:
            lines = []
            for uid, delta in awarded:
                u = await db.get_user(uid)
                bal = await db.coin_balance(uid)
                sign = "➕" if delta > 0 else "➖"
                lines.append(f"{sign} <b>{u.full_name if u else uid}</b>: "
                             f"{'+' if delta > 0 else ''}{fa_num(delta)} → "
                             f"موجودی {fa_money(bal)} تومان")
            try:
                await cb.bot.send_message(
                    ADMIN_ID, "💰 <b>حساب این بازی ثبت شد</b>\n\n" + "\n".join(lines))
            except Exception:
                pass
    else:
        await db.set_game_status(game_id, "rejected", by=cb.from_user.id)
        game["status"] = "rejected"
        try:
            await cb.message.edit_text(
                (cb.message.text or "") + "\n\n❌ <b>رد شد</b>")
        except Exception:
            pass
        from ..coins import revoke_for_game

        await revoke_for_game(game_id)
        await cb.answer("❌ رد شد")
        await notify_players(cb.bot, game, approved=False)
