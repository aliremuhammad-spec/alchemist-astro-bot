"""Admin dashboard: per-user activity, answered suggestions, and the bookings inbox (against a real PostgreSQL,
like tests/test_ops.py; skipped without TEST_DATABASE_URL)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tests.test_ops import DSN, FakeBot, add_user, fresh_db, run

pytestmark = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")
ADMIN = 8449364055


@pytest.fixture(autouse=True)
def _admin(monkeypatch):
    from app.config import settings
    from app import activity
    from app.bot import booking
    added = ADMIN not in settings.admin_ids
    settings.admin_ids.add(ADMIN)               # frozen settings, mutable set
    activity.reset()
    booking._tg_copy = None
    booking._open.clear()
    booking._last_header.clear()
    booking._nudged.clear()
    yield
    activity.reset()
    if added:
        settings.admin_ids.discard(ADMIN)


class Bot(FakeBot):
    def __init__(self):
        super().__init__()
        self.copies, self.forwards, self.deleted = [], [], []
        self._next = 1000

    async def copy_message(self, chat_id, from_chat, message_id):
        self.copies.append((chat_id, from_chat, message_id))
        self._next += 1
        return SimpleNamespace(message_id=self._next)

    async def forward_message(self, chat_id, from_chat_id, message_id, disable_notification=None):
        self.forwards.append((chat_id, from_chat_id, message_id))
        src = self.archive.get(message_id)
        if src is None:
            raise RuntimeError("message to forward not found")
        self._next += 1
        return SimpleNamespace(message_id=self._next, forward_origin=SimpleNamespace(date=src.pop("date")), **src)

    async def delete_message(self, chat_id, message_id):
        self.deleted.append((chat_id, message_id))


def _msg(uid, mid, text=None, **kw):
    u = SimpleNamespace(id=uid, full_name="Sam", username=None, language_code="ar", first_name="Sam", is_bot=False)
    base = dict(from_user=u, chat=SimpleNamespace(id=uid, type="private"), message_id=mid, text=text, caption=None,
                photo=None, voice=None, video=None, document=None, audio=None, video_note=None, animation=None,
                sticker=None)
    base.update(kw)

    async def answer(t, **k):
        base.setdefault("_answers", []).append(t)
    return SimpleNamespace(answer=answer, bot=None, **base)


# ───────────── activity: sessions in memory, one write per batch ─────────────

def test_sessions_are_estimated_and_batched():
    from app import activity

    async def go():
        db = await fresh_db()
        await add_user(db, 11)
        t0 = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc).timestamp()
        activity.touch(11, "bot", t0)
        activity.touch(11, "app", t0 + 120)
        activity.touch(11, "app", t0 + 300)               # session 1: 5 minutes + 1 to read the last screen
        activity.touch(11, "bot", t0 + 300 + 3600)        # an hour of silence: a new session
        activity.touch(99, "bot", t0)                     # never opened the bot: not written (no users row)
        assert await db.pool().fetchval("SELECT count(*) FROM user_days") == 0   # nothing written per action
        assert await activity.flush(final=True) == 2
        r = await db.pool().fetchrow("SELECT * FROM user_days WHERE user_id=11")
        assert (r["day"], r["sessions"], r["seconds"], r["app_actions"], r["bot_actions"]) == (
            date(2026, 12, 20), 2, 360 + 60, 2, 2)
        # a second batch adds to the same day
        activity.touch(11, "app", t0 + 7 * 3600)
        await activity.flush(final=True)
        assert await db.pool().fetchval("SELECT sessions FROM user_days WHERE user_id=11") == 3
        await db.close()
    run(go())


def test_open_sessions_wait_until_they_end():
    import time
    from app import activity

    async def go():
        db = await fresh_db()
        await add_user(db, 12)
        activity.touch(12, "app")
        assert await activity.flush() == 0                # still going: kept in memory
        activity._open[12][1] = time.time() - activity.SESSION_GAP - 5
        assert await activity.flush() == 1
        await db.close()
    run(go())


def test_daily_sent_and_opened_and_erased():
    from app import activity, privacy

    async def go():
        db = await fresh_db()
        for u in (21, 22):
            await add_user(db, u)
        today = datetime.now(timezone.utc).date()
        await activity.daily_sent([21, 22, 777], today)
        assert activity.parse_day(today.isoformat()) == today
        assert activity.parse_day("2020-01-01") is None and activity.parse_day("x") is None
        await activity.daily_opened(21, today)
        await activity.daily_opened(21, today)
        rows = {r["user_id"]: r for r in await db.pool().fetch("SELECT * FROM user_days")}
        assert rows[21]["daily_sent"] and rows[21]["daily_opens"] == 2 and rows[22]["daily_opens"] == 0
        privacy._salt = None
        await privacy.erase(21)
        assert not await db.pool().fetchval("SELECT count(*) FROM user_days WHERE user_id=21")
        await db.close()
    run(go())


def test_session_endpoint_counts_daily_opens():
    from app import api

    async def go():
        db = await fresh_db()
        await add_user(db, 31)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=31"))
        today = datetime.now(timezone.utc).date().isoformat()
        await api.session(src="daily", d=today, user=user)
        await api.session(user=user)                      # an ordinary open doesn't count
        assert await db.pool().fetchval("SELECT daily_opens FROM user_days WHERE user_id=31") == 1
        await db.close()
    run(go())


def test_daily_keyboard_carries_the_day():
    from app import scheduler
    kb = scheduler.daily_keyboard("ar", date(2026, 12, 21))
    assert kb.inline_keyboard[0][0].web_app.url.endswith("/?src=daily&d=2026-12-21#daily")


def test_user_file_in_the_dashboard():
    from app import activity, admin

    async def go():
        db = await fresh_db()
        await add_user(db, 41)
        await db.pool().execute("UPDATE users SET start_param='r12345' WHERE id=41")
        await db.event(41, "chart")
        await db.event(41, "chart")
        await db.event(41, "synastry")
        today = datetime.now(timezone.utc).date()
        await activity.daily_sent([41], today)
        await activity.daily_opened(41, today)
        activity.touch(41, "app")
        await activity.flush(final=True)
        d = await admin.user_detail(41, {})
        assert d["source"]["kind"] == "invite" and d["source"]["ref"] == 12345
        assert d["activity"]["days"] == 1 and d["activity"]["seconds"] == 60
        assert d["activity"]["daily_sent"] == 1 and d["activity"]["daily_opened"] == 1
        assert len(d["activity"]["series"]) == 14
        assert {f["name"]: f["n"] for f in d["features"]} == {"chart": 2, "synastry": 1}
        rows = await admin.users(sort="active", _={})
        assert rows[0]["id"] == 41 and rows[0]["secs30"] == 60
        await db.close()
    run(go())


# ───────────── suggestions: answer, mark, delete ─────────────

def test_feedback_reply_and_delete_answered():
    from app import admin

    async def go():
        db = await fresh_db()
        await add_user(db, 51)
        for t in ("one", "two", "three"):
            await db.pool().execute("INSERT INTO feedback(user_id,text) VALUES(51,$1)", t)
        ids = [r["id"] for r in await db.pool().fetch("SELECT id FROM feedback ORDER BY id")]
        b = Bot()
        req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bot=b)))
        await admin.feedback_reply(ids[0], admin.FeedbackReplyIn(text="thanks <3"), req, {})
        assert b.sent[-1][0] == 51 and "thanks &lt;3" in b.sent[-1][1]
        await admin.feedback_mark(ids[1], {"on": True}, {})
        r = await admin.feedback(show="open", _={})
        assert [x["text"] for x in r["items"]] == ["three"] and r["counts"]["replied"] == 2
        assert (await admin.feedback_delete_replied({}))["deleted"] == 2
        assert (await admin.feedback_delete(ids[2], {}))["deleted"] == 1
        assert not await db.pool().fetchval("SELECT count(*) FROM feedback")
        await db.close()
    run(go())


# ───────────── bookings inbox ─────────────

def test_booking_messages_reach_the_dashboard_and_replies_go_back():
    from app import admin
    from app.bot import booking

    async def go():
        db = await fresh_db()
        for u in (ADMIN, 1301):
            await add_user(db, u)
        b = Bot()
        m = _msg(1301, 5)
        m.bot = b
        await booking.open_chat(m, "ar", "book_natal")
        await booking.from_user(_msg(1301, 9, "hello there"), b)
        await booking.from_user(_msg(1301, 10, None, caption="my chart",
                                     photo=[SimpleNamespace(file_id="small"), SimpleNamespace(file_id="BIG")]), b)
        assert (ADMIN, 1301, 9) in b.copies                # still copied to Telegram by default
        lst = await admin.bookings({"id": ADMIN})
        item = lst["items"][0]
        assert item["user_id"] == 1301 and item["topic"] == "قراءة الخارطة الولادية" and item["unread"] == 3
        t = await admin.booking_thread(1301, {})
        assert [(x["kind"], x["body"]) for x in t["messages"]] == [
            ("request", "قراءة الخارطة الولادية"), ("text", "hello there"), ("photo", "my chart")]
        assert t["messages"][2]["has_file"] and await db.pool().fetchval(
            "SELECT file_id FROM booking_inbox WHERE kind='photo'") == "BIG"
        assert (await admin.bookings({"id": ADMIN}))["items"][0]["unread"] == 0      # opening the thread marks it read
        # reply from the dashboard: reaches the user, is stored, reopens the chat
        booking._open.pop(1301, None)
        req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bot=b)))
        await admin.booking_reply(1301, admin.BookingReplyIn(text="Hi Sam"), req, {})
        assert b.sent[-1][0] == 1301 and b.sent[-1][1] == "Hi Sam" and booking._is_open(1301)
        t = await admin.booking_thread(1301, {})
        assert t["messages"][-1]["dir"] == "out" and t["messages"][-1]["body"] == "Hi Sam"
        # deletes
        mid = t["messages"][1]["id"]
        assert (await admin.booking_msg_delete(mid, {}))["deleted"] == 1
        assert (await admin.booking_delete(1301, {}))["deleted"] == 3
        assert not (await admin.bookings({"id": ADMIN}))["items"]
        await db.close()
    run(go())


def test_booking_copy_to_telegram_can_be_switched_off():
    from app import admin
    from app.bot import booking

    async def go():
        db = await fresh_db()
        for u in (ADMIN, 1302):
            await add_user(db, u)
        b = Bot()
        await admin.booking_settings({"tg_copy": False}, {})
        booking._open[1302] = datetime.now(timezone.utc)
        await booking.from_user(_msg(1302, 3, "a"), b)
        await booking.from_user(_msg(1302, 4, "b"), b)
        assert not b.copies                                 # not copied
        notes = [s for s in b.sent if s[0] == ADMIN]
        assert len(notes) == 1 and "الحجوزات" in notes[0][1]   # one short notice, not one per message
        assert await db.pool().fetchval("SELECT count(*) FROM booking_inbox WHERE user_id=1302") == 2
        await db.close()
    run(go())


def test_old_requests_are_listed_and_their_messages_brought_in(monkeypatch):
    from app import admin
    from app.bot import booking

    async def go():
        import asyncio
        from app import db as dbm
        db = await fresh_db()
        for u in (ADMIN, 1401):
            await add_user(db, u)
        # what an older bot left: routing only, created before booking_inbox existed
        old = datetime.now(timezone.utc) - timedelta(days=3)
        for mid in (201, 202, 203, 204):
            await db.pool().execute("INSERT INTO booking_msgs(admin_chat,admin_msg,user_id,created_at) "
                                    "VALUES($1,$2,1401,$3)", ADMIN, mid, old)
        # schema.sql runs again on the next boot: the backfill adds the person once
        await db.pool().execute("DELETE FROM kv WHERE key='booking_inbox_since'")
        await db.pool().execute("DELETE FROM booking_requests")
        db._pool = None
        await dbm.init(DSN)
        assert (await admin.bookings({"id": ADMIN}))["old_left"] == 4
        b = Bot()
        b.archive = {
            201: dict(text="🔔 طلب قراءة شخصية: قراءة معمّقة للتوافق\n👤 Sam", date=old),
            202: dict(text="💬 من Sam · 1401", date=old),
            203: dict(text="my question", date=old),
            # 204 was deleted from the chat
        }
        monkeypatch.setattr(asyncio, "sleep", _no_sleep)
        st = await booking.import_old(b, ADMIN)
        assert st["added"] == 2 and st["missing"] == 1 and not st["running"]
        assert len(b.deleted) == 3                          # every forward is removed again
        t = await admin.booking_thread(1401, {})
        assert [(x["kind"], x["body"]) for x in t["messages"]] == [("request", "قراءة معمّقة للتوافق"),
                                                                    ("text", "my question")]
        assert t["topic"] == "قراءة معمّقة للتوافق"
        st = await booking.import_old(b, ADMIN)            # nothing twice
        assert st["total"] == 0 and (await admin.bookings({"id": ADMIN}))["old_left"] == 0
        await dbm.close()
    run(go())


async def _no_sleep(*a, **k):
    return None
