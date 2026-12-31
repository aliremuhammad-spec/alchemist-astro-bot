"""The daily card: scores from the sky, the line, the picture, who may fetch it, sharing and what it brings."""
import json
import os
import re
import xml.dom.minidom
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import card as C, forecasts as F
from app.astro import dayscore as D
from app.astro.names import SIGN_KEYS, SIGNS
from app.langs import LANGS

MD = (Path(__file__).parent / "fixtures" / "daily-forecast.md").read_text(encoding="utf-8")
db_only = pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")


def _day(d, advice="نصيحة {k} لليوم.", general="كلام {k} العام."):
    return {"format": "md", "date": d, "overview": [], "signs": {k: {"parts": [
        {"k": "general", "label": "عامة", "text": general.format(k=k)}, {"k": "advice", "label": "نصيحة اليوم", "text": advice.format(k=k)}]} for k in SIGN_KEYS}}


def test_scores_are_the_sky_not_chance():
    d = date(2026, 12, 29)
    one = [D.scores(d, s) for s in range(12)]
    D._sky.cache_clear()
    assert one == [D.scores(d, s) for s in range(12)] and all(3 <= v <= 10 for x in one for v in x.values())
    sky = D._sky(d)[4]                                        # Moon and Mars in Virgo, Venus in Scorpio that day
    assert [int(sky[p] // 30) for p in ("moon", "mars", "venus")] == [5, 5, 7]
    assert one[5]["energy"] >= 9 and one[7]["love"] >= 8 and one[6]["energy"] <= 5
    assert all(max(w, key=w.get) == "moon" for w in D.WEIGHT.values())        # Ali: the Moon weighs the most
    days = [d + timedelta(days=i) for i in range(45)]
    for a in D.AREAS:
        rows = [[D.scores(x, s)[a] for x in days] for s in range(12)]
        assert sum(r[i] != r[i + 1] for r in rows for i in range(44)) / (12 * 44) > .5     # it moves from day to day
        assert all(len({r[i] for r in rows}) >= 3 for i in range(45))                      # and between signs


def test_line_stands_on_its_own():
    d = _day("2026-12-29"); assert C.line_for(d, 4, "ar") == "نصيحة leo لليوم"
    d = _day("2026-12-29", advice="اتصل الساعة 17:40 مع {k}."); assert C.line_for(d, 4, "ar") == "كلام leo العام"        # no clock on a card that travels
    d = _day("2026-12-29", advice="زحل ثقيل على {k}."); assert C.line_for(d, 4, "ar") == "كلام leo العام"
    real = next(iter(F.parse_daily_md(MD).values()))
    lines = [C.line_for(real, s, "ar") for s in range(12)]
    assert all(lines) and not any(re.search(r"\d:\d\d|\*", x) for x in lines)
    assert C.line_for({"signs": {"leo": {"ar": "يوم <b>حلو</b>. وتاني."}}}, 4, "ar") == "يوم حلو"


def test_every_card_is_whole_in_every_language():
    long = {"ar": "خلّي طموح النهار شي واحد مخلّص بدل تلاتة مبلّشين وما تنسى ترتاح شوي قبل ما تكمّل الباقي من الشغل",
            "en": "Let the day's ambition be one finished thing rather than three started ones and rest before the next",
            "ru": "Пусть амбиция дня будет одним законченным делом, а не тремя начатыми, и отдохни перед следующим",
            "kk": "Күннің амбициясы үш басталған іс емес, бір біткен іс болсын, келесі істің алдында демалып алыңыз"}
    for lang in LANGS:
        for sign in range(12):
            for shape in C.SHAPES:
                for line in (long[lang], "نعم" if lang == "ar" else "OK"):
                    svg = C.card_svg(date(2026, 12, 29), sign, lang, shape, line, {"love": 3, "work": 6, "energy": 10})
                    xml.dom.minidom.parseString(svg)
                    said = re.sub(r"[\u200f]", "", " ".join(re.findall(r"<text[^>]*>([^<]*)<", svg)))
                    assert SIGNS[lang][sign] in said and all(w in said for w in C.LABEL[lang]) and "@" in said
                    for m in re.finditer(r'<text x="([\d.]+)" y="([\d.]+)" text-anchor="(\w+)" font-family="([^"]+)"[^>]*font-size="([\d.]+)"[^>]*>([^<]*)<', svg):
                        x, y, anchor, fam, size, s = float(m[1]), float(m[2]), m[3], m[4], float(m[5]), m[6].replace("\u200f", "")
                        w = C.width(C.html.unescape(s), size, "kufi" if fam == "Reem Kufi" else "plex")
                        left = x - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
                        assert left >= 60 and left + w <= 1022, (lang, sign, shape, s)
                        assert y < 1080 if shape == "post" else 270 < y - size * .8 and y < 1590, (lang, sign, s)      # clear of Instagram's own bars


def test_text_wraps_evenly():
    rows = C.wrap("one two three four five six", 80, 520, 3); assert " ".join(rows) == "one two three four five six" and len(rows[-1].split()) > 1
    assert C.wrap("extraordinarily", 200, 300, 3) is None


def test_link_brings_the_sharer_an_invite():
    from app.referral import inviter_from
    assert C.link(8449364055).endswith("?start=dc8449364055") and inviter_from("dc8449364055") == 8449364055
    from app.admin import _source
    assert _source("dc8449364055") == {"kind": "card", "raw": "dc8449364055", "ref": 8449364055} and _source("bc8449364055")["kind"] == "best_city"


class Bot:
    def __init__(self):
        self.sent, self.prepared = [], []

    async def send_photo(self, uid, photo, caption=None, reply_markup=None):
        self.sent.append((uid, photo, caption, reply_markup))
        return SimpleNamespace(photo=[SimpleNamespace(file_id="small"), SimpleNamespace(file_id="FILE")])

    async def send_chat_action(self, *a): pass

    async def save_prepared_inline_message(self, **k):
        self.prepared.append(k); return SimpleNamespace(id="PREP")


@db_only
def test_from_the_button_to_the_new_user(monkeypatch, tmp_path):
    from tests.test_ops import fresh_db, run

    async def go():
        db = await fresh_db()
        from app import content, referral, scheduler
        from app.bot import inline
        monkeypatch.setattr(C, "DIR", tmp_path); drawn = []
        monkeypatch.setattr(C, "render", lambda svg: drawn.append(svg) or b"JPEG")
        monkeypatch.setattr(C, "settings", replace(C.settings, public_url="https://bot.example", default_tz="UTC"))
        content._fresh_cache.clear(); inline._user_cache.clear(); C._specs.clear(); C._seen.clear()
        q, today = db.pool(), datetime.now(timezone.utc).date()
        await q.execute("INSERT INTO users(id,first_name,lang,created_at,tz) VALUES(1001,'a','ar',now()-interval '9 days','UTC')")
        await q.execute("INSERT INTO daily_prefs(user_id,subscribed,tz,sign,send_time) VALUES(1001,TRUE,'UTC',7,'08:00')")
        said = []

        async def answer(t=None, **k): said.append(t)
        tap = lambda b, data: C.cb(SimpleNamespace(data=data, from_user=SimpleNamespace(id=1001, language_code="ar"), answer=answer), b)     # noqa: E731
        b = Bot()
        await tap(b, f"card:{today}:7"); assert not b.sent and said == [C.t("ar", "card_none")]          # no forecast, no card
        await q.execute("INSERT INTO content_daily(day,data) VALUES($1,$2::jsonb)", today, json.dumps(_day(today.isoformat())))
        content._fresh_cache.clear()

        kb = scheduler.daily_keyboard("ar", today, 7).inline_keyboard
        assert kb[1][0].callback_data == f"card:{today}:7" and len(scheduler.daily_keyboard("ar", today).inline_keyboard) == 2
        await tap(b, kb[1][0].callback_data); await tap(b, kb[1][0].callback_data)
        assert len(drawn) == 1 and b.sent[1][1] == "FILE" and "start=dc1001" in b.sent[0][2] and "العقرب" in b.sent[0][2]        # drawn and uploaded once
        assert b.sent[0][3].inline_keyboard[0][0].switch_inline_query == "card" and b.sent[0][3].inline_keyboard[1][0].web_app.url.endswith("?src=card&s=7#daily")
        await tap(b, f"card:{today - timedelta(days=9)}:7"); await tap(b, "card:zz"); assert len(b.sent) == 2

        res, personal, _ = await inline.build("card", 1001, "ar")
        assert personal and res[0].photo_file_id == "FILE" and res[0].reply_markup.inline_keyboard[0][0].url.endswith("dc1001")
        assert (await inline.build("card", 5, "ar"))[0] == []                                           # somebody we know nothing about

        user = {"id": 1001, "lang": "ar"}
        r = await C.card_today(4, "UTC", "ar", user); assert r["available"] and r["story"].startswith(f"https://bot.example/card/{today}/leo-ar-story.jpg?v=") and "1001" not in r["story"]
        await C.card_today(4, "UTC", "ar", user)
        req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bot=b)), client=SimpleNamespace(host="1.1.1.1"))
        assert (await C.card_share(C.ShareIn(sign=4, how="chat", tz="UTC"), req, user))["prepared_id"] == "PREP"
        assert b.prepared[0]["result"].photo_url == r["story"]
        await C.card_share(C.ShareIn(sign=4, how="story"), req, user)

        v = r["story"].split("v=")[1]
        f = await C.card_file(today, "leo-ar-story.jpg", req, v, 1); assert "attachment" in f.headers["content-disposition"] and "86400" in f.headers["cache-control"]
        for day, name in ((today - timedelta(days=9), "leo-ar-story.jpg"), (today + timedelta(days=1), "leo-ar-story.jpg"), (today, "leo-xx-story.jpg"), (today, "../secret.jpg")):
            with pytest.raises(C.HTTPException):
                await C.card_file(day, name, req)

        # a friend taps the link
        await q.execute("INSERT INTO users(id,first_name,lang,start_param) VALUES(2002,'b','ar','dc1001')")
        assert await referral.attach(2002, "dc1001") and await q.fetchval("SELECT inviter_id FROM referrals WHERE invitee_id=2002") == 1001
        out = []

        async def reply(t, reply_markup=None): out.append((t, reply_markup))
        m = SimpleNamespace(answer=reply)
        await C.landing(m, 2002, "ar"); btns = [x.callback_data for row in out[0][1].inline_keyboard for x in row]; assert btns == [f"dn:s:{i}" for i in range(12)]
        await C.landing(m, 1001, "ar"); assert out[1][1].inline_keyboard[0][0].callback_data == f"card:{today}:7"
        await q.execute("INSERT INTO daily_prefs(user_id,subscribed,tz,sign,send_time) VALUES(2002,TRUE,'UTC',3,'08:00')")
        t = await C.totals(); assert (t["views"], t["shares"], t["joined"], t["subscribed"]) == (1, 2, 1, 1) and t["how"] == {"chat": 1, "story": 1}

        assert await C.warm(0) == 1 and await C.warm(0) == 0                                            # 7 is drawn already, 3 was not
        (tmp_path / "2020-01-01-1-ar-story-x.jpg").write_text("x"); C.prune(today); assert not list(tmp_path.glob("2020*"))
        await db.close()
    run(go())


