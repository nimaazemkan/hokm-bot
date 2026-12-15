"""لایه دیتابیس ربات حکم (SQLite با aiosqlite) + محاسبات آماری."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

import aiosqlite

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    telegram_id   INTEGER PRIMARY KEY,
    first_name    TEXT NOT NULL,
    last_name     TEXT NOT NULL,
    birthdate     TEXT,               -- ISO میلادی yyyy-mm-dd
    photo_file_id TEXT,
    username      TEXT,
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS games (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_by INTEGER NOT NULL,
    played_at   TEXT NOT NULL,        -- ISO datetime
    team_a_p1   INTEGER NOT NULL,     -- تیم الف = تیم ثبت‌کننده
    team_a_p2   INTEGER NOT NULL,
    team_b_p1   INTEGER NOT NULL,     -- تیم ب = حریف‌ها
    team_b_p2   INTEGER NOT NULL,
    score_a     INTEGER NOT NULL,
    score_b     INTEGER NOT NULL,
    status      TEXT NOT NULL DEFAULT 'approved',  -- pending | approved | rejected
    approved_by INTEGER,
    approved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_games_played ON games(played_at);

-- گالری لحظات شیرین (عکس/ویدیو/... که بچه‌ها می‌فرستند)
CREATE TABLE IF NOT EXISTS moments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_id  INTEGER NOT NULL,
    kind       TEXT NOT NULL,          -- photo|video|animation|video_note|document|text
    file_id    TEXT,
    text       TEXT,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_moments_created ON moments(created_at);

-- تنظیمات ساده (مثل شناسه گروه)
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- چت خصوصی رله‌ای بین اعضا
CREATE TABLE IF NOT EXISTS chats (
    a_id       INTEGER NOT NULL,       -- همیشه a_id < b_id
    b_id       INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    last_at    TEXT NOT NULL,
    PRIMARY KEY (a_id, b_id)
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_id   INTEGER NOT NULL,
    receiver_id INTEGER NOT NULL,
    kind        TEXT,
    text        TEXT,
    created_at  TEXT NOT NULL
);

-- تبریک‌های تولد که فرستاده شده (تا دوباره تکرار نشود)
CREATE TABLE IF NOT EXISTS coin_tx (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL,
    delta      INTEGER NOT NULL,
    game_id    INTEGER,
    reason     TEXT,
    created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_coin_game_user
    ON coin_tx(game_id, user_id) WHERE game_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_coin_user ON coin_tx(user_id);

CREATE TABLE IF NOT EXISTS birthday_greetings (
    user_id INTEGER NOT NULL,
    jyear   INTEGER NOT NULL,
    sent_at TEXT NOT NULL,
    PRIMARY KEY (user_id, jyear)
);
"""


# ── مدل‌ها ────────────────────────────────────────────────
@dataclass
class User:
    telegram_id: int
    first_name: str
    last_name: str
    birthdate: Optional[str] = None
    photo_file_id: Optional[str] = None
    username: Optional[str] = None

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


# ── توابع خالص آماری (روی ردیف‌های بازی) ──────────────────
def side_of(game: dict, uid: int) -> Optional[str]:
    """کدام تیم بازیکن؟ 'a' | 'b' | None"""
    if uid in (game["team_a_p1"], game["team_a_p2"]):
        return "a"
    if uid in (game["team_b_p1"], game["team_b_p2"]):
        return "b"
    return None


def result_of(game: dict, uid: int) -> Optional[bool]:
    """True=برد، False=باخت، None=مساوی (بازیکن باید در بازی باشد)"""
    side = side_of(game, uid)
    if side is None:
        return None
    sa, sb = game["score_a"], game["score_b"]
    if sa == sb:
        return None
    if side == "a":
        return sa > sb
    return sb > sa


def winners_of(game: dict) -> tuple[int, int]:
    if game["score_a"] > game["score_b"]:
        return game["team_a_p1"], game["team_a_p2"]
    return game["team_b_p1"], game["team_b_p2"]


