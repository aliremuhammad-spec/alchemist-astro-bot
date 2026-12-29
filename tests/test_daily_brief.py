"""The short daily message, no slow planet twice, and the reminder for people who are not subscribed."""
import asyncio
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import forecasts as F
from app.astro import transits as T
from app.astro.names import SIGN_KEYS
from app.langs import LANGS

MD = (Path(__file__).parent / "fixtures" / "daily-forecast.md").read_text(encoding="utf-8")
db_only = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")


def _day(d, general, love="حب {k}. مشترك للكل.", advice="نصيحة {k}.", overview=()):
    return {"format": "md", "date": d, "overview": list(overview), "signs": {k: {"parts": [
        {"k": "general", "label": "عامة", "text": general.format(k=k)}, {"k": "love", "label": "عاطفية", "text": love.format(k=k)},
        {"k": "money", "label": "مالية", "text": f"مصاري {k}."}, {"k": "advice", "label": "نصيحة اليوم", "text": advice.format(k=k)}]} for k in SIGN_KEYS}}


def test_slow_planets_are_known_in_four_languages():
    for s in ("زحل ببيتك", "وزحل مباشر", "Saturn in Aries", "Сатурна в доме", "Плутоном", "أورانوس راجع", "Нептун 1-үйде"):
        assert F.slow_in(s), s
    for s in ("القمر بالحمل", "رحلة وزحمة", "The Moon", "Луна и Венера", "Ураниум"):
        assert not F.slow_in(s), s


def test_a_week_does_not_repeat_itself():
    old = _day("2026-12-28", "زحل ببيتك رقم 1. القمر بالأسد.", overview=["زحل عند 8.2° بالحمل.", "القمر بالأسد."])
    new = _day("2026-12-29", "زحل ببيتك رقم 1. القمر بيسدّس زحل الساعة 15:22. القمر بالعذراء. القمر بالأسد.", overview=["زحل عند 8.3° بالحمل.", "القمر بالعذراء."])
    d = F.fresh(new, [old])
    assert d["signs"]["leo"]["parts"][0]["text"] == "القمر بيسدّس زحل الساعة 15:22. القمر بالعذراء." and d["overview"] == ["القمر بالعذراء."]
    assert all(p["text"] for s in d["signs"].values() for p in s["parts"])                # nothing is left empty
    assert new["signs"]["leo"]["parts"][0]["text"].startswith("زحل") and F.fresh(new, []) is new
    only = F.fresh(_day("2026-12-29", "زحل ببيتك رقم 1."), [old]); assert only["signs"]["leo"]["parts"][0]["text"]


def test_brief_is_short_and_about_this_sign():
    d = _day("2026-12-29", "القمر ببيتك رقم 3 لكل الأبراج. جملة {k} الخاصة. زحل ثقيل على {k}.")
    b = F.daily_brief_html(d, "leo", "ar", "Asia/Damascus")
    assert b == "🌗 جملة leo الخاصة.\n\n💞 حب leo.\n\n🗝 نصيحة leo."
    real = next(iter(F.parse_daily_md(MD).values()))
    for k in SIGN_KEYS:
        t = F.daily_brief_html(real, k, "ar", "Asia/Damascus")
        assert 60 < len(t) < 900 and len(t) < len(F.daily_sign_html(real, k, "ar", "Asia/Damascus")) / 2 and not F.slow_in(t)
    assert F.daily_brief_html({"signs": {"leo": {"ar": "يوم <حلو>. وتاني."}}}, "leo", "ar", "UTC")


def test_message_and_button_in_every_language():
    from app import scheduler
    d = _day("2026-12-29", "جملة {k}.")
    seen = set()
    for lang in LANGS:
        msgs = scheduler.user_messages(lang, 4, date(2026, 12, 29), d, "Asia/Damascus")
        b = scheduler.daily_keyboard(lang, date(2026, 12, 29)).inline_keyboard[0][0]
        assert len(msgs) == 1 and len(msgs[0]) < 700 and b.web_app.url.endswith("?src=daily&d=2026-12-29#daily")
        seen.add((b.text, msgs[0].split("\n\n")[-1]))
    assert len(seen) == 4