def test_welcome_has_four_doors_and_the_rest_behind_more():
    from app.bot.handlers import main_keyboard, more_keyboard
    from app.bot.texts import t
    for lang in ("ar", "en", "ru", "kk"):
        rows = main_keyboard(lang).inline_keyboard
        urls = [b.web_app.url.split("/#")[-1] for r in rows for b in r if b.web_app]
        assert urls == ["daily", "chart", "synastry", "readings"] and rows[-1][0].callback_data == "menu:more"
        more = [b for r in more_keyboard(lang).inline_keyboard for b in r]
        assert more[-1].callback_data == "menu:main" and any(b.callback_data == "suggest" for b in more) and any("instagram" in (b.url or "") for b in more)
        assert len(t(lang, "welcome", name="A", founder="")) < 230


@db_only
def test_today_has_scores_without_a_forecast_and_sections_with_one(monkeypatch):
    from app import api, content
    from tests.test_ops import fresh_db, run

    async def go():
        db = await fresh_db()
        await db.upsert_user(901, "A", None, "en", None)
        user = dict(await db.pool().fetchrow("SELECT * FROM users WHERE id=901"))

        async def none(*a):
            return None
        monkeypatch.setattr(content, "daily_fresh", none)
        r = await api.daily_today(tz="Asia/Damascus", sign=3, lang="en", user=user)
        assert not r["available"] and set(r["scores"]) == {"love", "work", "energy"} and all(3 <= v <= 10 for v in r["scores"].values())

        async def some(day, lang):
            parts = [{"k": k, "label": k.title(), "text": f"{k} text for you."} for k in ("general", "love", "money", "career", "advice")]
            return {"format": "md", "date": day.isoformat(), "overview": [], "signs": {"cancer": {"parts": parts}}}
        monkeypatch.setattr(content, "daily_fresh", some)
        r = await api.daily_today(tz="Asia/Damascus", sign=3, lang="en", user=user)
        assert [p["k"] for p in r["parts"]] == ["general", "love", "money", "career", "advice"] and r["line"] == "advice text for you"
        await db.pool().execute("INSERT INTO profiles(user_id,name,birth_date,lat,lng,tz,is_main) VALUES(901,'A','1996-03-14',33.5,36.3,'Asia/Damascus',TRUE)")
        assert (await api.session(user=user))["sun_sign"] == 11
    run(go())


def test_the_sky_file_has_all_twelve_and_its_licence():
    import json
    from pathlib import Path
    web = Path(__file__).resolve().parents[1] / "web"
    d = json.loads((web / "sky.json").read_text())
    assert len(d["zodiac"]) == 12 and all(d["zodiac"]) and len(d["stars"]) % 3 == 0 and (web / "sky.json").stat().st_size < 40_000
    assert "Olaf Frohn" in (web / "sky.LICENSE.txt").read_text()
