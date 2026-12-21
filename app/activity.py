"""Per-user activity for the admin dashboard: how often and roughly how long each person uses the bot,
and whether they open the app from their daily horoscope message.

Kept cheap on purpose (Neon free plan): nothing is written per request. Each bot update or Mini App
call only updates an in-memory session (start, last seen, action counts). A session ends after
SESSION_GAP of silence; finished sessions are added up per user per day and written in one batch at
most every FLUSH_EVERY, and only while someone is using the bot (so the database is awake anyway),
plus once on shutdown.

Time is an estimate: a session lasts from its first to its last action, plus one minute for reading the
last screen. Telegram doesn't say how long someone looks at a message, or whether they read the daily
horoscope at all; an "open" is counted only when they tap «Open the app» under that message."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import date, datetime, timedelta, timezone

from . import db

log = logging.getLogger("activity")

SESSION_GAP = 30 * 60          # silence that ends a session
READ_PAD = 60                  # the last screen is read for about a minute
MAX_SESSION = 3 * 3600         # one session never counts for more than this
FLUSH_EVERY = 10 * 60
KEEP_DAYS = 180                # promised in docs/PRIVACY.md

# uid -> [start, last, app actions, bot actions]
_open: dict[int, list] = {}
# (uid, day) -> [sessions, seconds, app actions, bot actions]
_done: dict[tuple[int, date], list[int]] = {}
_last_flush = time.monotonic()
_flushing = False


def _close(uid: int, s: list) -> None:
    secs = int(min(MAX_SESSION, max(0.0, s[1] - s[0]) + READ_PAD))
    day = datetime.fromtimestamp(s[0], timezone.utc).date()
    acc = _done.setdefault((uid, day), [0, 0, 0, 0])
    acc[0] += 1
    acc[1] += secs
    acc[2] += s[2]
    acc[3] += s[3]


def touch(uid: int | None, via: str, now: float | None = None) -> None:
    """Record one action. via: 'app' (Mini App call) or 'bot' (message, button, inline query)."""
    if not uid:
        return
    now = time.time() if now is None else now
    s = _open.get(uid)
    if s and now - s[1] > SESSION_GAP:
        _close(uid, s)
        s = None
    if s is None:
        s = _open[uid] = [now, now, 0, 0]
    s[1] = now
    s[2 if via == "app" else 3] += 1


def _collect(final: bool, now: float) -> list[tuple]:
    for uid, s in list(_open.items()):
        if final or now - s[1] > SESSION_GAP:
            _close(uid, s)
            del _open[uid]
    rows = [(uid, day, *v) for (uid, day), v in _done.items()]
    _done.clear()
    return rows


async def flush(final: bool = False) -> int:
    """Write finished sessions. final=True (shutdown) also closes the ones still open."""
    global _last_flush, _flushing
    _last_flush = time.monotonic()
    rows = _collect(final, time.time())
    if not rows:
        return 0
    cols = list(zip(*rows))
    try:
        await db.pool().execute(
            """INSERT INTO user_days(user_id, day, sessions, seconds, app_actions, bot_actions)
               SELECT r.u, r.d, r.s, r.sec, r.a, r.b
               FROM unnest($1::bigint[], $2::date[], $3::int[], $4::int[], $5::int[], $6::int[])
                    AS r(u, d, s, sec, a, b)
               JOIN users ON users.id = r.u
               ON CONFLICT (user_id, day) DO UPDATE SET
                 sessions = user_days.sessions + EXCLUDED.sessions,
                 seconds = user_days.seconds + EXCLUDED.seconds,
                 app_actions = user_days.app_actions + EXCLUDED.app_actions,
                 bot_actions = user_days.bot_actions + EXCLUDED.bot_actions""",
            *[list(c) for c in cols])
    except Exception:
        log.exception("activity flush failed; %d rows put back", len(rows))
        for uid, day, *v in rows:                # try again next time instead of losing them
            acc = _done.setdefault((uid, day), [0, 0, 0, 0])
            for i in range(4):
                acc[i] += v[i]
        return 0
    return len(rows)


def maybe_flush() -> None:
    """Called while someone is active: writes at most every FLUSH_EVERY, in the background."""
    global _flushing
    if _flushing or time.monotonic() - _last_flush < FLUSH_EVERY:
        return
    _flushing = True

    async def run():
        global _flushing
        try:
            await flush()
        finally:
            _flushing = False
    try:
        asyncio.get_running_loop().create_task(run())
    except RuntimeError:
        _flushing = False


async def bot_middleware(handler, event, data):
    """aiogram update middleware: every message, button tap or inline query from a person counts."""
    u = data.get("event_from_user")
    if u is not None and not getattr(u, "is_bot", False) and (
            getattr(event, "message", None) or getattr(event, "callback_query", None)
            or getattr(event, "inline_query", None) or getattr(event, "chosen_inline_result", None)):
        touch(u.id, "bot")
        maybe_flush()
    return await handler(event, data)


# ───────────── the daily horoscope ─────────────

async def daily_sent(uids: list[int], day: date) -> None:
    """The daily horoscope reached these users today (one query per dispatch chunk)."""
    if not uids:
        return
    await db.pool().execute(
        """INSERT INTO user_days(user_id, day, daily_sent)
           SELECT u, $2, TRUE FROM unnest($1::bigint[]) u JOIN users ON users.id = u
           ON CONFLICT (user_id, day) DO UPDATE SET daily_sent = TRUE""", uids, day)


def parse_day(raw: str | None) -> date | None:
    """The day carried by the «Open the app» button of a daily message, if it is recent."""
    try:
        d = date.fromisoformat((raw or "")[:10])
    except ValueError:
        return None
    today = datetime.now(timezone.utc).date()
    return d if today - timedelta(days=7) <= d <= today + timedelta(days=1) else None


async def daily_opened(uid: int, day: date) -> None:
    await db.pool().execute(
        """INSERT INTO user_days(user_id, day, daily_opens) VALUES($1, $2, 1)
           ON CONFLICT (user_id, day) DO UPDATE SET daily_opens = user_days.daily_opens + 1""", uid, day)


async def prune() -> None:
    await db.pool().execute("DELETE FROM user_days WHERE day < current_date - $1::int", KEEP_DAYS)


def reset() -> None:
    """Tests only."""
    global _last_flush, _flushing
    _open.clear()
    _done.clear()
    _last_flush = time.monotonic()
    _flushing = False
