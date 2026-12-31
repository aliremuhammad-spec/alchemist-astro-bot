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


def test_donation_recorded_once_and_refund_keeps_premium():
    async def go():
        db = await fresh_db()
        from app import donate
        from app.bot import handlers
        await add_user(db, 701)
        sp = _sp("dn-1", "donate:701", 250)
        assert await donate.record(701, sp) is True
        assert await donate.record(701, sp) is False
        tot = await donate.totals()
        assert (tot["n"], tot["people"], tot["stars"]) == (1, 1, 250)
        await db.pool().execute("UPDATE users SET report_credits=2 WHERE id=701")
        pid = await db.pool().fetchval("SELECT id FROM payments WHERE charge_id='dn-1'")
        calls = []

        class B(FakeBot):
            async def refund_star_payment(self, **kw):
                calls.append(kw)
        await handlers.do_refund(B(), pid)
        assert len(calls) == 1
        assert await db.pool().fetchval("SELECT report_credits FROM users WHERE id=701") == 2
        assert (await donate.totals())["n"] == 0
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
        from app import privacy
        await privacy.erase(902)                       # deleting their data removes the decline record
        assert not await db.kv_get(f"match_no:{token}:902")
        await db.close()
    run(go())


# ───────────── «احجز قراءة شخصية معنا» ─────────────

def test_booking_chat_relay():
    async def go():
        db = await fresh_db()
        from dataclasses import replace

        from app.bot import booking
        booking.settings = replace(booking.settings, admin_ids={8449364055})
        booking._open.clear(); booking._acked.clear()
        for u in (8449364055, 1301):
            await add_user(db, u)
        await db.pool().execute("INSERT INTO profiles(user_id,name,birth_date,birth_time,lat,lng,tz,city,country,is_main) "
                                "VALUES(1301,'Sam','1996-03-14','09:20',33.5,36.3,'Asia/Damascus','Damascus','SY',TRUE)")
        b = MatchBot()
        b.copies = []

        async def copy_message(chat, frm, mid):
            b.copies.append((chat, frm, mid))
            return SimpleNamespace(message_id=500 + len(b.copies))
        b.copy_message = copy_message
        user = SimpleNamespace(id=1301, full_name="Sam", username=None, language_code="ar", first_name="Sam")
        answers = []

        async def answer(text, **kw):
            answers.append(text)
        m = SimpleNamespace(from_user=user, bot=b, answer=answer, chat=SimpleNamespace(id=1301, type="private"))
        await booking.open_chat(m, "ar", "book_natal")
        assert "قراءة الخارطة الولادية" in answers[0]
        assert booking._is_open(1301)
        msg = SimpleNamespace(from_user=user, chat=SimpleNamespace(id=1301, type="private"), message_id=9,
                              text="hi", answer=answer)
        assert booking._user_filter(msg)
        await booking.from_user(msg, b)
        assert (8449364055, 1301, 9) in b.copies
        assert "وصلت رسالتك" in answers[-1] and len(answers) == 2                # told once that it arrived
        await booking.from_user(msg, b); assert len(answers) == 2
        # an answer after four days still reaches us (it used to go nowhere after 72 hours), and is acknowledged again
        from datetime import datetime, timedelta, timezone
        booking._open[1301] = datetime.now(timezone.utc) - timedelta(days=4)
        assert booking._user_filter(msg); await booking.from_user(msg, b); assert len(answers) == 3
        booking._open[1301] = datetime.now(timezone.utc) - timedelta(days=31); assert not booking._user_filter(msg)
        booking._open[1301] = datetime.now(timezone.utc)
        # one tap attaches the birth details of their own chart
        async def quiet(*a, **k): pass
        n = len(b.sent)
        await booking.cb_chart(SimpleNamespace(from_user=user, answer=quiet, message=SimpleNamespace(edit_reply_markup=quiet, answer=answer)), b)
        assert "1996-03-14" in b.sent[n][1] and "09:20" in b.sent[n][1] and "Sam" in answers[-1]
        assert "1996-03-14" in await db.pool().fetchval("SELECT body FROM booking_inbox WHERE user_id=1301 ORDER BY id DESC LIMIT 1")
        # the admin replies to the copied message -> copied back to the user
        copied_id = 500 + len(b.copies)
        admin = SimpleNamespace(id=8449364055)
        replies = []

        async def reply(text, **kw):
            replies.append(text)
        am = SimpleNamespace(from_user=admin, chat=SimpleNamespace(id=8449364055, type="private"), message_id=77,
                             reply_to_message=SimpleNamespace(message_id=copied_id), text="welcome", reply=reply)
        assert booking._admin_reply_filter(am)
        await booking.from_admin(am, b)
        assert (1301, 8449364055, 77) in b.copies and replies == ["✔️ وصلت"]
        # stored: routing only
        assert await db.pool().fetchval("SELECT topic FROM booking_chats WHERE user_id=1301") == "قراءة الخارطة الولادية"
        await db.close()
    run(go())


