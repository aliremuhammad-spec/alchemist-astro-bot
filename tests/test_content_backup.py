"""The dashboard button that sends the interpretation databases to the admin."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest


def _payload(name, entries):
    return {"meta": {"name": name, "version": "9"}, "reference": {"notes": {"a": 1}}, "entries": entries}


def _e(i, category="planet_in_sign", **kw):
    t = {"title": f"عنوان {i}", "summary": "s", "text": "نص", "advice": "a"}
    return {"id": f"e{i}", "system": "western", "category": category, "k1": "sun", "k2": str(i), "k3": None,
            "tone": "neutral", "ar": t, "en": t, "ru": t, "extra": {"possible": True}, **kw}


@pytest.fixture
def stores():
    from app import interp
    keep = {k: (dict(s.index), dict(s.meta), dict(s.reference)) for k, s in interp.STORES.items()}
    for s in interp.STORES.values():
        s.index.clear(), s.meta.clear(), s.reference.clear()
    yield interp
    for k, s in interp.STORES.items():
        for d, old in zip((s.index, s.meta, s.reference), keep[k]):
            d.clear(), d.update(old)


def test_export_can_be_uploaded_again(stores):
    interp = stores
    interp.natal.load_payload(_payload("Astro Interpretation Database", [_e(1), _e(2)]))
    before = dict(interp.natal.index)
    back = interp.parse_upload(interp.natal.export_gz(), "x.json.gz")
    assert interp.kind_of(back) == "natal" and len(back["entries"]) == 2
    assert back["meta"]["version"] == "9" and back["reference"] == {"notes": {"a": 1}}
    interp.natal.load_payload(back)
    assert interp.natal.index == before


def test_each_loaded_database_goes_to_the_asking_admin_only(stores):
    from app import backup
    interp = stores
    interp.natal.load_payload(_payload("Astro Interpretation Database", [_e(1)]))
    interp.acg.load_payload(_payload("astrocartography lines", [_e(1, "acg_line")]))
    calls = []

    class Bot:
        async def send_document(self, chat_id, doc, **kw):
            calls.append((chat_id, doc.filename))
            return SimpleNamespace(message_id=1)
    assert asyncio.run(backup.send_content(Bot(), 77)) == {"natal": 1, "acg": 1}
    assert [c for c, _ in calls] == [77, 77]
    assert [f.split("-")[2] for _, f in calls] == ["natal", "acg"]


def test_endpoint_is_admin_only():
    from app import admin
    r = next(r for r in admin.router.routes if r.path.endswith("/backup/content"))
    assert any(d.call is admin.admin_user for d in r.dependant.dependencies)
