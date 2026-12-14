"""Language files for the Mini App: every language has the same keys and shapes, and every key the app asks for exists."""
import json
import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
LANGS = ["ar", "en"]


def _load(lang):
    return json.loads((WEB / "i18n" / f"{lang}.json").read_text(encoding="utf-8"))


def _shape(v):
    if isinstance(v, list):
        return ("list", len(v))
    if isinstance(v, dict):
        return ("dict", tuple(sorted(v)))
    return ("str",)


def test_language_files_match_arabic():
    base = _load("ar")
    for lang in LANGS[1:]:
        other = _load(lang)
        assert set(other) == set(base), f"{lang}: missing {set(base) - set(other)}, extra {set(other) - set(base)}"
        for k, v in base.items():
            assert _shape(other[k]) == _shape(v), f"{lang}.{k} has a different shape"


def test_no_empty_strings():
    for lang in LANGS:
        for k, v in _load(lang).items():
            if isinstance(v, str):
                assert v.strip() or k in {"tagline"}, f"{lang}.{k} is empty"


def test_every_key_used_in_app_exists():
    app = (WEB / "app.js").read_text(encoding="utf-8")
    used = set(re.findall(r'\bTM?\("([a-z0-9_]+)"\s*[,)]', app))
    ar = _load("ar")
    missing = sorted(k for k in used if k not in ar)
    assert not missing, f"keys used in app.js but not in ar.json: {missing}"


def test_data_t_keys_in_index_exist():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    ar = _load("ar")
    missing = sorted(k for k in re.findall(r'data-t="([a-z0-9_]+)"', html) if k not in ar)
    assert not missing, missing


def test_boot_lines_match_files():
    """BOOT in app.js must say the same as the language files, so the first screen never disagrees with the rest."""
    app = (WEB / "app.js").read_text(encoding="utf-8")
    for lang in LANGS:
        block = re.search(rf"^\s+{lang}: (\{{.*\}}),$", app, re.M).group(1)
        boot = json.loads(re.sub(r"(\{ |, )([a-z_]+): ", r'\1"\2": ', block))
        data = _load(lang)
        for k, v in boot.items():
            assert data[k] == v, f"BOOT.{lang}.{k} differs from {lang}.json"


def test_app_carries_no_dictionary():
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "const I18N = {};" in app
    assert len(app.encode()) < 150_000


def test_arabic_isolates_commands_and_handles():
    """A /command or @handle inside Arabic text must sit in its own direction run, or it shows as "paysupport/"."""
    bad = []
    for k, v in _load("ar").items():
        for t in (v if isinstance(v, list) else v.values() if isinstance(v, dict) else [v]):
            if isinstance(t, str):
                for m in re.finditer(r"(?<![\w/<⁦])(/[a-z]{3,}|@\w+)", t):
                    bad.append(f"{k}: {m.group(1)}")
    assert not bad, bad