# ───────────── «خارطتي»: twice per 30 days ─────────────

def test_main_chart_changes_are_limited():
    from app import mainchart as mc

    async def go():
        db = await fresh_db()
        await add_user(db, 501)
        p = db.pool()
        ids = [await p.fetchval("""INSERT INTO profiles(user_id,name,birth_date,lat,lng,tz)
                                   VALUES(501,$1,'1990-01-01',1,1,'UTC') RETURNING id""", f"p{i}") for i in range(5)]
        await mc.change(501, ids[0])                                  # the first "My chart" is free
        assert (await mc.quota(501))["left"] == 2
        assert await mc.change(501, ids[0]) is None                   # already: no change
        await mc.change(501, ids[1]); await mc.change(501, ids[2])
        q = await mc.quota(501)
        assert q["left"] == 0 and q["next_at"]
        with pytest.raises(mc.MainLimit):
            await mc.change(501, ids[3])
        await p.execute("UPDATE profiles SET is_main=FALSE WHERE user_id=501")   # no free reset by losing it
        with pytest.raises(mc.MainLimit):
            await mc.change(501, ids[3])
        await db.init(DSN)                                            # nor by a reboot's backfill
        assert not await p.fetchval("SELECT 1 FROM profiles WHERE user_id=501 AND is_main")
        await p.execute("""UPDATE main_changes SET at=now()-interval '31 days'
                           WHERE id=(SELECT min(id) FROM main_changes WHERE user_id=501 AND counted)""")
        assert (await mc.quota(501))["left"] == 1                     # the oldest one aged out
        await mc.change(501, ids[3])
        assert await p.fetchval("SELECT count(*) FROM profiles WHERE user_id=501 AND is_main") == 1
    run(go())


# ───────────── admin users: filters and sort · optional country of residence ─────────────

def test_admin_user_filters_and_sort():
    async def go():
        db = await fresh_db()
        from app import admin
        now = datetime.now(timezone.utc)
        for uid, days_ago in ((2001, 30), (2002, 10), (2003, 1), (2004, 5)):
            await add_user(db, uid)
            await db.pool().execute("UPDATE users SET created_at=$2 WHERE id=$1", uid, now - timedelta(days=days_ago))
        # 2001 premium for 3 more days (ending soon), 2002 premium for 60 days, 2004 expired
        for uid, ends in ((2001, now + timedelta(days=3)), (2002, now + timedelta(days=60)), (2004, now - timedelta(days=1))):
            await db.pool().execute("INSERT INTO subscriptions(user_id, starts_at, ends_at, source) VALUES($1,$2,$3,'test')",
                                    uid, now - timedelta(days=30), ends)
        ids = lambda rows: [r["id"] for r in rows]
        assert ids(await admin.users(filter="premium", sort="joined_old", _={})) == [2001, 2002]
        assert ids(await admin.users(filter="free", sort="joined_new", _={})) == [2003, 2004]
        assert ids(await admin.users(filter="expiring", _={})) == [2001]
        assert ids(await admin.users(sort="joined_new", _={})) == [2003, 2004, 2002, 2001]
        assert ids(await admin.users(filter="bogus", sort="'; drop table users; --", _={}))  # unknown values fall back
        assert await admin.users_counts(_={}) == {"all": 4, "premium": 2, "free": 2, "expiring": 1}
        await db.close()
    run(go())


def test_country_of_residence_is_optional_and_erased(monkeypatch):
    async def go():
        db = await fresh_db()
        from fastapi import HTTPException
        from app import api, privacy
        from app.astro import geo
        monkeypatch.setattr(geo, "countries", lambda: [{"iso": "SY", "name": "Syria"}, {"iso": "RU", "name": "Russia"}])
        await add_user(db, 2101)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=2101"))
        with pytest.raises(HTTPException):
            await api.set_country({"country": "XX"}, user)
        assert (await api.set_country({"country": "sy"}, user))["country"] == "SY"
        row = await db.pool().fetchrow("SELECT country, country_asked FROM users WHERE id=2101")
        assert row["country"] == "SY" and row["country_asked"]
        await api.set_country({"country": None}, user)           # clearing keeps "asked" so we don't nag
        row = await db.pool().fetchrow("SELECT country, country_asked FROM users WHERE id=2101")
        assert row["country"] is None and row["country_asked"]
        await api.set_country({"country": "RU"}, user)
        privacy._salt = None
        await privacy.erase(2101)
        assert not await db.pool().fetchval("SELECT count(*) FROM users WHERE country IS NOT NULL")
        await db.close()
    run(go())