def _hit(i, body, score, exact=None):
    return {"id": i, "kind": "aspect", "body": body, "target": "venus", "score": score, "exact": exact, "_w": (0.0, 0, T.jd(datetime(2026, 12, 29, tzinfo=timezone.utc)))}


def test_weekly_slow_transit_is_news_once():
    hits = lambda ex=None: [_hit("sat", "saturn", 9, ex), _hit("plu", "pluto", 8), _hit("ura", "uranus", 7), _hit("ven", "venus", 5), _hit("mar", "mars", 4)]   # noqa: E731
    ids = lambda x: [h["id"] for h in x]                                                          # noqa: E731
    first = T.pick_western(hits()); assert ids(first) == ["sat", "plu", "ven", "mar"]            # two slow ones at most
    again = T.pick_western(hits(), {"sat", "plu"}); assert ids(again) == ["ura", "ven", "mar"]
    assert ids(T.still_running(hits(), {"sat", "plu"}, again)) == ["sat", "plu"]
    assert ids(T.pick_western(hits("2026-12-30T00:00:00+00:00"), {"sat", "plu"}))[0] == "sat"    # exact this week: news again
    assert ids(T.pick_western([_hit("sat", "saturn", 9)], {"sat"})) == ["sat"]                    # never an empty forecast


# ───────────── the reminder, against PostgreSQL ─────────────

class Bot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, reply_markup=None, **kw):
        self.sent.append((chat_id, text, reply_markup))


def _btn(kb):
    return [b.callback_data for row in kb.inline_keyboard for b in row]


