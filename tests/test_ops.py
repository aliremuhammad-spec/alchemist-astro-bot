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


# ───────────── «شوف توافقك مع حدا» ─────────────

def test_match_scoring_by_kind():
    from app import match
    analysis = {"overall": 70, "dimensions": [{"key": "attraction", "score": 90}, {"key": "communication", "score": 40},
                                              {"key": "values", "score": 60}, {"key": "stability", "score": 50},
                                              {"key": "friction", "score": 80}]}
    love, bars = match.score_from("love", analysis, None)
    work, _ = match.score_from("work", analysis, None)
    assert love > work                      # strong attraction matters more for romance
    assert [b["key"] for b in bars][-1] == "harmony" and bars[-1]["value"] == 20
    assert match.score_from("friend", None, 20)[0] == 98   # fallback: synastry score out of 20, capped
    assert match.headline("work", 90, "ar")


def test_match_card_renders():
    from app import match
    svg = match.card_svg(("سارة", "<أحمد>"), "love", 81, [{"key": "attraction", "value": 70}, {"key": "harmony", "value": 40}], "ar")
    assert "&lt;أحمد&gt;" in svg and "81%" in svg
    png = match.card_png(("سارة", "أحمد"), "friend", 64, [], "en")
    assert png is None or png[:4] == b"\x89PNG"


class MatchBot(FakeBot):
    def __init__(self):
        super().__init__()
        self.photos = []
        self.invoices = []

    async def send_photo(self, chat_id, photo, caption=None, reply_markup=None, **kw):
        self.photos.append((chat_id, caption))

    async def create_invoice_link(self, **kw):
        self.invoices.append(kw)
        return "https://t.me/$invoice"


async def _profile(db, uid, name="x"):
    return await db.pool().fetchval(
        """INSERT INTO profiles(user_id,name,birth_date,birth_time,tz,lat,lng,city,country)
           VALUES($1,$2,'1995-05-15','14:30','Asia/Damascus',33.51,36.29,'Damascus','SY') RETURNING id""", uid, name)


def test_match_invite_accept_and_report(monkeypatch):
    async def go():
        db = await fresh_db()
        from app import match
        for u in (801, 802, 803):
            await add_user(db, u)
        pa, pb = await _profile(db, 801), await _profile(db, 802)
        token = await match.create_invite(801, pa, "work")
        with pytest.raises(PermissionError):
            await match.create_invite(802, pa, "work")          # someone else's chart
        b = MatchBot()
        with pytest.raises(PermissionError):
            await match.accept(b, token, 801, "u", pa)          # can't match with yourself
        r = await match.accept(b, token, 802, "Ali", pb)
        assert 3 <= r["score"] <= 98 and r["kind"] == "work"
        assert sorted(c for c, _ in b.photos) == [801, 802] or sorted(c for c, *_ in b.sent) == [801, 802]
        again = await match.accept(b, token, 802, "Ali", pb)     # opening it twice gives the same result
        assert again["id"] == r["id"]
        # report: nobody is Premium -> invoice for the requester
        out = await match.request_report(b, r["id"], 802)
        assert out["status"] == "invoice" and b.invoices[-1]["payload"] == f"mrep:{r['id']}:802"
        with pytest.raises(LookupError):
            await match.request_report(b, r["id"], 803)          # not part of this match
        # Premium on one side -> free for both, counted on that member
        await db.pool().execute("INSERT INTO subscriptions(user_id,source,ends_at) VALUES(801,'manual',now()+interval '9 days')")
        queued = []

        async def fake_queue(bot, row, paid_with, payer):
            queued.append((paid_with, payer))
        monkeypatch.setattr(match, "queue_report", fake_queue)
        out = await match.request_report(b, r["id"], 802)
        assert out["status"] == "queued" and queued == [("premium", 801)]
        await db.close()
    run(go())


def test_match_decline_tells_inviter_once():
    async def go():
        db = await fresh_db()
        from app import match
        await add_user(db, 901)
        await add_user(db, 902)
        token = await match.create_invite(901, await _profile(db, 901), "friend")
        b = MatchBot()
        assert await match.decline(b, token, 902, "Sam")
        assert await match.decline(b, token, 902, "Sam")
        assert [c for c, *_ in b.sent] == [901]
        await db.close()
    run(go())


# ───────────── paid readings ─────────────

