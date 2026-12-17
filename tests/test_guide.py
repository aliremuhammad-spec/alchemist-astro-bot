"""The user guide PDF: built files, matching content in both languages, and the ways people ask for it."""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import guide
from app.guide.content import GUIDE

ROOT = Path(__file__).resolve().parent.parent


def run(coro):
    return asyncio.run(coro)


class DocBot:
    def __init__(self, fail_file_id: bool = False):
        self.docs: list[tuple[int, object, str]] = []
        self.fail_file_id = fail_file_id

    async def send_document(self, chat_id, document, caption=None, **kw):
        if isinstance(document, str) and self.fail_file_id:
            raise RuntimeError("wrong file identifier")
        self.docs.append((chat_id, document, caption))
        return SimpleNamespace(document=SimpleNamespace(file_id=f"FID-{len(self.docs)}"))


@pytest.fixture(autouse=True)
def _clear_cache():
    guide._file_ids.clear()
    yield
    guide._file_ids.clear()


@pytest.mark.parametrize("lang", guide.LANGS)
def test_prebuilt_pdf_is_committed(lang):
    p = guide.pdf_path(lang)
    assert p.exists(), "run python scripts/build_guide.py"
    data = p.read_bytes()
    assert data[:5] == b"%PDF-" and 200_000 < len(data) < 5_000_000   # within Telegram's 50 MB and quick to send


def test_both_languages_cover_the_same_ground():
    ar, en = GUIDE["ar"], GUIDE["en"]
    assert len(ar["sections"]) == len(en["sections"])
    for a, e in zip(ar["sections"], en["sections"]):
        assert bool(a.get("premium")) == bool(e.get("premium"))
        assert len(a.get("steps", [])) == len(e.get("steps", []))
    assert [c[0] for c in ar["commands"]] == [c[0] for c in en["commands"]]


def test_every_screenshot_exists():
    for lang in guide.LANGS:
        for s in GUIDE[lang]["sections"]:
            for shot in s.get("shots", []):
                assert (guide.SHOTS / f"{lang}_{shot}.jpg").exists() or (guide.SHOTS / f"ar_{shot}.jpg").exists(), (lang, shot)


def test_guide_commands_are_real_bot_commands():
    from app.main import COMMANDS
    menu = {c for lang in COMMANDS.values() for c, _ in lang}
    assert "guide" in menu
    handlers = (ROOT / "app" / "bot" / "handlers.py").read_text(encoding="utf-8")
    for c in GUIDE["en"]["commands"]:
        name = c[0].lstrip("/")
        assert f'Command("{name}"' in handlers or f"Command('{name}'" in handlers or name == "start", name


def test_arabic_commands_render_left_to_right():
    html = guide.build_html("ar")
    # a bare "/month" in Arabic text shows as "month/"; every command must sit in its own LTR run
    text = re.sub(r'<span class="ltr">⁦/[a-z]+⁩</span>', "", html)
    assert not re.search(r"[؀-ۿ][^<>/]{0,40}(?<![\w<\"'=])/[a-z]{3,}\b", text)


def test_send_uploads_once_then_reuses_file_id():
    b = DocBot()
    run(guide.send(b, 7, "en"))
    run(guide.send(b, 8, "en"))
    first, second = b.docs
    assert first[1].filename == "The-Alchemist-guide.pdf" and "user guide" in first[2]
    assert second[1] == "FID-1"


def test_send_falls_back_to_upload_when_file_id_is_stale():
    guide._file_ids["ar"] = "OLD"
    b = DocBot(fail_file_id=True)
    run(guide.send(b, 9, "ar"))
    assert b.docs[0][1].filename.endswith(".pdf") and "دليل" in b.docs[0][2]


def test_unknown_language_gets_arabic():
    b = DocBot()
    run(guide.send(b, 1, "fr"))
    assert b.docs[0][1].filename == guide.filename("ar")
    run(guide.send(b, 1, "kk"))                       # Kazakh and Russian readers get the English guide
    assert b.docs[1][1].filename == guide.filename("en")


def test_mini_app_has_guide_button_and_strings():
    app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    assert 'id="guide-btn"' in app and 'post("/api/guide"' in app
    for lang in guide.LANGS:
        d = json.loads((ROOT / "web" / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))
        assert all(d.get(k) for k in ("guide_h", "guide_sub", "guide_sent"))


def test_api_sends_guide_in_requested_language(monkeypatch):
    from app import api, db, ratelimit
    events = []

    async def ev(uid, name, *a, **k):
        events.append((uid, name))
    monkeypatch.setattr(db, "event", ev)
    ratelimit._hits.clear()
    b = DocBot()
    req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bot=b)))
    user = {"id": 4242, "lang": "ar"}
    assert run(api.send_guide(req, {"lang": "en"}, user)) == {"ok": True}
    assert b.docs[0][0] == 4242 and b.docs[0][1].filename == "The-Alchemist-guide.pdf"
    assert events == [(4242, "guide_sent")]
    run(api.send_guide(req, {}, user))          # no lang: the saved one
    assert b.docs[1][1].filename == guide.filename("ar")


def test_api_guide_is_rate_limited(monkeypatch):
    from fastapi import HTTPException
    from app import api, db, ratelimit

    async def ev(*a, **k):
        pass
    monkeypatch.setattr(db, "event", ev)
    ratelimit._hits.clear()
    req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bot=DocBot())))
    user = {"id": 5151, "lang": "en"}
    n, _ = ratelimit.LIMITS["guide"]
    for _ in range(n):
        run(api.send_guide(req, {}, user))
    with pytest.raises(HTTPException) as e:
        run(api.send_guide(req, {}, user))
    assert e.value.status_code == 429


@pytest.mark.skipif(not __import__("os").getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")
def test_guide_command_uses_language_saved_in_app():
    from tests.test_ops import add_user, fresh_db
    from app.bot import handlers

    async def go():
        db = await fresh_db()
        await add_user(db, 301, "en")
        b = DocBot()
        msg = lambda uid, code: SimpleNamespace(from_user=SimpleNamespace(id=uid, language_code=code), chat=SimpleNamespace(id=uid))
        await handlers.cmd_guide(msg(301, "ar"), b)     # saved English beats an Arabic Telegram
        await handlers.cmd_guide(msg(302, "en"), b)     # not saved yet: Telegram's language
        await handlers.cmd_guide(msg(303, "ar"), b)
        await db.pool().close()
        return [(d[0], d[2]) for d in b.docs]
    assert run(go()) == [(301, guide.CAPTION["en"]), (302, guide.CAPTION["en"]), (303, guide.CAPTION["ar"])]