def _streaks(results: list[Optional[bool]]) -> tuple[int, int, int]:
    """(برد پیاپی فعلی، بهترین برد پیاپی، بهترین باخت پیاپی) — نتایج از قدیم به جدید"""
    cur_w = best_w = 0
    cur_l = best_l = 0
    for r in results:
        if r is True:
            cur_w = cur_w + 1 if cur_w > 0 else 1
            best_w = max(best_w, cur_w)
            cur_l = 0
        elif r is False:
            cur_l = cur_l + 1 if cur_l > 0 else 1
            best_l = max(best_l, cur_l)
            cur_w = 0
        # مساوی: رشته رو قطع نمی‌کنه
    # برد پیاپی «فعلی»: از انتها تا اولین شکست
    now_w = 0
    for r in reversed(results):
        if r is True:
            now_w += 1
        elif r is False:
            break
    return now_w, best_w, best_l


def user_stats(games: list[dict], uid: int) -> dict:
    mine = [g for g in games if side_of(g, uid) is not None]
    mine.sort(key=lambda g: g["played_at"])
    wins = sum(1 for g in mine if result_of(g, uid) is True)
    draws = sum(1 for g in mine if result_of(g, uid) is None)
    losses = len(mine) - wins - draws
    results = [result_of(g, uid) for g in mine]
    now_w, best_w, best_l = _streaks(results)
    rate = round(100 * wins / len(mine)) if mine else 0
    return {
        "games": len(mine), "wins": wins, "losses": losses, "draws": draws,
        "rate": rate, "streak_now": now_w, "streak_best": best_w,
        "loss_streak_best": best_l,
    }


def leaderboard(games: list[dict], users: list[User]) -> list[dict]:
    rows = []
    for u in users:
        s = user_stats(games, u.telegram_id)
        s["user"] = u
        rows.append(s)
    # مرتب‌سازی: برد بیشتر، بعد درصد برد بیشتر
    rows.sort(key=lambda r: (-r["wins"], -r["rate"], -r["games"]))
    return rows


def head_to_head(games: list[dict], x: int, y: int) -> dict:
    xw = yw = draws = together = together_w = 0
    for g in games:
        sx, sy = side_of(g, x), side_of(g, y)
        if sx is None or sy is None:
            continue
        if sx != sy:
            r = result_of(g, x)
            if r is None:
                draws += 1
            elif r:
                xw += 1
            else:
                yw += 1
        else:
            together += 1
            if result_of(g, x) is True:
                together_w += 1
    return {
        "games": xw + yw + draws, "x_wins": xw, "y_wins": yw, "draws": draws,
        "together": together, "together_wins": together_w,
        "rate": round(100 * xw / (xw + yw)) if (xw + yw) else 0,
        "together_rate": round(100 * together_w / together) if together else 0,
    }


def partner_stats(games: list[dict], uid: int) -> dict[int, dict]:
    """آمار همبازی‌ها: شناسه‌های هم‌تیمی → بازی/برد"""
    agg: dict[int, dict] = defaultdict(lambda: {"games": 0, "wins": 0})
    for g in games:
        side = side_of(g, uid)
        if side is None:
            continue
        if side == "a":
            partner = g["team_a_p2"] if g["team_a_p1"] == uid else g["team_a_p1"]
        else:
            partner = g["team_b_p2"] if g["team_b_p1"] == uid else g["team_b_p1"]
        agg[partner]["games"] += 1
        if result_of(g, uid) is True:
            agg[partner]["wins"] += 1
    return dict(agg)


def rival_stats(games: list[dict], uid: int) -> dict[int, dict]:
    """آمار حریف‌ها: شناسه‌های مقابل → بازی/برد من"""
    agg: dict[int, dict] = defaultdict(lambda: {"games": 0, "wins": 0})
    for g in games:
        side = side_of(g, uid)
        if side is None:
            continue
        rivals = (
            (g["team_b_p1"], g["team_b_p2"]) if side == "a"
            else (g["team_a_p1"], g["team_a_p2"])
        )
        for r in rivals:
            agg[r]["games"] += 1
            if result_of(g, uid) is True:
                agg[r]["wins"] += 1
    return dict(agg)


def monthly_series(games: list[dict], uid: int) -> list[tuple[str, int, int]]:
    """(ماه ISO، بازی، برد) برای بازیکن — از قدیم به جدید"""
    agg: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for g in games:
        if side_of(g, uid) is None:
            continue
        month = g["played_at"][:7]
        agg[month][0] += 1
        if result_of(g, uid) is True:
            agg[month][1] += 1
    return [(m, v[0], v[1]) for m, v in sorted(agg.items())]


