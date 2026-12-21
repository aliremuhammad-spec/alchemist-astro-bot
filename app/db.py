from __future__ import annotations

from pathlib import Path

import asyncpg

from .config import settings

_pool: asyncpg.Pool | None = None


async def init(dsn: str | None = None) -> asyncpg.Pool:
    global _pool
    # No permanent connection: idle ones close after 60 s so Neon's compute can scale to zero
    # (free plan = 100 CU-hours a month; an always-open connection can keep it awake all day).
    _pool = await asyncpg.create_pool(dsn or settings.database_url, min_size=0, max_size=5,
                                      max_inactive_connection_lifetime=60,
                                      command_timeout=30,
                                      statement_cache_size=0)  # Neon pooler (PgBouncer) safe
    async with _pool.acquire() as c:
        await c.execute((Path(__file__).parent / "schema.sql").read_text())
    return _pool


def pool() -> asyncpg.Pool:
    assert _pool is not None, "db not initialised"
    return _pool


async def close() -> None:
    if _pool:
        await _pool.close()


async def upsert_user(uid: int, first_name: str | None, username: str | None, lang: str | None,
                      start_param: str | None = None) -> asyncpg.Record:
    from .langs import from_telegram
    lang = from_telegram(lang)
    return await pool().fetchrow(
        """INSERT INTO users (id, first_name, username, lang, start_param, onboard_pending)
           VALUES ($1,$2,$3,$4,$5,TRUE)
           ON CONFLICT (id) DO UPDATE SET first_name=EXCLUDED.first_name, username=EXCLUDED.username,
             last_seen=now(), blocked=FALSE
           RETURNING *""", uid, first_name, username, lang, start_param)


async def kv_get(key: str, default: str = "") -> str:
    v = await pool().fetchval("SELECT value FROM kv WHERE key=$1", key)
    return v if v is not None else default


async def kv_set(key: str, value: str) -> None:
    await pool().execute("INSERT INTO kv(key,value) VALUES($1,$2) ON CONFLICT(key) DO UPDATE SET value=$2",
                         key, value)


async def event_total(name: str) -> int:
    """All-time count: raw recent events plus the daily roll-up of older ones."""
    return await pool().fetchval(
        """SELECT (SELECT count(*) FROM events WHERE name=$1)
                + (SELECT coalesce(sum(n),0) FROM events_daily WHERE name=$1)""", name)


async def roll_up_events(keep_days: int = 90) -> int:
    """Fold events older than keep_days into events_daily and delete them (keeps the table small)."""
    async with pool().acquire() as c, c.transaction():
        await c.execute(
            """INSERT INTO events_daily(day,name,n)
               SELECT created_at::date, name, count(*) FROM events
               WHERE created_at < now() - make_interval(days => $1) GROUP BY 1,2
               ON CONFLICT (day,name) DO UPDATE SET n = events_daily.n + EXCLUDED.n""", keep_days)
        r = await c.execute("DELETE FROM events WHERE created_at < now() - make_interval(days => $1)", keep_days)
        # «خارطتي» change log: only the last 30 days matter (app/mainchart.py)
        await c.execute("DELETE FROM main_changes WHERE at < now() - interval '60 days'")
        # relocated-chart log: only the last 30 days matter (app/places.py)
        await c.execute("DELETE FROM relocations WHERE at < now() - interval '60 days'")
        await c.execute("DELETE FROM transit_reports WHERE week_start < now() - interval '60 days'")
    return int(r.split()[-1])


async def event(uid: int | None, name: str, meta: str | None = None) -> None:
    await pool().execute("INSERT INTO events(user_id,name,meta) VALUES($1,$2,$3)", uid, name, meta)


async def is_premium(uid: int) -> bool:
    return bool(await pool().fetchval(
        "SELECT 1 FROM subscriptions WHERE user_id=$1 AND ends_at > now() LIMIT 1", uid))
