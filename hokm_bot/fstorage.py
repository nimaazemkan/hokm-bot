"""
ذخیره‌سازی وضعیت گفتگو (FSM) روی SQLite.
با MemoryStorage هر ری‌استارت ربات، کاربرِ وسط ثبت‌نام یا ثبت نتیجه «گم» می‌شد؛
اینجا وضعیت‌ها روی دیسک می‌مانند و گفتگو از همان‌جا ادامه پیدا می‌کند.
"""
from __future__ import annotations

import json
from typing import Any, Optional

import aiosqlite

from aiogram.fsm.state import State
from aiogram.fsm.storage.base import BaseStorage, StorageKey

SCHEMA = """
CREATE TABLE IF NOT EXISTS fsm_states (
    key        TEXT PRIMARY KEY,
    state      TEXT,
    data       TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);
"""


def _key_of(key: StorageKey) -> str:
    return "|".join(str(p) for p in (
        key.bot_id, key.chat_id, key.user_id,
        key.thread_id, key.business_connection_id, key.destiny))


class SQLiteStorage(BaseStorage):
    """جایگزین پایدار MemoryStorage."""

    def __init__(self, path: str) -> None:
        self.path = str(path)
        self._conn: Optional[aiosqlite.Connection] = None

    async def _ensure(self) -> aiosqlite.Connection:
        if self._conn is None:
            self._conn = await aiosqlite.connect(self.path)
            await self._conn.executescript(SCHEMA)
            await self._conn.commit()
        return self._conn

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    # ── state ────────────────────────────────────────────
    @staticmethod
    def _dump_state(state: Any) -> Optional[str]:
        if state is None:
            return None
        return state.state if isinstance(state, State) else str(state)

    async def set_state(self, key: StorageKey, state: Any = None) -> None:
        conn = await self._ensure()
        await conn.execute(
            """INSERT INTO fsm_states (key, state, data, updated_at)
               VALUES (?, ?, '{}', datetime('now'))
               ON CONFLICT(key) DO UPDATE SET
                 state=excluded.state, updated_at=excluded.updated_at""",
            (_key_of(key), self._dump_state(state)),
        )
        await conn.commit()

    async def get_state(self, key: StorageKey) -> Optional[str]:
        conn = await self._ensure()
        cur = await conn.execute(
            "SELECT state FROM fsm_states WHERE key=?", (_key_of(key),))
        row = await cur.fetchone()
        return row[0] if row and row[0] else None

    # ── data ─────────────────────────────────────────────
    async def set_data(self, key: StorageKey, data: dict[str, Any]) -> None:
        conn = await self._ensure()
        await conn.execute(
            """INSERT INTO fsm_states (key, state, data, updated_at)
               VALUES (?, NULL, ?, datetime('now'))
               ON CONFLICT(key) DO UPDATE SET
                 data=excluded.data, updated_at=excluded.updated_at""",
            (_key_of(key), json.dumps(data, ensure_ascii=False)),
        )
        await conn.commit()

    async def get_data(self, key: StorageKey) -> dict[str, Any]:
        conn = await self._ensure()
        cur = await conn.execute(
            "SELECT data FROM fsm_states WHERE key=?", (_key_of(key),))
        row = await cur.fetchone()
        if not row or not row[0]:
            return {}
        try:
            return json.loads(row[0])
        except json.JSONDecodeError:
            return {}