@db_only
def test_reminder_who_when_and_one_tap(monkeypatch):
    from tests.test_ops import fresh_db, run

    async def go():
        db = await fresh_db()
        from app import dailynudge as N, scheduler
        monkeypatch.setattr(N, "_local_hour_ok", lambda tz: True)
        q = db.pool()
        #         chart    subscribed  old enough
        people = {1: "ar", 2: "en", 3: "ru", 4: "kk", 5: "ar", 6: "ar", 7: "ru", 8: "ar", 9: "ar"}
        for i, lang in people.items():
            await q.execute("INSERT INTO users(id,first_name,lang,created_at,ru_ack_at) VALUES($1,'x',$2,now()-interval '9 days',$3)", i, lang, datetime.now(timezone.utc) if i == 3 else None)
        await q.execute("INSERT INTO profiles(user_id,name,birth_date,lat,lng,tz,is_main) SELECT i,'me','1996-03-14',33.5,36.3,'Asia/Damascus',TRUE FROM unnest(ARRAY[1,3,5]) i")
        await q.execute("INSERT INTO daily_prefs(user_id,subscribed,tz,sign,send_time) VALUES(5,TRUE,'Asia/Damascus',1,'08:00'),(9,FALSE,'Asia/Dubai',7,'06:30')")
        await q.execute("UPDATE users SET created_at=now() WHERE id=6")                  # joined today
        await q.execute("UPDATE users SET donate_nudged_at=now() WHERE id=8")            # got another reminder today
        b = Bot()
        assert await N.send_nudges(b) == 0 and not b.sent                                 # a day of notice for the admin first
        await db.kv_set("daily_nudge_from", "2026-01-01T00:00:00+00:00")
        assert await N.send_nudges(b) == 5 and sorted(x[0] for x in b.sent) == [1, 2, 3, 4, 9]      # 5 subscribed, 7 did not confirm the notice
        kb = {x[0]: _btn(x[2]) for x in b.sent}
        assert kb[1] == ["dn:on", "dn:off"] and len(kb[2]) == 13 and kb[9] == ["dn:on", "dn:off"]
        assert await N.send_nudges(b) == 0                                                # not twice
        await q.execute("UPDATE users SET daily_nudged_at=now()-interval '5 days 1 hour'")
        assert sorted(r["id"] for r in await N.candidates()) == [2, 4]                    # odd ids wait six days
        await q.execute("UPDATE users SET daily_nudged_at=now()-interval '6 days 1 hour'"); n0 = b.sent[0][1]
        await N.send_nudges(b); assert next(x[1] for x in b.sent[5:] if x[0] == b.sent[0][0]) != n0      # another text each time

        said, marks = [], []

        async def answer(t=None, **k): pass
        async def reply(t, reply_markup=None): said.append((t, reply_markup))
        async def edit(reply_markup=None): marks.append(reply_markup)
        tap = lambda uid, data: N.cb(SimpleNamespace(data=data, from_user=SimpleNamespace(id=uid, language_code="ar"), answer=answer, message=SimpleNamespace(answer=reply, edit_reply_markup=edit)))   # noqa: E731
        await tap(1, "dn:on"); r = await q.fetchrow("SELECT * FROM daily_prefs WHERE user_id=1")
        assert r["subscribed"] and r["follow_main"] and r["sign"] == 11 and r["tz"] == "Asia/Damascus" and "08:00" in said[-1][0] and "الحوت" in said[-1][0]
        await tap(4, "dn:s:3"); r = await q.fetchrow("SELECT * FROM daily_prefs WHERE user_id=4"); assert r["subscribed"] and r["sign"] == 3 and not r["follow_main"] and r["tz"] == "Asia/Almaty"
        await tap(9, "dn:on"); r = await q.fetchrow("SELECT * FROM daily_prefs WHERE user_id=9"); assert r["subscribed"] and (r["sign"], r["send_time"], r["tz"]) == (7, "06:30", "Asia/Dubai")      # what they had
        await tap(2, "dn:on"); assert not await q.fetchval("SELECT 1 FROM daily_prefs WHERE user_id=2") and len(_btn(marks[-1])) == 13       # no chart: asks for the sign
        await tap(2, "dn:s:99"); assert not await q.fetchval("SELECT 1 FROM daily_prefs WHERE user_id=2")
        await tap(2, "dn:off"); await q.execute("UPDATE users SET daily_nudged_at=NULL"); assert 2 not in [r["id"] for r in await N.candidates()] and scheduler._sched["dirty"]
        await db.kv_set("daily_nudge", "off"); assert await N.send_nudges(b) == 0
        await db.close()
    run(go())


@db_only
def test_readers_get_the_filtered_day():
    from tests.test_ops import fresh_db, run

    async def go():
        db = await fresh_db()
        from app import content
        content._fresh_cache.clear()
        for d, g in ((28, "زحل ببيتك رقم 1. قديمة."), (29, "زحل ببيتك رقم 1. جديدة {k}.")):
            await db.pool().execute("INSERT INTO content_daily(day,data) VALUES($1,$2::jsonb)", date(2026, 12, d), json.dumps(_day(f"2026-12-{d}", g)))
        t = (await content.daily_fresh(date(2026, 12, 29)))["signs"]["leo"]["parts"][0]["text"]
        assert t == "جديدة leo." and (await content.daily_for(date(2026, 12, 29)))["signs"]["leo"]["parts"][0]["text"].startswith("زحل")
        assert await content.daily_fresh(date(2026, 12, 30)) is None
        content._fresh_cache.clear(); await db.close()
    run(go())


def test_static_versions_were_bumped():
    """A changed file under an old ?v= stays hidden behind the phone's cache (it happened on 28 Dec)."""
    web = Path(__file__).resolve().parent.parent / "web"
    app = (web / "app.js").read_text(encoding="utf-8")
    assert int(re.search(r"I18N_V = (\d+)", app)[1]) >= 12 and int(re.search(r"admin\.js\?v=(\d+)", app)[1]) >= 5
