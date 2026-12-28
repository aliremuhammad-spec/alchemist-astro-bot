"""Selling Premium (app/sales.py): personal monthly prices, the new-user trial, the messages around the end of a
free month, and the sales funnel. Against a real PostgreSQL, like tests/test_ops.py."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tests.test_ops import DSN, FakeBot, add_user, fresh_db, run

pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")


@pytest.fixture(autouse=True)
def _awake(monkeypatch):
    from app import donate, sales
    monkeypatch.setattr(donate, "_local_hour_ok", lambda tz, now=None: True)
    sales._seen.clear()
    yield
    sales._seen.clear()


async def _sub(db, uid, source, days, start_days_ago=0):
    await db.pool().execute(
        "INSERT INTO subscriptions(user_id,source,starts_at,ends_at) VALUES($1,$2, now() - make_interval(days => $4), "
        "now() + make_interval(secs => $3::float8 * 86400))", uid, source, float(days), int(start_days_ago))


async def _founder(db, uid, n):
    await db.pool().execute("INSERT INTO founders(user_id,number) VALUES($1,$2)", uid, n)


def test_monthly_price_regular_founder_and_offer():
    from app import sales

    async def go():
        db = await fresh_db()
        for u in (1, 2, 3):
            await add_user(db, u)
        p = await sales.monthly_price(1)
        assert (p["stars"], p["kind"]) == (300, None)

        await _founder(db, 2, 1)
        await _sub(db, 2, "founder", 20)               # free month ends after 31 Dec: the deadline follows it
        p = await sales.monthly_price(2)
        assert (p["stars"], p["kind"]) == (150, "founder")
        end = await sales.free_end(2)
        assert p["until"] >= end + timedelta(days=3) - timedelta(seconds=1)
        assert p["until"] >= sales.FOUNDER_UNTIL

        await db.pool().execute("INSERT INTO offers(user_id,kind,stars,ends_at) VALUES(3,'comeback',200, now() + interval '1 hour')")
        p = await sales.monthly_price(3)
        assert (p["stars"], p["kind"], p["regular"]) == (200, "comeback", 300)
        await db.pool().execute("UPDATE offers SET ends_at = now() - interval '1 minute'")
        assert (await sales.monthly_price(3))["kind"] is None

        await db.kv_set("founder_offer_stars", "120")
        assert (await sales.monthly_price(2))["stars"] == 120
    run(go())


def test_pre_checkout_checks_the_personal_monthly_price():
    from app.bot import handlers

    async def go():
        db = await fresh_db()
        await add_user(db, 5)
        await _founder(db, 5, 1)
        await _sub(db, 5, "founder", 10)
        answers = []

        async def answer(ok, error_message=None):
            answers.append(ok)

        def q(amount):
            return SimpleNamespace(currency="XTR", invoice_payload="premium:5", total_amount=amount,
                                   from_user=SimpleNamespace(id=5), answer=answer)
        await handlers.pre_checkout(q(150))
        await handlers.pre_checkout(q(300))           # an invoice at the old price is refused
        assert answers == [True, False]
    run(go())


def test_trial_once_for_brand_new_users_only():
    from app import founders, sales

    async def go():
        db = await fresh_db()
        for u in (7, 8):
            await add_user(db, u)
        assert await sales.start_trial(7) == 7
        assert await sales.start_trial(7) == 0       # never twice
        assert await db.is_premium(7)
        assert await founders.tier(7) == "trial"      # trial report caps, like the founders' month
        await _sub(db, 8, "manual", -1)               # had Premium before (expired): no trial
        assert await sales.start_trial(8) == 0
        await db.kv_set("trial_days", "0")
        await add_user(db, 9)
        assert await sales.start_trial(9) == 0
        assert await db.pool().fetchval("SELECT count(*) FROM events WHERE name='trial_started'") == 1
    run(go())


def test_lifecycle_before_on_and_after_the_end():
    from app import sales

    async def go():
        db = await fresh_db()
        for u in (11, 12, 13, 14):
            await add_user(db, u)
        await _sub(db, 11, "manual", 2)                # ends in 2 days
        await _sub(db, 12, "manual", -0.1, 30)         # ended a couple of hours ago, never paid
        await _founder(db, 13, 1)
        await _sub(db, 13, "founder", -0.1, 30)        # a founder whose month just ended
        await _sub(db, 14, "manual", 40)               # far from its end: nothing
        bot = FakeBot()
        assert await sales.lifecycle(bot) == 3
        by = {uid: text for uid, text, _ in bot.sent}
        assert set(by) == {11, 12, 13}
        assert "بعد <b>يومين</b>" in by[11] and "300 ⭐" in by[11]
        assert "خلص مميزك المجاني" in by[12] and "200 ⭐ بالشهر بدل 300" in by[12]
        assert "عضو مؤسس" in by[13] and "150 ⭐" in by[13]
        offer = await db.pool().fetchrow("SELECT stars, ends_at FROM offers WHERE user_id=12")
        assert offer["stars"] == 200
        assert not await db.pool().fetchval("SELECT 1 FROM offers WHERE user_id=13")   # founders keep their own price

        bot2 = FakeBot()
        assert await sales.lifecycle(bot2) == 0         # one message of each kind per end date

        await db.pool().execute("UPDATE offers SET ends_at = now() + interval '5 hours' WHERE user_id=12")
        bot3 = FakeBot()
        await sales.lifecycle(bot3)
        assert [u for u, _, _ in bot3.sent] == [12] and "آخر فرصة" in bot3.sent[0][1]
        assert await db.pool().fetchval(
            "SELECT count(*) FROM events WHERE name='offer_sent'") == 4
    run(go())


def test_lifecycle_skips_paid_and_renewing_users():
    from app import sales

    async def go():
        db = await fresh_db()
        await add_user(db, 21)
        await _sub(db, 21, "manual", -0.1, 30)
        await db.pool().execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
               VALUES(21,300,'c1','premium:21',TRUE,TRUE, now() + interval '20 days')""")
        await db.pool().execute(
            "INSERT INTO subscriptions(user_id,source,ends_at,charge_id) VALUES(21,'stars', now() + interval '20 days','c1')")
        bot = FakeBot()
        assert await sales.lifecycle(bot) == 0
    run(go())


