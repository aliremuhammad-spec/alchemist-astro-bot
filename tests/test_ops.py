"""Money paths, the daily dispatch and restart-safe jobs, against a real PostgreSQL.

Run with TEST_DATABASE_URL pointing at a throwaway database (it is wiped), e.g.
  TEST_DATABASE_URL=postgresql://postgres@localhost:5433/astro_test?host=/tmp pytest tests/test_ops.py
Skipped when it isn't set."""
from __future__ import annotations

import asyncio
import os
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

DSN = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")


def run(coro):
    return asyncio.run(coro)


class FakeBot:
    """Records sends; `fail` maps chat id -> exception to raise (once per entry in the list)."""
    def __init__(self, fail: dict | None = None):
        self.sent: list[tuple[int, str, object]] = []
        self.fail = {k: list(v) for k, v in (fail or {}).items()}

    async def send_message(self, chat_id, text, reply_markup=None, parse_mode="default", **kw):
        errs = self.fail.get(chat_id)
        if errs:
            raise errs.pop(0)
        self.sent.append((chat_id, text, parse_mode))
        return SimpleNamespace(message_id=len(self.sent))

    async def copy_message(self, chat_id, from_chat, message_id):
        return await self.send_message(chat_id, f"copy:{message_id}")

    async def edit_user_star_subscription(self, **kw):
        raise RuntimeError("no renewal")


def bad(msg):
    return TelegramBadRequest(method=SimpleNamespace(__api_method__="sendMessage"), message=msg)


def forbidden():
    return TelegramForbiddenError(method=SimpleNamespace(__api_method__="sendMessage"), message="bot was blocked by the user")


async def fresh_db():
    from app import db
    import asyncpg
    c = await asyncpg.connect(DSN)
    await c.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    await c.close()
    db._pool = None          # a pool from an earlier test's (closed) event loop can't be reused
    await db.init(DSN)
    return db


async def add_user(db, uid, lang="ar"):
    await db.pool().execute("INSERT INTO users(id,first_name,lang) VALUES($1,'u',$2) ON CONFLICT DO NOTHING", uid, lang)


# ───────────── sending: who gets unsubscribed ─────────────

def test_send_classification():
    from app import tg

    async def go():
        b = FakeBot({1: [bad("Bad Request: can't parse entities: unclosed start tag")],
                     2: [bad("Bad Request: chat not found")],
                     3: [bad("Bad Request: message is too long")],
                     4: [forbidden()]})
        assert await tg.send(b, 1, "<b>hi") is True            # resent as plain text
        assert b.sent[-1] == (1, "hi", None)
        assert await tg.send(b, 2, "x") is False               # really gone
        assert await tg.send(b, 3, "x") is None                # our fault / transient: never unsubscribe
        assert await tg.send(b, 4, "x") is False
    run(go())


# ───────────── daily dispatch: at most once, retried on transient errors ─────────────

def _daily_setup(db, uids):
    async def go():
        for u in uids:
            await add_user(db, u)
            await db.pool().execute(
                "INSERT INTO daily_prefs(user_id,subscribed,send_time,tz,sign) VALUES($1,TRUE,'00:00','UTC',0)", u)
        day = datetime.now(timezone.utc).date()
        await db.pool().execute("""INSERT INTO content_daily(day,data) VALUES($1,'{"x":1}'::jsonb)""", day)
        return day
    return go()


