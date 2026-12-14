"""Rewarded-ad tickets: server timing, caps and the pause for scripted-looking accounts.
Needs TEST_DATABASE_URL, like tests/test_ops.py."""
from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from tests.test_ops import DSN, add_user, fresh_db, run

pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")


def req(ip: str | None = None):
    return SimpleNamespace(headers={"cf-connecting-ip": ip} if ip else {})


async def start(m, uid, ip=None, placement="synastry"):
    r = await m.ad_start(m.AdStart(placement=placement), req(ip), user={"id": uid})
    return r["ticket"]


async def age(db, ticket, secs):
    await db.pool().execute("UPDATE ad_tickets SET created_at = now() - make_interval(secs => $2) WHERE id=$1",
                            ticket, float(secs))


async def done(m, uid, ticket, provider="adexium", status="completed"):
    return await m.ad_complete(m.AdDone(ticket=ticket, provider=provider, status=status), user={"id": uid})


async def code(coro):
    try:
        await coro
    except HTTPException as e:
        return e.detail
    return None


def setup_module():
    from app import monetize
    monetize._overall.clear()


def test_server_times_the_view_and_ticket_is_single_use():
    async def go():
        db = await fresh_db()
        from app import monetize as m
        await add_user(db, 2001)
        t = await start(m, 2001)
        assert await code(done(m, 2001, t)) == "too_fast"          # claimed straight away
        await age(db, t, 16)
        assert (await done(m, 2001, t))["granted"] is True
        assert await code(done(m, 2001, t)) == "ticket"             # can't be claimed twice
        secs = await db.pool().fetchval("SELECT secs FROM ad_tickets WHERE id=$1", t)
        assert 15 <= secs < 30
        await m._consume_ticket(2001, t)                            # unlocks one synastry
        assert await code(m._consume_ticket(2001, t)) == "ad_required"
    run(go())


def test_ticket_expires_and_new_ticket_voids_the_old_one():
    async def go():
        db = await fresh_db()
        from app import monetize as m
        await add_user(db, 2002)
        t = await start(m, 2002)
        await age(db, t, 601)
        assert await code(done(m, 2002, t)) == "ticket_expired"
        a = await start(m, 2002)
        b = await start(m, 2002)                                    # only one open ticket at a time
        await age(db, a, 20); await age(db, b, 20)
        assert await code(done(m, 2002, a)) == "ticket"
        assert (await done(m, 2002, b))["granted"] is True
    run(go())


def test_skipped_view_closes_the_ticket():
    async def go():
        db = await fresh_db()
        from app import monetize as m
        await add_user(db, 2003)
        t = await start(m, 2003)
        assert (await done(m, 2003, t, status="skipped"))["granted"] is False
        await age(db, t, 20)
        assert await code(done(m, 2003, t)) == "ticket"
    run(go())


def test_one_nofill_reward_a_day():
    async def go():
        db = await fresh_db()
        from app import monetize as m
        await add_user(db, 2004)
        t = await start(m, 2004)
        assert (await done(m, 2004, t, provider="none", status="nofill"))["granted"] is True
        t = await start(m, 2004)
        assert await code(done(m, 2004, t, provider="none", status="nofill")) == "nofill_limit"
    run(go())


def test_daily_cap_per_user_and_per_address(monkeypatch):
    async def go():
        db = await fresh_db()
        from app import monetize as m
        monkeypatch.setattr(m, "settings", dataclasses.replace(m.settings, ad_daily_cap=2, ad_ip_daily_cap=3))
        for u in (2005, 2006, 2007):
            await add_user(db, u)
        for _ in range(2):
            t = await start(m, 2005, ip="203.0.113.9"); await age(db, t, 20)
            assert (await done(m, 2005, t))["granted"] is True
        t = await start(m, 2005, ip="203.0.113.9"); await age(db, t, 20)
        assert await code(done(m, 2005, t)) == "daily_limit"         # account cap
        t = await start(m, 2006, ip="203.0.113.9"); await age(db, t, 20)
        assert (await done(m, 2006, t))["granted"] is True          # 3rd reward from this address
        t = await start(m, 2007, ip="203.0.113.9"); await age(db, t, 20)
        assert await code(done(m, 2007, t)) == "daily_limit"         # address cap
        t = await start(m, 2007, ip="198.51.100.4"); await age(db, t, 20)
        assert (await done(m, 2007, t))["granted"] is True          # another address is fine
        raw = await db.pool().fetchval("SELECT count(*) FROM ad_tickets WHERE ip_hash LIKE '%203.0%'")
        assert raw == 0                                              # only a keyed hash is stored
    run(go())


def test_forged_forwarded_for_is_ignored():
    from app import monetize as m
    assert m.client_ip(SimpleNamespace(headers={"x-forwarded-for": "1.2.3.4"})) is None
    assert m.client_ip(SimpleNamespace(headers={"cf-connecting-ip": "203.0.113.9"})) == "203.0.113.9"


async def seed(db, uid, provider, n, secs=20.0):
    for i in range(n):
        await db.pool().execute(
            """INSERT INTO ad_tickets(id,user_id,placement,created_at,completed_at,provider,secs)
               VALUES($1,$2,'synastry', now() - interval '2 days', now() - interval '2 days', $3, $4)""",
            f"seed-{uid}-{provider}-{i}", uid, provider, secs)


def test_one_network_account_is_paused_and_admin_can_restore(monkeypatch):
    async def go():
        db = await fresh_db()
        from app import admin, monetize as m
        m._overall.clear()
        for u in (2010, 2011):
            await add_user(db, u)
        await seed(db, 9999, "adexium", 60)                          # most people get Adexium
        await seed(db, 2010, "tads", 9)                              # this account only ever gets TADS
        t = await start(m, 2010); await age(db, t, 20)
        assert await code(done(m, 2010, t, provider="tads")) == "ad_paused"
        assert await code(start(m, 2010)) == "ad_paused"
        f = await admin.ad_flags({"id": 1})
        assert f["flags"][0]["user_id"] == 2010 and f["flags"][0]["reason"] == "one_network" and f["flags"][0]["active"]
        await admin.ad_flags_clear(admin.AdClearIn(user_id=2010), admin={"id": 1})
        assert await start(m, 2010)                                   # rewards are back
        # an ordinary account with the common network is left alone
        await seed(db, 2011, "adexium", 9)
        t = await start(m, 2011); await age(db, t, 20)
        assert (await done(m, 2011, t))["granted"] is True
    run(go())


def test_nofill_heavy_account_is_paused():
    async def go():
        db = await fresh_db()
        from app import monetize as m
        m._overall.clear()
        await add_user(db, 2012)
        await seed(db, 9998, "adexium", 60)
        await seed(db, 2012, "adexium", 4)
        await seed(db, 2012, "none", 5)
        t = await start(m, 2012); await age(db, t, 20)
        assert await code(done(m, 2012, t)) == "ad_paused"
        reason = await db.pool().fetchval("SELECT reason FROM ad_flags WHERE user_id=2012")
        assert reason == "nofill"
    run(go())


def test_always_at_minimum_is_listed_not_paused():
    async def go():
        db = await fresh_db()
        from app import admin, monetize as m
        m._overall.clear()
        await add_user(db, 2013)
        await seed(db, 2013, "adexium", 12, secs=15.4)
        f = await admin.ad_flags({"id": 1})
        assert [r["user_id"] for r in f["fast"]] == [2013]
        assert not await m._paused(2013)
    run(go())
