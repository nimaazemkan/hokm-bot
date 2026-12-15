"""هندلرهای مدیر: تأیید/رد نتایج، لیست در انتظار، معرفی پروژه."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import texts
from ..approval import game_card, notify_players, review_kb, users_map
from ..config import ADMIN_ID
from ..db import db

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
        await cb.answer("✅ تأیید شد")
        await notify_players(cb.bot, game, approved=True)
    else:
        await db.set_game_status(game_id, "rejected", by=cb.from_user.id)
        game["status"] = "rejected"
        try:
            await cb.message.edit_text(
                (cb.message.text or "") + "\n\n❌ <b>رد شد</b>")
        except Exception:
            pass
        await cb.answer("❌ رد شد")
        await notify_players(cb.bot, game, approved=False)