def test_daily_dispatch_never_twice(monkeypatch):
    async def go():
        db = await fresh_db()
        from app import scheduler
        day = await _daily_setup(db, [101, 102, 103])
        monkeypatch.setattr(scheduler, "user_messages", lambda *a, **k: ["hello"])

        async def content(d, lang="ar"):
            return {"ok": True}
        monkeypatch.setattr(scheduler, "_content", content)
        b = FakeBot({102: [bad("Bad Request: message is too long")]})   # transient for 102 once
        await scheduler._reload()
        await scheduler.dispatch_users(b)
        assert sorted(c for c, *_ in b.sent) == [101, 103]
        # a "restart" (fresh schedule from the DB) and a second instance must not resend 101/103
        await scheduler._reload()
        await scheduler.dispatch_users(b)
        await scheduler._reload()
        await scheduler.dispatch_users(b)
        assert sorted(c for c, *_ in b.sent) == [101, 102, 103]
        assert await db.pool().fetchval("SELECT count(*) FROM daily_prefs WHERE last_sent=$1", day) == 3
        assert not await db.pool().fetchval("SELECT bool_or(blocked) FROM users")
        await db.close()
    run(go())


def test_daily_blocked_user_marked():
    async def go():
        db = await fresh_db()
        from app import scheduler
        await _daily_setup(db, [201])
        scheduler._content_cache.clear()
        orig = scheduler.user_messages
        scheduler.user_messages = lambda *a, **k: ["hi"]
        try:
            await scheduler._reload()
            await scheduler.dispatch_users(FakeBot({201: [forbidden()]}))
        finally:
            scheduler.user_messages = orig
        assert await db.pool().fetchval("SELECT blocked FROM users WHERE id=201")
        await db.close()
    run(go())


# ───────────── payments ─────────────

def _sp(charge, payload, amount=100, recurring=None):
    return SimpleNamespace(telegram_payment_charge_id=charge, invoice_payload=payload, total_amount=amount,
                           is_recurring=recurring, is_first_recurring=recurring, subscription_expiration_date=None)


def test_duplicate_payment_updates_are_idempotent():
    async def go():
        db = await fresh_db()
        from app import monetize
        await add_user(db, 301)
        sp = _sp("ch-1", "sub:301", recurring=True)
        await monetize.record_payment(301, sp)
        await monetize.record_payment(301, sp)
        assert await db.pool().fetchval("SELECT count(*) FROM subscriptions WHERE charge_id='ch-1'") == 1
        rp = _sp("ch-2", "natrep:301")
        await monetize.record_report_payment(301, rp)
        await monetize.record_report_payment(301, rp)
        assert await db.pool().fetchval("SELECT report_credits FROM users WHERE id=301") == 1
        await db.close()
    run(go())


def test_refund_pulls_stacked_periods_back():
    async def go():
        db = await fresh_db()
        from app import monetize
        await add_user(db, 401)
        b = FakeBot()
        await monetize.record_plan_payment(b, 401, _sp("m6", "plan:m6:401", 1600))
        await monetize.record_plan_payment(b, 401, _sp("y1", "plan:y1:401", 2400))
        end = await db.pool().fetchval("SELECT max(ends_at) FROM subscriptions WHERE user_id=401")
        assert abs((end - datetime.now(timezone.utc)).days - 545) <= 1
        async with db.pool().acquire() as c:
            await monetize.revoke_period(c, 401, "m6")
        end = await db.pool().fetchval("SELECT max(ends_at) FROM subscriptions WHERE user_id=401")
        assert abs((end - datetime.now(timezone.utc)).days - 365) <= 1      # only the year is left
        start = await db.pool().fetchval("SELECT starts_at FROM subscriptions WHERE charge_id='y1'")
        assert start <= datetime.now(timezone.utc) + timedelta(minutes=1)    # and it starts now
        await db.close()
    run(go())


def test_refund_claim_is_single(monkeypatch):
    async def go():
        db = await fresh_db()
        from app.bot import handlers
        await add_user(db, 501)
        pid = await db.pool().fetchval(
            "INSERT INTO payments(user_id,stars,charge_id,payload) VALUES(501,50,'r1','natrep:501') RETURNING id")
        await db.pool().execute("UPDATE users SET report_credits=1 WHERE id=501")
        calls = []

        class B(FakeBot):
            async def refund_star_payment(self, **kw):
                calls.append(kw)
        b = B()
        r1, r2 = await asyncio.gather(handlers.do_refund(b, pid), handlers.do_refund(b, pid))
        assert len(calls) == 1
        assert "من قبل" in (r1 + r2)
        assert await db.pool().fetchval("SELECT report_credits FROM users WHERE id=501") == 0
        await db.close()
    run(go())


