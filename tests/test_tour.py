"""The first-run tour (app/bot/tour.py): texts in four languages, who counts as new, and the guide going once.

The database parts need TEST_DATABASE_URL, like tests/test_ops.py."""
from __future__ import annotations

import asyncio
import os
import re
from types import SimpleNamespace

import pytest

from app.bot import tour

DSN = os.getenv("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(not DSN, reason="TEST_DATABASE_URL not set")


def _marks(s: str):
    return sorted(re.findall(r"\{[a-z_]+\}|</?[a-z]+>|/[a-z]+\b", s))


def test_every_language_has_every_text_with_the_same_placeholders_and_tags():
    base = tour.TX["en"]
    for lang in ("ar", "ru", "kk"):
        assert set(tour.TX[lang]) == set(base), lang
        for k, v in base.items():
            assert _marks(v) == _marks(tour.TX[lang][k]), f"{lang}.{k}"


def test_texts_format_in_every_language():
    for lang in ("ar", "en", "ru", "kk"):
        assert "Ali" in tour.tx(lang, "hello", name="Ali")
        assert "x" in tour.tx(lang, "today", glyph="♌", sign="Leo", text="x")
        assert tour.tx(lang, "done", founder="").strip()
        assert "@" in tour.tx(lang, "more")
    assert tour.tx("tr", "skip_btn") == tour.TX["en"]["skip_btn"]      # unknown language reads English


def test_sign_keyboard_has_twelve_signs_and_skip():
    kb = tour.sign_keyboard("ru").inline_keyboard
    signs = [b for row in kb[:4] for b in row]
    assert len(signs) == 12 and signs[4].callback_data == "tour:s:4" and "Лев" in signs[4].text
    assert [b.callback_data for b in kb[4]] == ["tour:l", "tour:x"]


def test_today_text_uses_the_daily_file_and_falls_back(monkeypatch):
    from app import content

    async def none(day, lang):
        return None

    async def some(day, lang):
        return {"format": "json", "signs": {"leo": {"ar": "يوم حلو", "en": "Nice day"}}}

    monkeypatch.setattr(content, "daily_fresh", none)
    assert "♌" in asyncio.run(tour.today_text(4, "ar")) and "الصبح" in asyncio.run(tour.today_text(4, "ar"))
    monkeypatch.setattr(content, "daily_fresh", some)
    assert "يوم حلو" in asyncio.run(tour.today_text(4, "ar"))
    assert "Nice day" in asyncio.run(tour.today_text(4, "en"))


# ───────────── against PostgreSQL ─────────────

class Bot:
    def __init__(self, fail_docs: int = 0):
        self.sent, self.docs, self.fail_docs = [], [], fail_docs

    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        self.sent.append((chat_id, text, reply_markup))
        return SimpleNamespace(message_id=len(self.sent))

    async def send_document(self, chat_id, document, caption=None, **kw):
        if self.fail_docs:
            self.fail_docs -= 1
            raise RuntimeError("network")
        self.docs.append((chat_id, getattr(document, "filename", document)))
        return SimpleNamespace(document=SimpleNamespace(file_id=f"f{len(self.docs)}"))


class Msg:
    def __init__(self, bot, uid):
        self.bot, self.chat = bot, SimpleNamespace(id=uid)

    async def answer(self, text, reply_markup=None, **kw):
        return await self.bot.send_message(self.chat.id, text, reply_markup=reply_markup)


async def _db():
    from tests.test_ops import fresh_db
    from app import guide
    guide._file_ids.clear()
    return await fresh_db()


def _user(uid, name="Sam", code="ar"):
    return SimpleNamespace(id=uid, first_name=name, username=None, language_code=code)


@needs_db
def test_only_new_users_get_the_tour_and_only_once(monkeypatch):
    from app.bot import handlers
    monkeypatch.setattr(tour, "guide_later", lambda *a: None)

    async def go():
        db = await _db()
        # someone who was here before this change: the column's default leaves them out
        await db.pool().execute("INSERT INTO users(id, first_name, lang) VALUES (1, 'Old', 'ar')")
        b = Bot()
        await handlers.start_flow(Msg(b, 1), _user(1, "Old"), "ar", None)
        assert "الخيميائي" in b.sent[-1][1] and "tour:s:0" not in str(b.sent[-1][2])   # plain welcome

        await db.upsert_user(2, "New", None, "en", None)
        await handlers.start_flow(Msg(b, 2), _user(2, "New", "en"), "en", None)
        assert "what's your sign" in b.sent[-1][1] and "tour:s:0" in str(b.sent[-1][2])
        assert await db.pool().fetchval("SELECT tour_at IS NOT NULL AND NOT onboard_pending FROM users WHERE id=2")
        await handlers.start_flow(Msg(b, 2), _user(2, "New", "en"), "en", None)
        assert "tour:s:0" not in str(b.sent[-1][2])                                         # second /start: welcome
        # the upsert on later visits keeps the flag off
        await db.upsert_user(2, "New", None, "en", None)
        assert not await tour.claim(2)
    asyncio.run(go())


@needs_db
def test_a_purposeful_link_comes_first_then_the_offer(monkeypatch):
    from app.bot import handlers
    monkeypatch.setattr(tour, "guide_later", lambda *a: None)

    async def go():
        db = await _db()
        await db.upsert_user(3, "Kat", None, "kk", "channel")
        b = Bot()
        await handlers.start_flow(Msg(b, 3), _user(3, "Kat", "kk"), "kk", "channel")
        assert len(b.sent) == 2
        assert b.sent[1][1] == tour.tx("kk", "offer")
        assert [x.callback_data for x in b.sent[1][2].inline_keyboard[0]] == ["tour:go", "tour:xo"]
    asyncio.run(go())


@needs_db
def test_finish_sends_menu_then_guide_once_in_their_language():
    async def go():
        db = await _db()
        await db.upsert_user(4, "Ivan", None, "ru", None)
        await tour.claim(4)
        b = Bot()
        await tour.finish(b, 4, "ru")
        assert "Вот и весь тур" in b.sent[-1][1]
        assert b.docs == [(4, "The-Alchemist-rukovodstvo.pdf")]
        await tour.finish(b, 4, "ru", skipped=True)            # pressing an old button again
        assert len(b.docs) == 1
        names = [r["name"] for r in await db.pool().fetch("SELECT name FROM events WHERE user_id=4 ORDER BY id")]
        assert names.count("guide_auto") == 1 and "tour_done" in names
    asyncio.run(go())


@needs_db
def test_a_failed_guide_send_is_tried_again_later():
    async def go():
        db = await _db()
        await db.upsert_user(5, "A", None, "ar", None)
        b = Bot(fail_docs=1)
        assert not await tour.send_guide_once(b, 5, "ar")
        assert await db.pool().fetchval("SELECT guide_sent_at FROM users WHERE id=5") is None
        assert await tour.send_guide_once(b, 5, "ar")
        assert b.docs == [(5, "دليل-الخيميائي.pdf")]
    asyncio.run(go())


@needs_db
def test_catch_up_and_timer_send_the_guide_to_people_who_walked_away(monkeypatch):
    async def go():
        db = await _db()
        for uid in (6, 7, 8):
            await db.upsert_user(uid, "x", None, "en", None)
            await tour.claim(uid)
        await db.pool().execute("UPDATE users SET tour_at=now()-interval '20 minutes' WHERE id=6")
        await db.pool().execute("UPDATE users SET tour_at=now()-interval '5 days' WHERE id=7")   # too old
        b = Bot()
        assert await tour.catch_up(b) == 1 and b.docs[0][0] == 6       # 8 started just now: not yet
        monkeypatch.setattr(tour, "CATCH_UP_MINUTES", 0)
        tour.guide_later(b, 8, "en")
        tour.guide_later(b, 8, "en")                                    # one timer per person
        for _ in range(50):
            await asyncio.sleep(0.02)
            if len(b.docs) == 2:
                break
        assert [d[0] for d in b.docs] == [6, 8]
        # someone who pressed Cancel on the Russian notice gets nothing more
        await db.upsert_user(9, "x", None, "ru", None)
        await db.pool().execute("UPDATE users SET ru_declined_at=now(), tour_at=now()-interval '20 minutes' WHERE id=9")
        assert await tour.catch_up(b) == 0
    asyncio.run(go())