def test_readings_flow(monkeypatch):
    async def go():
        db = await fresh_db()
        from app import readings
        from app.bot import readings_bot as rb
        for u in (8449364055, 1101, 1102, 1103):
            await add_user(db, u)
        await readings.seed_house()
        house = await readings.by_user(8449364055)
        assert house["status"] == "active" and house["is_house"]
        lst = await readings.listing("ar")
        assert lst and lst[0]["services"][0]["stars"] == readings.to_stars(100, 77) == 7700
        assert await readings.listing("ru") == []                       # filtered by language
        # a partner: edits wait for approval
        await readings.ensure(1101, commission=25)
        card = {"name": "Lina", "languages": ["en", "ru"], "response_hours": 48, "delivery": ["voice"]}
        svc = [{"title": "Natal", "description": "full", "price_usd": 40, "delivery": "voice"}]
        assert await readings.save_draft(1101, card, svc, is_admin=False) == "pending"
        assert await readings.listing("en") == []                       # not live before approval
        r = await readings.by_user(1101)
        assert "Lina" in readings.diff_text(r)
        assert await readings.approve(r["id"])
        assert [x["card"]["name"] for x in await readings.listing("en")] == ["Lina"]
        with pytest.raises(ValueError):
            readings.clean_services([{"title": "x", "price_usd": 1}])  # under the minimum
        # booking, capacity cap and payment
        pid = await _profile(db, 1102)
        await db.pool().execute("UPDATE readers SET max_open=1 WHERE id=$1", r["id"])
        sid = (await readings.listing("en"))[0]["services"][0]["id"]
        o = await readings.create_order(1102, r["id"], sid, pid, "love?", "en")
        assert o["stars"] == readings.to_stars(40, 77) and o["commission_pct"] == 25
        assert await readings.can_pay(o["id"], 1102, o["stars"])
        assert not await readings.can_pay(o["id"], 1103, o["stars"])   # someone else
        sp = SimpleNamespace(total_amount=o["stars"], telegram_payment_charge_id="rd-1", invoice_payload=f"rd:{o['id']}:1102")
        paid = await readings.mark_paid(o["id"], 1102, sp)
        assert paid["status"] == "paid" and paid["due_at"]
        assert await readings.mark_paid(o["id"], 1102, sp) is None    # duplicate update
        pid3 = await _profile(db, 1103)
        with pytest.raises(OverflowError):                               # cap reached: booking paused
            await readings.create_order(1103, r["id"], sid, pid3, "", "en")
        # delivery: first readings go to review, then to the user with an archive copy
        b = MatchBot()
        b.copies = []

        async def copy_message(chat, frm, mid):
            b.copies.append((chat, frm, mid))
        b.copy_message = copy_message
        await readings.add_part(o["id"], "text", "hello", None, 1101, 77)
        assert await readings.needs_review(await readings.order(o["id"]))
        await readings.set_status(o["id"], "review", ("paid",))
        await rb.deliver(b, o["id"])
        assert (await readings.order(o["id"]))["status"] == "delivered"
        assert (1102, 1101, 77) in b.copies
        assert (await readings.by_user(1101))["review_left"] == 2
        led = await readings.ledger(r["id"])
        assert led["held"] == o["stars"] * 75 // 100 and led["due"] == 0
        await db.pool().execute("UPDATE reading_orders SET created_at=now()-interval '22 days' WHERE id=$1", o["id"])
        assert (await readings.ledger(r["id"]))["due"] == o["stars"] * 75 // 100
        assert await readings.mark_payout(r["id"]) == 1
        await db.close()
    run(go())


def test_readings_overdue_refund():
    async def go():
        db = await fresh_db()
        from app import readings
        from app.bot import readings_bot as rb
        for u in (8449364055, 1201):
            await add_user(db, u)
        await readings.seed_house()
        house = await readings.by_user(8449364055)
        o = await readings.create_order(1201, house["id"], "natal", await _profile(db, 1201), "", "ar")
        sp = SimpleNamespace(total_amount=o["stars"], telegram_payment_charge_id="rd-2", invoice_payload=f"rd:{o['id']}:1201")
        await readings.mark_paid(o["id"], 1201, sp)
        await db.pool().execute("UPDATE reading_orders SET due_at=now()-interval '1 hour' WHERE id=$1", o["id"])
        refunds = []

        class B(MatchBot):
            async def refund_star_payment(self, **kw):
                refunds.append(kw)
        await rb.refund_overdue(B())
        assert refunds == [{"user_id": 1201, "telegram_payment_charge_id": "rd-2"}]
        assert (await readings.order(o["id"]))["status"] == "refunded"
        await db.close()
    run(go())