# ───────────── restart-safe jobs ─────────────

def test_job_resumes_without_duplicates():
    async def go():
        db = await fresh_db()
        from app import jobs
        for u in range(601, 646):
            await add_user(db, u)
        jid = await db.pool().fetchval(
            """INSERT INTO jobs(kind,payload,cursor_id,ok) VALUES('broadcast_text','{"text":"hi"}'::jsonb,620,20)
               RETURNING id""")                      # as if the first 20 were sent before a restart
        b = FakeBot()
        await jobs._run(b, jid)
        ids = [c for c, *_ in b.sent]
        assert ids == list(range(621, 646))
        row = await db.pool().fetchrow("SELECT status, ok FROM jobs WHERE id=$1", jid)
        assert row["status"] == "done" and row["ok"] == 45
        await jobs._run(b, jid)                      # finished jobs never run again
        assert len(b.sent) == 25
        await db.close()
    run(go())


def test_job_segment_and_lease():
    async def go():
        db = await fresh_db()
        from app import jobs
        for u in (701, 702, 703):
            await add_user(db, u)
        jid = await db.pool().fetchval(
            """INSERT INTO jobs(kind,payload,locked_until) VALUES('broadcast_text','{"text":"x","ids":[701,703]}'::jsonb,
               now() + interval '1 minute') RETURNING id""")
        b = FakeBot()
        await jobs._run(b, jid)                      # another instance holds the lease
        assert b.sent == []
        await db.pool().execute("UPDATE jobs SET locked_until=NULL WHERE id=$1", jid)
        await jobs._run(b, jid)
        assert [c for c, *_ in b.sent] == [701, 703]
        await db.close()
    run(go())


# ───────────── housekeeping ─────────────

def test_events_roll_up_keeps_totals():
    async def go():
        db = await fresh_db()
        await db.pool().execute(
            "INSERT INTO events(name,created_at) SELECT 'chart', now() - interval '200 days' FROM generate_series(1,7)")
        await db.event(None, "chart")
        assert await db.event_total("chart") == 8
        assert await db.roll_up_events(90) == 7
        assert await db.event_total("chart") == 8
        assert await db.pool().fetchval("SELECT count(*) FROM events") == 1
        await db.close()
    run(go())


def test_schema_applies_twice():
    async def go():
        db = await fresh_db()
        await db.close()
        await db.init(DSN)          # every boot re-runs schema.sql
        await db.close()
    run(go())


def test_content_hash_only_after_store(monkeypatch):
    async def go():
        from app import content
        content._last_hash.clear()
        calls = {"n": 0}

        async def flaky(url, only_if_changed=False, lang="ar"):
            text = "same file"
            if only_if_changed and content._unchanged(url, text):
                return 0
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("db asleep")
            return 1
        monkeypatch.setattr(content, "fetch_daily", flaky)
        with pytest.raises(RuntimeError):
            await content.fetch_feed("daily", "ar", "u", only_if_changed=True)
        assert await content.fetch_feed("daily", "ar", "u", only_if_changed=True) == 1   # retried
        assert await content.fetch_feed("daily", "ar", "u", only_if_changed=True) == 0   # now seen
    run(go())


def test_backup_leaves_out_the_erase_salt():
    async def go():
        import gzip
        import json
        db = await fresh_db()
        from app import backup, privacy
        privacy._salt = None
        await privacy.id_hash(1)                    # creates the salt
        raw, _ = await backup.dump()
        keys = [k["key"] for k in json.loads(gzip.decompress(raw))["tables"]["kv"]]
        assert "erase_salt" not in keys
        await db.close()
    run(go())