def test_donate_reminder_at_most_once_in_15_days(monkeypatch):
    async def go():
        db = await fresh_db()
        from app import donate
        now = datetime.now(timezone.utc)
        for uid in (3001, 3002, 3003, 3004, 3005):
            await add_user(db, uid)
            await db.pool().execute("UPDATE users SET created_at=$2, last_seen=$3, tz='UTC' WHERE id=$1",
                                    uid, now - timedelta(days=20), now - timedelta(days=1))
        await db.pool().execute("UPDATE users SET created_at=now() WHERE id=3002")                    # too new
        await db.pool().execute("UPDATE users SET last_seen=now() - interval '40 days' WHERE id=3003")  # inactive
        await db.pool().execute("UPDATE users SET donate_nudged_at=now() - interval '14 days' WHERE id=3004")
        await db.pool().execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring)
               VALUES(3005,50,'c-3005','donate:3005',FALSE,FALSE)""")                                # gave recently
        monkeypatch.setattr(donate, "_local_hour_ok", lambda tz, now=None: True)
        assert [r["id"] for r in await donate.nudge_candidates()] == [3001]
        bot = FakeBot()
        assert await donate.send_nudges(bot) == 1 and bot.sent[0][0] == 3001
        assert await donate.send_nudges(bot) == 0                    # a second run the same day sends nothing
        assert await donate.claim_nudge([3001, 3004]) == []          # both inside their 15 days
        await db.pool().execute("UPDATE users SET donate_nudged_at=now() - interval '16 days' WHERE id=3001")
        assert await donate.claim_nudge([3001]) == [3001]
        await db.kv_set("donate_nudge", "off")
        await db.pool().execute("UPDATE users SET donate_nudged_at=NULL WHERE id=3001")
        assert await donate.send_nudges(bot) == 0                    # the admin switch turns it off
        await db.close()
    run(go())


def test_donate_reminder_local_hours():
    from app import donate
    noon_utc = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
    assert donate._local_hour_ok("UTC", noon_utc)
    assert not donate._local_hour_ok("Pacific/Auckland", noon_utc)      # 01:00 there
    assert donate._local_hour_ok("not/a-zone", noon_utc) in (True, False)


def test_russian_needs_the_citizenship_notice(monkeypatch):
    async def go():
        db = await fresh_db()
        from fastapi import HTTPException
        from app import api
        await add_user(db, 3101)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=3101"))
        with pytest.raises(HTTPException) as e:
            await api.set_lang({"lang": "ru"}, user)
        assert e.value.status_code == 409
        await api.set_lang({"lang": "kk"}, user)                     # other languages need nothing
        await api.ru_ack(user)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=3101"))
        assert user["ru_ack_at"] is not None
        await api.set_lang({"lang": "ru"}, user)
        assert await db.pool().fetchval("SELECT lang FROM users WHERE id=3101") == "ru"
        # a Russian-language user who never confirmed can't save birth data
        await add_user(db, 3102)
        await db.pool().execute("UPDATE users SET lang='ru' WHERE id=3102")
        u2 = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=3102"))
        body = api.ChartIn(name="A", year=1990, month=1, day=1, hour=12, minute=0, time_known=True,
                           country="SY", city_id=1, save=True)
        with pytest.raises(HTTPException) as e:
            await api.chart(body, u2)
        assert e.value.status_code == 403 and e.value.detail == "ru_ack"
        await db.close()
    run(go())


def test_bot_uses_the_saved_language():
    async def go():
        db = await fresh_db()
        from app.bot import handlers
        await add_user(db, 3201)
        await db.pool().execute("UPDATE users SET lang='kk' WHERE id=3201")
        handlers.forget_lang(3201)
        seen = {}

        async def handler(event, data):
            seen["lang"] = handlers.lang_of("ar")
        await handlers.lang_middleware(handler, None, {"event_from_user": SimpleNamespace(id=3201)})
        assert seen["lang"] == "kk"
        assert handlers.lang_of("ar") == "ar"                        # outside an update: Telegram's code
        await handlers.lang_middleware(handler, None, {"event_from_user": SimpleNamespace(id=999999)})
        assert seen["lang"] == "ar"                                  # unknown user: Telegram's code
        await db.close()
    run(go())


def test_admin_chats_count_who_came_from_each_channel():
    async def go():
        db = await fresh_db()
        from app import admin
        await add_user(db, 3301)
        await db.pool().execute(
            """INSERT INTO broadcast_chats(chat_id,title,kind,added_by,tz) VALUES
               (-1001234567890,'Stars','channel',3301,'UTC'), (-1009,'Other','channel',NULL,'UTC')""")
        for uid, param in ((3302, "c1001234567890"), (3303, "cd1001234567890"), (3304, "channel"), (3305, "c1009")):
            await db.upsert_user(uid, "x", None, "en", param)

        class Bot:
            async def get_chat_member_count(self, chat_id):
                if chat_id == -1009:
                    raise RuntimeError("kicked")
                return 1234

            async def get_chat(self, chat_id):
                return SimpleNamespace(username="starsch" if chat_id == -1001234567890 else None)
        admin._chat_info.clear()
        req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bot=Bot())))
        rows = {r["chat_id"]: r for r in await admin.chats(req, _={})}
        a, b = rows[-1001234567890], rows[-1009]
        assert (a["members"], a["joined"], a["joined7"], a["username"], a["added_by"]) == (1234, 2, 2, "starsch", 3301)
        assert (b["members"], b["joined"]) == (None, 1)
        await db.close()
    run(go())


def test_russian_cancel_turns_away_until_confirmed():
    async def go():
        db = await fresh_db()
        from fastapi import HTTPException
        from app import api
        from app.bot import handlers
        await add_user(db, 3401)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=3401"))
        assert (await api.ru_decline(user))["blocked"]
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=3401"))
        assert user["lang"] == "ru" and user["ru_declined_at"] is not None
        with pytest.raises(HTTPException):                           # no way round it by switching language
            await api.set_lang({"lang": "en"}, user)

        # the bot runs nothing for them and shows the notice again
        handlers.forget_lang(3401)
        ran, sent = [], []

        async def handler(event, data):
            ran.append(1)

        async def answer(text, reply_markup=None, **kw):
            sent.append((text, reply_markup))
        msg = SimpleNamespace(chat=SimpleNamespace(type="private"), successful_payment=None, answer=answer)
        upd = SimpleNamespace(message=msg, callback_query=None, inline_query=None)
        await handlers.lang_middleware(handler, upd, {"event_from_user": SimpleNamespace(id=3401)})
        assert not ran and sent and "152-ФЗ" in sent[0][0]
        # the notice's own buttons still work
        cb = SimpleNamespace(data="ruok:", message=None)
        await handlers.lang_middleware(handler, SimpleNamespace(message=None, callback_query=cb, inline_query=None),
                                       {"event_from_user": SimpleNamespace(id=3401)})
        assert ran == [1]

        # confirming later lets them in
        await api.ru_ack(user)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=3401"))
        assert user["ru_declined_at"] is None
        ran.clear()
        await handlers.lang_middleware(handler, upd, {"event_from_user": SimpleNamespace(id=3401)})
        assert ran == [1]
        await api.set_lang({"lang": "en"}, user)
        await db.close()
    run(go())


def test_russian_and_kazakh_feeds_fall_back_to_english():
    async def go():
        db = await fresh_db()
        import json as _j
        from app import content
        d = date(2026, 12, 18)
        put = "INSERT INTO {}(day,data) VALUES($1,$2::jsonb)"
        await db.pool().execute(put.format("content_daily_en"), d, _j.dumps({"src": "en"}))
        assert (await content.daily_for(d, "ru"))["src"] == "en"          # no Russian file yet
        await db.pool().execute(put.format("content_daily_ru"), d, _j.dumps({"src": "ru"}))
        assert (await content.daily_for(d, "ru"))["src"] == "ru"
        assert (await content.daily_for(d, "kk"))["src"] == "ru"          # Kazakh reads Russian before English
        await db.pool().execute(put.format("content_daily_kk"), d, _j.dumps({"src": "kk"}))
        assert (await content.daily_for(d, "kk"))["src"] == "kk"
        assert (await content.daily_for(d, "en"))["src"] == "en"
        assert ("daily", "kk", "daily_url_kk") in content.FEEDS and content.FEED_LABELS[("weekly", "ru")]
        from app import admin
        st = await admin.content_status({})
        assert "daily_url_ru" in st and "weekly_url_kk" in st
    run(go())