# ── کلاس دیتابیس ─────────────────────────────────────────
class Database:
    def __init__(self, path=DB_PATH):
        self.path = str(path)
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON")
        await self._conn.executescript(SCHEMA)
        await self._migrate()
        await self._conn.commit()

    async def _migrate(self) -> None:
        """اضافه‌کردن ستون‌های جدید به دیتابیس‌های قدیمی (بدون از دست رفتن داده)."""
        cur = await self.conn.execute("PRAGMA table_info(moments)")
        mcols = {row[1] for row in await cur.fetchall()}
        for name, ddl in (
            ("archive_chat", "ALTER TABLE moments ADD COLUMN archive_chat INTEGER"),
            ("archive_msg", "ALTER TABLE moments ADD COLUMN archive_msg INTEGER"),
        ):
            if name not in mcols:
                await self.conn.execute(ddl)

        cur = await self.conn.execute("PRAGMA table_info(games)")
        cols = {row[1] for row in await cur.fetchall()}
        for name, ddl in (
            ("status", "ALTER TABLE games ADD COLUMN status TEXT NOT NULL "
                       "DEFAULT 'approved'"),
            ("approved_by", "ALTER TABLE games ADD COLUMN approved_by INTEGER"),
            ("approved_at", "ALTER TABLE games ADD COLUMN approved_at TEXT"),
        ):
            if name not in cols:
                await self.conn.execute(ddl)

    async def close(self) -> None:
        if self._conn:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        assert self._conn is not None, "دیتابیس متصل نیست؛ اول connect() صدا بزن"
        return self._conn

    # ── کاربران ──────────────────────────────────────────
    async def get_user(self, uid: int) -> Optional[User]:
        cur = await self.conn.execute("SELECT * FROM users WHERE telegram_id=?", (uid,))
        row = await cur.fetchone()
        return self._row_to_user(row) if row else None

    async def upsert_user(self, u: User) -> None:
        await self.conn.execute(
            """INSERT INTO users (telegram_id, first_name, last_name, birthdate,
                                  photo_file_id, username, created_at)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(telegram_id) DO UPDATE SET
                 first_name=excluded.first_name, last_name=excluded.last_name,
                 birthdate=COALESCE(excluded.birthdate, users.birthdate),
                 photo_file_id=COALESCE(excluded.photo_file_id, users.photo_file_id),
                 username=COALESCE(excluded.username, users.username)""",
            (u.telegram_id, u.first_name, u.last_name, u.birthdate,
             u.photo_file_id, u.username, datetime.now().isoformat(timespec="seconds")),
        )
        await self.conn.commit()

    async def list_users(self) -> list[User]:
        cur = await self.conn.execute(
            "SELECT * FROM users ORDER BY first_name COLLATE NOCASE")
        rows = await cur.fetchall()
        return [self._row_to_user(r) for r in rows]

    async def count_users(self) -> int:
        cur = await self.conn.execute("SELECT COUNT(*) FROM users")
        row = await cur.fetchone()
        return int(row[0])

    @staticmethod
    def _row_to_user(row) -> User:
        return User(
            telegram_id=row["telegram_id"], first_name=row["first_name"],
            last_name=row["last_name"], birthdate=row["birthdate"],
            photo_file_id=row["photo_file_id"], username=row["username"],
        )

    # ── بازی‌ها ──────────────────────────────────────────
    async def add_game(
        self, recorded_by: int,
        team_a: tuple[int, int], team_b: tuple[int, int],
        score_a: int, score_b: int, played_at: Optional[str] = None,
        status: str = "pending",
    ) -> int:
        cur = await self.conn.execute(
            """INSERT INTO games (recorded_by, played_at, team_a_p1, team_a_p2,
                                  team_b_p1, team_b_p2, score_a, score_b, status)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (recorded_by, played_at or datetime.now().isoformat(timespec="seconds"),
             team_a[0], team_a[1], team_b[0], team_b[1], score_a, score_b, status),
        )
        await self.conn.commit()
        return int(cur.lastrowid)

    async def all_games(self, status: Optional[str] = "approved") -> list[dict]:
        """
        بازی‌ها؛ پیش‌فرض فقط تأییدشده‌ها (تا آمار فقط روی نتایج قطعی باشد).
        status=None → همه‌ی بازی‌ها با هر وضعیتی.
        """
        if status is None:
            cur = await self.conn.execute(
                "SELECT * FROM games ORDER BY played_at ASC")
        else:
            cur = await self.conn.execute(
                "SELECT * FROM games WHERE status=? ORDER BY played_at ASC",
                (status,))
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def pending_games(self) -> list[dict]:
        return await self.all_games("pending")

    async def set_game_status(self, game_id: int, status: str,
                              by: Optional[int] = None) -> None:
        await self.conn.execute(
            "UPDATE games SET status=?, approved_by=?, approved_at=? WHERE id=?",
            (status, by, datetime.now().isoformat(timespec="seconds"), game_id),
        )
        await self.conn.commit()

    async def count_pending(self) -> int:
        cur = await self.conn.execute(
            "SELECT COUNT(*) FROM games WHERE status='pending'")
        row = await cur.fetchone()
        return int(row[0])

    async def get_game(self, game_id: int) -> Optional[dict]:
        cur = await self.conn.execute("SELECT * FROM games WHERE id=?", (game_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


    # ── تنظیمات ──────────────────────────────────────────
    async def export_games(self) -> list[dict]:
        """همه‌ی بازی‌ها (هر وضعیتی) همراه با نام بازیکنان."""
        cur = await self.conn.execute(
            """
            SELECT g.*,
                   ua1.first_name || ' ' || ua1.last_name AS a1,
                   ua2.first_name || ' ' || ua2.last_name AS a2,
                   ub1.first_name || ' ' || ub1.last_name AS b1,
                   ub2.first_name || ' ' || ub2.last_name AS b2
              FROM games g
              LEFT JOIN users ua1 ON ua1.telegram_id = g.team_a_p1
              LEFT JOIN users ua2 ON ua2.telegram_id = g.team_a_p2
              LEFT JOIN users ub1 ON ub1.telegram_id = g.team_b_p1
              LEFT JOIN users ub2 ON ub2.telegram_id = g.team_b_p2
             ORDER BY g.id
            """
        )
        rows = await cur.fetchall()
        await cur.close()
        return [dict(r) for r in rows]

    async def set_moment_archive(self, moment_id: int, chat_id: int,
                                 msg_id: int) -> None:
        """ثبت محل نسخه‌ی آرشیوی یک لحظه (در کانال آرشیو)."""
        await self.conn.execute(
            "UPDATE moments SET archive_chat=?, archive_msg=? WHERE id=?",
            (chat_id, msg_id, moment_id),
        )
        await self.conn.commit()

    # ── سکه‌ها ────────────────────────────────────────────
    async def add_coin_tx(self, user_id: int, delta: int,
                          game_id: int | None = None,
                          reason: str = "game") -> bool:
        """ثبت تراکنش سکه. برای بازی‌ها تکراری ثبت نمی‌شود."""
        cur = await self.conn.execute(
            """INSERT OR IGNORE INTO coin_tx (user_id, delta, game_id, reason, created_at)
               VALUES (?,?,?,?,?)""",
            (user_id, delta, game_id, reason,
             datetime.now().isoformat(timespec="seconds")),
        )
        await self.conn.commit()
        return cur.rowcount > 0

    async def coin_balance(self, user_id: int) -> int:
        cur = await self.conn.execute(
            "SELECT COALESCE(SUM(delta),0) FROM coin_tx WHERE user_id=?", (user_id,))
        row = await cur.fetchone()
        return int(row[0]) if row else 0

    async def coin_balances(self) -> dict[int, int]:
        cur = await self.conn.execute(
            "SELECT user_id, SUM(delta) FROM coin_tx GROUP BY user_id")
        rows = await cur.fetchall()
        return {int(r[0]): int(r[1]) for r in rows}

    async def coin_history(self, user_id: int, limit: int = 10) -> list[dict]:
        cur = await self.conn.execute(
            """SELECT * FROM coin_tx WHERE user_id=?
               ORDER BY id DESC LIMIT ?""", (user_id, limit))
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def game_has_coins(self, game_id: int) -> bool:
        cur = await self.conn.execute(
            "SELECT 1 FROM coin_tx WHERE game_id=? LIMIT 1", (game_id,))
        return await cur.fetchone() is not None

    async def revoke_game_coins(self, game_id: int) -> None:
        await self.conn.execute("DELETE FROM coin_tx WHERE game_id=?", (game_id,))
        await self.conn.commit()

    async def reset_coins(self, reason_like: str = "game") -> int:
        cur = await self.conn.execute(
            "DELETE FROM coin_tx WHERE reason=?", (reason_like,))
        await self.conn.commit()
        return cur.rowcount

    async def get_setting(self, key: str) -> Optional[str]:
        cur = await self.conn.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = await cur.fetchone()
        return row[0] if row else None

    async def set_setting(self, key: str, value: str) -> None:
        await self.conn.execute(
            """INSERT INTO settings (key, value) VALUES (?,?)
               ON CONFLICT(key) DO UPDATE SET value=excluded.value""",
            (key, value))
        await self.conn.commit()

    async def del_setting(self, key: str) -> None:
        await self.conn.execute("DELETE FROM settings WHERE key=?", (key,))
        await self.conn.commit()

    # ── گالری لحظات ──────────────────────────────────────
    async def add_moment(self, sender_id: int, kind: str,
                         file_id: Optional[str] = None,
                         text: Optional[str] = None) -> int:
        cur = await self.conn.execute(
            """INSERT INTO moments (sender_id, kind, file_id, text, created_at)
               VALUES (?,?,?,?,?)""",
            (sender_id, kind, file_id, text,
             datetime.now().isoformat(timespec="seconds")))
        await self.conn.commit()
        return int(cur.lastrowid)

    async def list_moments(self, limit: int = 10, offset: int = 0) -> list[dict]:
        cur = await self.conn.execute(
            "SELECT * FROM moments ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            (limit, offset))
        return [dict(r) for r in await cur.fetchall()]

    async def count_moments(self) -> int:
        cur = await self.conn.execute("SELECT COUNT(*) FROM moments")
        return int((await cur.fetchone())[0])

    async def moment_counts_by_sender(self) -> dict[int, int]:
        cur = await self.conn.execute(
            "SELECT sender_id, COUNT(*) FROM moments GROUP BY sender_id")
        return {r[0]: r[1] for r in await cur.fetchall()}

    async def get_moment(self, moment_id: int) -> Optional[dict]:
        cur = await self.conn.execute("SELECT * FROM moments WHERE id=?", (moment_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    # ── چت رله‌ای ────────────────────────────────────────
    @staticmethod
    def _pair(x: int, y: int) -> tuple[int, int]:
        return (x, y) if x < y else (y, x)

    async def touch_chat(self, a: int, b: int) -> None:
        key = self._pair(a, b)
        now = datetime.now().isoformat(timespec="seconds")
        await self.conn.execute(
            """INSERT INTO chats (a_id, b_id, created_at, last_at) VALUES (?,?,?,?)
               ON CONFLICT(a_id, b_id) DO UPDATE SET last_at=excluded.last_at""",
            (key[0], key[1], now, now))
        await self.conn.commit()

    async def list_chats(self, uid: int) -> list[dict]:
        """فهرست گفتگوهای یک کاربر، تازه‌ترین اول."""
        cur = await self.conn.execute(
            """SELECT * FROM chats WHERE a_id=? OR b_id=?
               ORDER BY last_at DESC""", (uid, uid))
        out = []
        for r in await cur.fetchall():
            row = dict(r)
            row["peer"] = row["b_id"] if row["a_id"] == uid else row["a_id"]
            out.append(row)
        return out

    async def log_chat(self, sender: int, receiver: int, kind: str,
                       text: Optional[str] = None) -> None:
        await self.conn.execute(
            """INSERT INTO chat_messages (sender_id, receiver_id, kind, text, created_at)
               VALUES (?,?,?,?,?)""",
            (sender, receiver, kind, text,
             datetime.now().isoformat(timespec="seconds")))
        await self.conn.commit()

    async def count_chat(self, x: int, y: int) -> int:
        cur = await self.conn.execute(
            """SELECT COUNT(*) FROM chat_messages
               WHERE (sender_id=? AND receiver_id=?) OR (sender_id=? AND receiver_id=?)""",
            (x, y, y, x))
        return int((await cur.fetchone())[0])

    # ── تبریک تولد ───────────────────────────────────────
    async def has_birthday_greeting(self, uid: int, jyear: int) -> bool:
        cur = await self.conn.execute(
            "SELECT 1 FROM birthday_greetings WHERE user_id=? AND jyear=?",
            (uid, jyear))
        return await cur.fetchone() is not None

    async def mark_birthday_greeting(self, uid: int, jyear: int) -> None:
        await self.conn.execute(
            """INSERT OR IGNORE INTO birthday_greetings (user_id, jyear, sent_at)
               VALUES (?,?,?)""",
            (uid, jyear, datetime.now().isoformat(timespec="seconds")))
        await self.conn.commit()


# نمونه سراسری که هندلرها استفاده می‌کنند
db = Database()
