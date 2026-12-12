"""«خارطتي» (My chart): which of a user's charts the personal features follow.

It can change at most LIMIT times per WINDOW_DAYS, so a member can't keep pointing "My chart" at other
people's charts to read their personal features (astrocartography, best cities, transits…).

What counts as a change: every switch while the user has (or had, in the last WINDOW_DAYS) a "My chart",
including the automatic hand-over when "My chart" is deleted. The very first "My chart" is free.
Admins are never limited. Rows older than PRUNE_DAYS are deleted by the daily roll-up (app/db.py)."""
from __future__ import annotations

from datetime import timedelta

from . import db
from .config import settings

LIMIT = 2
WINDOW_DAYS = 30
PRUNE_DAYS = 60


class MainLimit(Exception):
    """No change left in the window; next_at is when the next one frees up."""

    def __init__(self, next_at):
        super().__init__("main_limit")
        self.next_at = next_at


async def quota(uid: int, conn=None) -> dict:
    c = conn or db.pool()
    rows = await c.fetch(
        """SELECT at FROM main_changes WHERE user_id=$1 AND counted
           AND at > now() - make_interval(days => $2) ORDER BY at""", uid, WINDOW_DAYS)
    used = len(rows)
    left = max(0, LIMIT - used)
    next_at = rows[used - LIMIT]["at"] + timedelta(days=WINDOW_DAYS) if left == 0 else None
    return {"limit": LIMIT, "window_days": WINDOW_DAYS, "left": left,
            "next_at": next_at.isoformat() if next_at else None, "exempt": uid in settings.admin_ids}


async def change(uid: int, pid: int, *, count_always: bool = False):
    """Make profile pid "My chart". Returns its birth date, or None if it already was "My chart".
    Raises LookupError if the profile isn't the user's, MainLimit if no change is left."""
    async with db.pool().acquire() as c, c.transaction():
        await c.execute("SELECT pg_advisory_xact_lock(7102, $1::int)", uid % 2_000_000_000)  # one change at a time
        if not await c.fetchval("SELECT 1 FROM profiles WHERE id=$1 AND user_id=$2", pid, uid):
            raise LookupError("profile")
        cur = await c.fetchval("SELECT id FROM profiles WHERE user_id=$1 AND is_main", uid)
        if cur == pid:
            return None
        counted = count_always or cur is not None or bool(await c.fetchval(
            """SELECT 1 FROM main_changes WHERE user_id=$1 AND at > now() - make_interval(days => $2)
               LIMIT 1""", uid, WINDOW_DAYS))
        if counted and uid not in settings.admin_ids:
            q = await quota(uid, c)
            if q["left"] <= 0:
                raise MainLimit(q["next_at"])
        await c.execute("UPDATE profiles SET is_main=FALSE WHERE user_id=$1 AND is_main AND id<>$2", uid, pid)
        bd = await c.fetchval("UPDATE profiles SET is_main=TRUE WHERE id=$1 AND user_id=$2 RETURNING birth_date",
                              pid, uid)
        await c.execute("INSERT INTO main_changes(user_id, profile_id, counted) VALUES($1,$2,$3)", uid, pid, counted)
    return bd