def test_funnel_counts_and_dedup():
    from app import sales

    async def go():
        db = await fresh_db()
        for u in (31, 32):
            await add_user(db, u)
        await sales.track(31, "paywall_view", "syn_lock")
        await sales.track(31, "paywall_view", "syn_lock")       # same screen again: counted once
        await sales.track(32, "paywall_view", "premium")
        await sales.track(32, "invoice_open", "m1")
        await db.pool().execute(
            """INSERT INTO payments(user_id,stars,charge_id,payload,recurring,first_recurring,expires_at)
               VALUES(32,300,'c2','premium:32',TRUE,TRUE, now() + interval '30 days')""")
        f = await sales.funnel(30)
        assert (f["saw"], f["opened"], f["paid"], f["stars"]) == (2, 1, 1, 300)
        assert {r["place"]: r["n"] for r in f["places"]} == {"syn_lock": 1, "premium": 1}
        assert await db.pool().fetchval("SELECT count(*) FROM events WHERE name='paywall_view'") == 2
    run(go())


def test_usd_guide():
    from app import sales

    async def go():
        db = await fresh_db()
        assert await sales.usd(300) == "4.5"
        await db.kv_set("usd_per_star", "0.02")
        assert await sales.usd(300) == "6"
    run(go())


def test_admin_trial_gift_7_or_10_days():
    from app import founders, sales

    async def go():
        db = await fresh_db()
        await add_user(db, 1)
        bot = FakeBot()
        until, sent = await sales.gift_trial(1, 10, 99, None, bot)
        assert sent and 9.99 < (until - datetime.now(timezone.utc)).total_seconds() / 86400 <= 10
        row = await db.pool().fetchrow("SELECT source, granted_by, note FROM subscriptions WHERE user_id=1")
        assert (row["source"], row["granted_by"], row["note"]) == ("trial", 99, "admin trial 10d")
        assert await founders.tier(1) == "trial"
        assert sales.TRIAL_OPTIONS == (7, 10)
    run(go())
