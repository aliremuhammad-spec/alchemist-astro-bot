"""Language files for the Mini App: every language has the same keys and shapes, and every key the app asks for exists."""
import json
import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
LANGS = ["ar", "en", "ru", "kk"]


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
    app = (WEB / "app.js").read_text(encoding="utf-8") + (WEB / "admin.js").read_text(encoding="utf-8")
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


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)


def _marks(s):
    return (sorted(re.findall(r"\{[a-z0-9_]+\}", s)), sorted(re.findall(r"</?[a-z]+", s)))


def test_translations_keep_placeholders_and_tags():
    """ru/kk were translated from English: every {placeholder} and HTML tag must survive."""
    en = _load("en")
    for lang in ("ru", "kk"):
        other = _load(lang)
        for k, v in en.items():
            for a, b in zip(_strings(v), _strings(other[k])):
                assert _marks(a) == _marks(b), f"{lang}.{k}: {b!r}"


def test_bot_messages_in_every_language():
    from app.bot import texts
    for lang in ("ru", "kk"):
        assert set(texts.T[lang]) == set(texts.T["en"]), lang
        for k, v in texts.T["en"].items():
            assert _marks(v) == _marks(texts.T[lang][k]), f"bot {lang}.{k}"
    assert texts.t("kk", "cancelled") != texts.t("en", "cancelled")


def test_language_fallback_chain():
    from app import langs
    assert langs.from_telegram("ru-RU") == "ru" and langs.from_telegram("kk") == "kk"
    assert langs.from_telegram(None) == "ar" and langs.from_telegram("de") == "en"
    d = {"ar": "ع", "en": "E", "ru": ""}
    assert langs.pick(d, "kk") == "E" and langs.pick(d, "ru") == "E" and langs.pick(d, "ar") == "ع"
    assert langs.pick({"ar": "ع", "ru": "Р"}, "kk") == "Р"
    assert langs.base("kk") == "en" and langs.base("ar") == "ar"


def test_bot_menus_fit_telegram_limits():
    from app import main
    for code, items in main.COMMANDS.items():
        assert [c for c, _ in items] == [c for c, _ in main.COMMANDS["ar"]], code
        assert all(1 <= len(d) <= 256 for _, d in items), code
    for code, d in main.DESCRIPTIONS.items():
        assert len(d["long"]) <= 512 and len(d["short"]) <= 120, (code, len(d["long"]), len(d["short"]))


def test_policy_pages_in_four_languages():
    from app import main
    html = main._doc_html("PRIVACY.md", "x")
    for code in ("ar", "en", "ru", "kk"):
        assert f'id="{code}"' in html
    assert html.count("<h2>") >= 4 * 13


def test_interp_rows_carry_ru_kk_when_present():
    from app.interp import _row_to_data
    from app.langs import pick
    flat = {"ar_title": "ع", "en_title": "E", "ru_title": "Р", "kk_title": None}
    d = _row_to_data(flat)
    assert d["ru"]["title"] == "Р" and "kk" not in d
    assert pick(d, "kk")["title"] == "Р" and pick(d, "ar")["title"] == "ع"
    nested = _row_to_data({"ar": {"title": "ع"}, "en": {"title": "E"}, "kk": {"title": "Қ"}})
    assert pick(nested, "kk")["title"] == "Қ" and pick(nested, "ru")["title"] == "E"
