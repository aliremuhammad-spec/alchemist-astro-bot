"""Natal and compatibility PDFs in Russian and Kazakh: labels, names and texts, with the fallback chain."""
import pytest

from app import interp
from app.astro import names
from app.astro.engine import BirthInput, compute
from app.astro.render import indian_svg
from app.report.builder import T, Report, cols
from app.report.links import footer_html
from app.report.synastry_report import CL, HOUSES_FALLBACK, L


def _chart():
    return compute(BirthInput("Т", 1999, 5, 11, 10, 45, True, 43.24, 76.89, "Asia/Almaty"))


def _load():
    interp.load_for_tests({"meta": {"disclaimer": {"ar": "د", "en": "d"}}, "entries": [
        {"id": "W.planet_in_sign.sun.taurus", "system": "western", "category": "planet_in_sign", "k1": "sun",
         "k2": "taurus", "k3": None, "tone": "neutral", "ar_title": "الشمس في الثور", "ar_summary": "ثبات",
         "ar_text": "نص", "en_title": "Sun in Taurus", "en_summary": "s", "en_text": "t",
         "ru_title": "Солнце в Тельце", "ru_summary": "Устойчивость", "ru_text": "Текст",
         "kk_title": "Күн Торпақта", "kk_text": "Мәтін", "extra": {}}]})


def test_name_tables_cover_four_languages():
    for table in (names.SIGNS, names.ELEMENTS, names.QUALITIES, names.VEDIC_SHORT):
        assert set(table) >= {"ar", "en", "ru", "kk"}
    assert names.sign_name(1, "kk") == "Торпақ" and names.sign_name(1, "ru") == "Телец"
    assert names.planet_name("venus", "kk") == "Шолпан" and names.planet_name("venus", "ar") == "الزهرة"
    assert names.aspect_name("trine", "ru") == "Трин" and names.dasha_name("rahu", "kk") == "Раху"
    assert names.nakshatra_name("Rohini", "ru") == "Рохини" and names.nakshatra_name("Rohini", "en") == "Rohini"
    assert names.sign_name(0, "fr") == "Aries"
    assert len(names.NAKSHATRAS_CYR) == len(names.NAKSHATRAS)


@pytest.mark.parametrize("table", [T, L, CL])
def test_label_tables_have_the_same_keys(table):
    for lang in ("ru", "kk"):
        assert set(table[lang]) - {"disc"} == set(table["en"]) - {"disc"}, lang
    assert len(HOUSES_FALLBACK["kk"]) == 12


@pytest.mark.parametrize("lang,label,title,summary,sign", [
    ("ru", "Отчёт по натальной карте", "Солнце в Тельце", "Устойчивость", "Телец"),
    ("kk", "Натал картаның есебі", "Күн Торпақта", "Устойчивость", "Торпақ"),  # kk summary falls back to ru
])
def test_natal_report_in_russian_and_kazakh(lang, label, title, summary, sign):
    _load()
    h = Report(_chart(), lang).html()
    assert label in h and title in h and summary in h and sign in h
    assert 'dir="ltr"' in h and f'lang="{lang}"' in h
    assert "Sun in Taurus" not in h and "Natal Chart Report" not in h
    assert T[lang]["disc"] in h  # the uploaded database has no disclaimer in this language


def test_footer_and_charts_follow_the_language():
    assert "Бот Алхимика" in footer_html("ru") and "Алхимик боты" in footer_html("kk")
    svg = indian_svg(_chart(), "south", "kk", "light")
    assert "Тоқты" in svg and "Асц" in svg


def test_long_entries_may_split_across_pages():
    assert cols(["<article>x</article>"]) == '<div class="cols"><article>x</article></div>'
    assert 'class="cols flow"' in cols(["<article>" + "я" * 1200 + "</article>"])


def test_admin_status_counts_entries_per_language():
    _load()
    st = interp.natal.status()
    assert st["entries"] == 1 and st["langs"] == {"ru": 1, "kk": 1}
