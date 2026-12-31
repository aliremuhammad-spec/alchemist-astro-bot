import hashlib
import hmac
import json
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import pytest

from app.astro.engine import BirthInput, compute, nakshatra_of, vimshottari
from app.auth import validate_init_data
from app.content import parse_daily
from app.scheduler import digest_messages

TOKEN = "123456:TEST"


def signed(user_id=42, age=0, token=TOKEN, tamper=False):
    data = {"auth_date": str(int(time.time()) - age), "query_id": "q",
            "user": json.dumps({"id": user_id, "first_name": "A"})}
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    data["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if tamper:
        data["user"] = json.dumps({"id": 999, "first_name": "A"})
    return urlencode(data)


def test_initdata_valid():
    assert validate_init_data(signed(), TOKEN)["user"]["id"] == 42


@pytest.mark.parametrize("kw", [{"tamper": True}, {"age": 2 * 86400}, {"token": "999:OTHER"}])
def test_initdata_rejects(kw):
    with pytest.raises(ValueError):
        validate_init_data(signed(**kw), TOKEN)


def _signs(v="x"):
    keys = ["aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio",
            "sagittarius", "capricorn", "aquarius", "pisces"]
    return {k: v for k in keys}


def test_parse_daily_shapes():
    d = date(2026, 12, 1)
    assert d in parse_daily({"date": "2026-12-01", "signs": _signs()})
    assert d in parse_daily({"days": [{"date": "2026-12-01", "signs": _signs()}]})
    assert d in parse_daily({"2026-12-01": _signs()})
    assert parse_daily({"date": "2026-12-01", "signs": {"aries": "x"}}) == {}  # incomplete day rejected
    ar = {"الحمل": "a", "الثور": "a", "الجوزاء": "a", "السرطان": "a", "الأسد": "a", "العذراء": "a",
          "الميزان": "a", "العقرب": "a", "القوس": "a", "الجدي": "a", "الدلو": "a", "الحوت": "a"}
    assert d in parse_daily({"date": "2026-12-01", "signs": ar})


def test_digest_splits_under_telegram_limit():
    data = parse_daily({"date": "2026-12-01", "signs": _signs("نص " * 300)})[date(2026, 12, 1)]
    msgs = digest_messages("ar", date(2026, 12, 1), data)
    assert len(msgs) > 1 and all(len(m) <= 4096 for m in msgs)


def test_nakshatra_boundaries():
    assert nakshatra_of(0)["name"] == "Ashwini" and nakshatra_of(0)["pada"] == 1
    assert nakshatra_of(359.99)["name"] == "Revati" and nakshatra_of(359.99)["pada"] == 4


def test_dasha_reference_chart():
    # Moon 219.06° (Anuradha, Saturn) for 1995-05-15 → Saturn balance ~10.8y, Ketu maha 2023-2030
    d = vimshottari(219.06, datetime(1995, 5, 15, 11, 30, tzinfo=timezone.utc),
                    at=datetime(2026, 11, 26, tzinfo=timezone.utc))
    assert d["maha"]["lord"] == "ketu" and d["maha"]["start"].startswith("2023")
    assert 10.5 < d["balance_years_at_birth"] < 11


def test_reference_positions():
    c = compute(BirthInput("T", 1995, 5, 15, 14, 30, True, 33.5138, 36.2765, "Asia/Damascus"))
    w, v = c["western"], c["vedic"]
    assert w["points"]["sun"]["sign"] == 1 and abs(w["points"]["sun"]["deg"] - 24.18) < 0.02
    assert w["asc"]["sign"] == 5 and abs(w["asc"]["deg"] - 22.81) < 0.05
    assert v["lagna"]["sign"] == 4 and abs(v["lagna"]["deg"] - 29.01) < 0.05
    assert v["points"]["moon"]["house"] == 4 and v["moon_nakshatra"]["name"] == "Anuradha"


def test_unknown_time_has_no_angles():
    c = compute(BirthInput("T", 1995, 5, 15, 0, 0, False, 33.5, 36.3, "Asia/Damascus"))
    assert c["western"]["asc"] is None and c["vedic"]["lagna"] is None
    assert all(p["house"] is None for p in c["western"]["points"].values())


def test_vargas_reference():
    from app.astro.vargas import varga_sign, varga_chart, VARGAS
    # Navamsha: Taurus 0°23' -> Capricorn; Scorpio 9°04' -> Virgo; Leo 29° -> Sagittarius
    assert varga_sign(9, 30 + 0.38) == 9
    assert varga_sign(9, 210 + 9.06) == 5
    assert varga_sign(9, 120 + 29.0) == 8
    # Hora: odd sign first half -> Leo, even sign first half -> Cancer
    assert varga_sign(2, 5) == 4 and varga_sign(2, 35) == 3
    # Trimshamsha: odd sign 0-5° -> Aries, even sign 0-5° -> Taurus
    assert varga_sign(30, 2) == 0 and varga_sign(30, 32) == 1
    # Shashtiamsha last part of Aries -> Aries + 59 = Pisces (59 % 12 = 11)
    assert varga_sign(60, 29.9) == 11
    c = compute(BirthInput("T", 1995, 5, 15, 14, 30, True, 33.5138, 36.2765, "Asia/Damascus"))
    for n in VARGAS:
        vc = varga_chart(c, n)
        assert all(0 <= p["sign"] < 12 for p in vc["points"].values())


def test_synastry_score():
    from app.astro.synastry import compute_synastry, synastry_text
    a = BirthInput("A", 1995, 5, 15, 14, 30, True, 33.51, 36.27, "Asia/Damascus")
    b = BirthInput("B", 1993, 8, 2, 9, 10, False, 33.89, 35.5, "Asia/Beirut")
    s = compute_synastry(a, b)
    assert s["score"]["value"] >= 0 and s["aspects"]
    assert all(x["b"] not in ("ascendant", "medium_coeli") for x in s["aspects"])  # B has no birth time
    assert "التوافق" in synastry_text(s, "ar")


def test_yoga_detection_basic():
    from app.report.yogas import detect
    # Cancer lagna; Sun+Mercury+Saturn in Aries (10th), Mars in Libra (4th), Jupiter in Pisces (9th)
    signs = {"sun": 0, "moon": 10, "mars": 6, "mercury": 0, "jupiter": 11, "venus": 2,
             "saturn": 0, "rahu": 3, "ketu": 9}
    keys = {k for k, _ in detect(signs, 3)}
    assert {"budha_aditya", "yogakaraka", "neecha_bhanga", "kuja_dosha"} <= keys
    assert "gajakesari" not in keys


def test_report_html_without_db():
    from app import interp
    from app.astro.engine import BirthInput, compute
    from app.report.builder import Report
    interp.load_for_tests({"meta": {}, "entries": [
        {"id": "W.planet_in_sign.sun.taurus", "system": "western", "category": "planet_in_sign", "k1": "sun",
         "k2": "taurus", "k3": None, "tone": "neutral", "ar_title": "الشمس في الثور", "ar_summary": "ثبات",
         "ar_text": "نص", "ar_advice": None, "en_title": "Sun in Taurus", "en_summary": "s", "en_text": "t",
         "en_advice": None, "extra": {}}]})
    c = compute(BirthInput("T", 1999, 5, 11, 10, 45, True, 33.51, 36.29, "Asia/Damascus"))
    h = Report(c, "ar").html()
    assert "الشمس في الثور" in h and 'dir="rtl"' in h


def test_daily_markdown_localised():
    from pathlib import Path

    from app import forecasts as F
    from app.scheduler import digest_messages, user_messages
    md = (Path(__file__).parent / "fixtures" / "daily-forecast.md").read_text(encoding="utf-8")
    days = F.parse_daily_md(md)
    (day, data), = days.items()
    assert len(data["signs"]) == 12
    damascus = F.daily_sign_html(data, "aries", "ar", "Asia/Damascus")
    assert "17:29 بتوقيتك" in damascus and "دبي" not in damascus      # Dubai 18:29 -> Damascus (UTC+3)
    assert "نصيحة اليوم: نصيحة" not in damascus                        # duplicated label removed
    assert all(len(x) <= 4096 for x in user_messages("ar", 0, day, data, "Asia/Damascus"))
    assert all(len(x) <= 4096 for x in digest_messages("ar", day, data, "Europe/Berlin"))


def test_daily_time_label_before_clock():
    """'بتوقيت دبي: ... الساعة 17:47' converts every clock after the label, like '17:47 بتوقيت دبي' does."""
    from datetime import date

    from app import forecasts as F
    day = date(2026, 12, 14)
    line = "بتوقيت دبي: تسديس القمر والشمس الساعة 17:47. والقمر بيدخل الحوت الساعة 08:36."
    out = F.localise_daily(line, day, "Asia/Yekaterinburg")                 # UTC+5, Dubai +4
    assert out.startswith("بتوقيتك:") and "18:47" in out and "09:36" in out and "17:47" not in out
    assert "18:47 بتوقيتك" in F.localise_daily("الساعة 17:47 بتوقيت دبي", day, "Asia/Yekaterinburg")
    en = F.localise_daily("Dubai time: Moon sextile Sun at 17:47.", day, "Asia/Damascus", "en")  # UTC+3
    assert en.startswith("your time:") and "16:47" in en


def test_daily_degrees_stay_whole_in_arabic():
    from datetime import date

    from app import forecasts as F
    out = F.localise_daily("الشمس بالقوس (22°)، والزهرة 8°45'", date(2026, 12, 14), "Asia/Dubai")
    assert f"({F.LRI}22°{F.PDI})" in out and f"{F.LRI}8°45'{F.PDI}" in out
    assert F.localise_daily(out, date(2026, 12, 14), "Asia/Dubai").count(F.LRI) == 2   # running twice adds nothing


def test_weekly_markdown_localised():
    from pathlib import Path

    from app import forecasts as F
    md = (Path(__file__).parent / "fixtures" / "weekly-elections.md").read_text(encoding="utf-8")
    w = F.parse_weekly_md(md)
    assert w["week_start"] == "2026-11-27" and w["events"]
    for tz in ("Asia/Damascus", "America/New_York", "Asia/Tokyo"):
        v = str(F.weekly_view(w, tz))
        assert "دبي" not in v and "UTC" not in v and "`" not in v
    top = next(s for s in F.weekly_view(w, "Asia/Damascus")["sections"] if s["title"].startswith("أهم"))
    assert "14:21 (السبت 28/11)" in top["html"]                        # 11:21Z -> Damascus 14:21


def test_github_urls():
    from app import forecasts as F
    u = "https://github.com/the-alchemist-astro/astro-forecasts/blob/main/daily-forecast.md"
    assert F.gh_raw(u) == "https://raw.githubusercontent.com/the-alchemist-astro/astro-forecasts/main/daily-forecast.md"
    assert F.gh_api(u) == "https://api.github.com/repos/the-alchemist-astro/astro-forecasts/contents/daily-forecast.md?ref=main"


def test_ashtakoota_same_nakshatra_is_28_with_nadi_dosha():
    from app.astro.ashtakoota import ashtakoota
    r = ashtakoota({"moon_lon": 10, "moon_nak": 0}, {"moon_lon": 10, "moon_nak": 0})
    assert r["total"] == 28 and r["points"]["nadi"] == 0 and "nadi" in r["doshas"]


def test_referral_param_and_affiliate_link():
    import pytest
    from fastapi import HTTPException

    from app.api import clean_ref_link
    from app.config import settings
    from app.referral import inviter_from
    assert inviter_from("r8449364055") == 8449364055
    assert inviter_from("channel") is None and inviter_from("r12") is None
    bot = settings.bot_username
    assert clean_ref_link(f"https://t.me/{bot}?start=_tgr_AbC123xyz") == f"https://t.me/{bot}?start=_tgr_AbC123xyz"
    assert clean_ref_link("") is None
    with pytest.raises(HTTPException):
        clean_ref_link("https://t.me/otherbot?start=_tgr_AbC123xyz")


def test_compat_engine_with_private_db():
    """Runs only where the private compatibility database is available (it is not in this repo)."""
    import os

    import pytest
    path = os.environ.get("COMPAT_DB", "/mnt/user-data/uploads/37cb0680-astro_compat_db.json")
    if not os.path.exists(path):
        pytest.skip("private compatibility database not available")
    from app import interp
    from app.astro import compat
    from app.astro.engine import BirthInput, compute
    interp.load_for_tests(interp.parse_upload(open(path, "rb").read()))
    a = compute(BirthInput("A", 1999, 5, 11, 10, 45, True, 33.51, 36.29, "Asia/Damascus"))
    b = compute(BirthInput("B", 1996, 8, 12, 12, 4, True, 33.51, 36.29, "Asia/Damascus"))
    r = compat.analyse(a, b, ("A", "B"), "ar", footer_ctx={"instagram": "@x"})
    assert 0 <= r["overall"] <= 100 and len(r["dimensions"]) == 5
    assert all("{X}" not in x["entry"]["text"] and "{Y}" not in x["entry"]["text"] for x in r["aspects"])
    assert r["footer"].endswith("(@x).") and "{BOT_BOOKING_COMMAND}" not in r["footer"]
    same = compat.ashtakoota({"sign": 0, "nak": 0, "deg": 5, "pada": 2}, {"sign": 0, "nak": 0, "deg": 5, "pada": 2})
    assert same["points"]["nadi"] == 0 and "nadi" in same["dosha_keys"]


def test_rate_limit_blocks_bursts():
    import pytest
    from fastapi import HTTPException

    from app import ratelimit
    for _ in range(ratelimit.LIMITS["chart"][0]):
        ratelimit.check(777001, "chart")
    with pytest.raises(HTTPException):
        ratelimit.check(777001, "chart")


def test_init_data_rejects_tampering():
    import hashlib
    import hmac
    import json
    import time
    from urllib.parse import urlencode

    import pytest

    from app.auth import validate_init_data
    token = "123:abc"
    fields = {"auth_date": str(int(time.time())), "user": json.dumps({"id": 42, "first_name": "A"})}
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    good = urlencode({**fields, "hash": hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()})
    assert validate_init_data(good, token)["user"]["id"] == 42
    forged = good.replace("%22id%22%3A+42", "%22id%22%3A+8449364055")
    with pytest.raises(ValueError):
        validate_init_data(forged, token)


def test_resellers_validation():
    from app import paymethods
    got = paymethods._valid([{"url": "javascript:alert(1)", "name_ar": "x"},
                             {"url": "https://ok.example", "region": "sy", "name_ar": "a" * 999, "official": 1}, "junk"])
    assert len(got) == 1 and got[0]["url"] == "https://ok.example" and len(got[0]["name_ar"]) == 300
    assert got[0]["official"] is True
    loc = paymethods.localized(paymethods.DEFAULT, "en")
    assert {i["region"] for i in loc} == {"sy", "intl"} and all(i["url"].startswith("https://") for i in loc)


def test_backup_tables_exist_in_schema():
    from pathlib import Path

    from app import backup
    schema = (Path(__file__).resolve().parents[1] / "app" / "schema.sql").read_text()
    for t in backup.TABLES:
        assert f"CREATE TABLE IF NOT EXISTS {t} " in schema or f"CREATE TABLE IF NOT EXISTS {t}(" in schema, t
    assert not {"interp_entries", "compat_entries", "content_daily"} & set(backup.TABLES)


def test_privacy_policy_has_both_languages():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "docs" / "PRIVACY.md").read_text()
    ar, en = src.split("\n---\n", 1)
    assert "/deletemydata" in ar and "/deletemydata" in en and "30" in ar and "30" in en


def test_refund_policy_window():
    from datetime import datetime, timedelta, timezone

    from app.monetize import refund_policy
    now = datetime.now(timezone.utc)
    pay = lambda payload, **ago: {"payload": payload, "created_at": now - timedelta(**ago)}   # noqa: E731
    assert refund_policy(pay("plan:y1:1", days=20, hours=23))[0]
    assert not refund_policy(pay("plan:m6:1", days=21, minutes=1))[0]
    assert not refund_policy(pay("premium:1", hours=1))[0]
    assert not refund_policy(pay("natrep:1", hours=1))[0]
    assert refund_policy(pay("donate:1", days=20))[0]           # a mistaken donation can come back
    assert not refund_policy(pay("donate:1", days=22))[0]


def test_donate_rules():
    import json
    from pathlib import Path

    from app import donate
    from app.bot.texts import t
    assert donate.valid_amount(1) and donate.valid_amount(10000)
    assert not any(donate.valid_amount(v) for v in (0, 10001, True, 5.0, "50", None))
    assert donate.clean_gift_url("") == ""
    assert donate.clean_gift_url("@alchemist_astro") == "https://t.me/alchemist_astro"
    assert donate.clean_gift_url("t.me/alchemist_astro/") == "https://t.me/alchemist_astro"
    for bad in ("https://evil.com/x", "javascript:alert(1)", "https://t.me/ab", "https://t.me/a b"):
        try:
            donate.clean_gift_url(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    keys = ("don_btn", "don_intro", "don_gift_note", "don_gift", "don_title", "don_desc",
            "don_pay", "don_pay_btn", "don_thanks", "what_donate")
    for lang in ("ar", "en", "ru", "kk"):
        for k in keys:
            assert t(lang, k, n=50), (lang, k)
        assert "/donate" in t(lang, "help")
    web = Path(__file__).resolve().parents[1] / "web" / "i18n"
    ar = json.loads((web / "ar.json").read_text())
    for lang in ("en", "ru", "kk"):
        other = json.loads((web / f"{lang}.json").read_text())
        assert not [k for k in ar if k.startswith(("don_", "gift_", "k_don")) and k not in other], lang


def _monthly_md(lang="ar"):
    from app.astro.names import SIGNS
    if lang == "ar":
        head = ("# التوقعات الشهرية: ديسمبر 2026\n\n**الفترة:** من 1 إلى 31 ديسمبر 2026\n\n> القراءة الفلكية احتمالات.\n\n"
                "*الحسابات: فلك غربي. النسخة الإنجليزية: monthly.en.md (نفس المحتوى).*\n\n## أجواء الشهر العامة\n\n- الشمس بالقوس.\n\n")
        lab = ("نظرة عامة على الشهر", ["عامة", "عاطفية", "مالية", "مهنية"], "نصيحة الشهر", "الأسبوع {i} (1 إلى 7 ديسمبر)")
    else:
        head = ("# Monthly Forecast (English): December 2026\n\n**Period:** December 1 to 31, 2026\n\n> Possibilities only.\n\n"
                "*Calculations: Western. Arabic version: monthly.ar.md (same content).*\n\n## General atmosphere this month\n\n- Sun in Sagittarius.\n\n")
        lab = ("Month overview", ["General", "Emotional", "Financial", "Career"], "Advice of the month", "Week {i} (December 1 to 7)")
    out = head
    for name in SIGNS[lang]:
        out += f"## {name}\n\n**{lab[0]}:** overview {name}\n\n"
        for i in range(1, 5):
            out += f"### {lab[3].format(i=i)}\n\n" + "".join(f"**{p}:** text {p} {i}\n\n" for p in lab[1])
        out += f"**{lab[2]}:** advice {name}\n\n"
    return out


def test_monthly_parser_both_languages():
    from app import forecasts
    for lang in ("ar", "en"):
        d = forecasts.parse_monthly_md(_monthly_md(lang))
        assert d["month"] == "2026-12" and len(d["signs"]) == 12 and "(English)" not in d["title"]
        s = d["signs"]["leo"]
        assert len(s["weeks"]) == 4 and [p["k"] for p in s["weeks"][0]["parts"]] == ["general", "emotional", "financial", "career"]
        assert s["advice"].startswith("advice") and s["overview"].startswith("overview")
        assert all(".md" not in n for n in d["notes"]) and d["overview"].startswith("<ul>")


def test_monthly_parser_rejects_incomplete():
    import pytest

    from app import forecasts
    with pytest.raises(ValueError):
        forecasts.parse_monthly_md("# Monthly Forecast: December 2026\n\n## Aries\n\n**Month overview:** x\n")


def test_channel_posts_carry_the_channel_in_their_links():
    from app.bot.handlers import CHANNEL_PARAM, channel_param
    from app.scheduler import digest_messages
    data = parse_daily({"date": "2026-12-01", "signs": _signs("نص")})[date(2026, 12, 1)]
    text = "\n".join(digest_messages("ar", date(2026, 12, 1), data, chat_id=-1001234567890))
    assert "start=c1001234567890" in text
    assert CHANNEL_PARAM.match(channel_param(-1001234567890))[2] == "1001234567890"
    assert CHANNEL_PARAM.match("cd1009")[1] == "d" and not CHANNEL_PARAM.match("channel")


def test_synastry_labels_in_every_language():
    from app.astro.ashtakoota import KOOTAS, _koota_x
    from app.astro.synastry_detail import THEMES, THEMES_X
    for key, *_ in THEMES:
        assert set(THEMES_X[key]) == {"ru", "kk"}
    for k, *_ in KOOTAS:
        x = _koota_x(k)
        assert x["ru"] and x["about_kk"]


def _ru_daily_md():
    from app.astro.names import SIGNS
    md = (Path(__file__).parent / "fixtures" / "daily-forecast.md").read_text(encoding="utf-8")
    md = md.replace("**التاريخ:** الجمعة", "**Дата:** пятница").replace("## أجواء اليوم العامة", "## Общая атмосфера дня")
    for ar, ru in zip(SIGNS["ar"], SIGNS["ru"]):
        md = md.replace(f"## {ar}\n", f"## {ru}\n")
    for ar, ru in (("عامة", "Общее"), ("عاطفية", "Любовь"), ("مالية", "Финансы"), ("مهنية", "Карьера"),
                   ("نصيحة اليوم", "Совет дня")):
        md = md.replace(f"**{ar}:**", f"**{ru}:**")
    return md.replace("بتوقيت دبي", "по времени Дубая")


def test_russian_daily_file_is_read_and_times_localised():
    from app import forecasts
    (day, data), = forecasts.parse_daily_md(_ru_daily_md()).items()
    assert day == date(2026, 11, 27) and len(data["signs"]) == 12 and data["overview"]
    assert [p["k"] for p in data["signs"]["aries"]["parts"]] == ["general", "love", "money", "career", "advice"]
    body = forecasts.daily_sign_html(data, "aries", "ru", "Asia/Yekaterinburg")
    assert "19:29 по вашему времени" in body and "Дуба" not in body


def test_kazakh_and_russian_monthly_and_weekly_files():
    from app import forecasts
    from app.astro.names import SIGNS
    md = _monthly_md("en").replace("# Monthly Forecast (English): December 2026", "# 2026 жылғы желтоқсан айына болжам")
    md = md.replace("**Period:**", "**Кезең:**").replace("**Month overview:**", "**Айға шолу:**")
    md = md.replace("**Advice of the month:**", "**Айдың кеңесі:**").replace("**General:**", "**Жалпы:**")
    for en, kk in zip(SIGNS["en"], SIGNS["kk"]):
        md = md.replace(f"## {en}\n", f"## {kk}\n")
    d = forecasts.parse_monthly_md(md)
    assert d["month"] == "2026-12" and len(d["signs"]) == 12 and d["signs"]["leo"]["advice"].startswith("advice")
    assert d["signs"]["leo"]["weeks"][0]["parts"][0]["k"] == "general"
    assert forecasts._month_of("Прогноз на декабрь 2026") == "2026-12"

    wk = (Path(__file__).parent / "fixtures" / "weekly-elections.md").read_text(encoding="utf-8")
    wk = wk.replace("**الأسبوع:** من", "**Неделя:** с").replace("## تفصيل الأيام", "## По дням")
    wk = wk.replace("## كيف تُقرأ الأوقات (للبوت)", "## Как читать время (для бота)").replace("(دبي ", "(Дубай ")
    w = forecasts.parse_weekly_md(wk)
    assert w["week_start"] == "2026-11-27" and any("days" in s for s in w["sections"])
    assert not any(s["title"].startswith("Как читать") for s in w["sections"])
    view = forecasts.weekly_view(w, "Asia/Yekaterinburg", "ru")
    assert "Дубай" not in str(view)


def test_weekly_prose_in_dubai_time_is_converted():
    """Files from December 2026 write clock times inside sentences, say once that they are Dubai's, and list raw links."""
    from app.forecasts import parse_weekly_md, weekly_view
    md = """# الأسبوع
**الأسبوع:** من 2026-12-25 إلى 2026-12-31

## طريقة الحساب

جنب كل وقت UTC في ساعته المقروءة بتوقيت دبي (UTC+4). نافذة الجانب درجة واحدة.

## اختيار الأسبوع

**`2026-12-28T07:38Z` (دبي 28/12 11:38) إلى `2026-12-28T09:29Z` (دبي 28/12 13:29)**

الاثنين قبل 13:29 بتوقيت دبي، خُد أول خطوة. الدقة عند 13:29.

## يوم بيوم

### الجمعة 25/12

أردرا بتكمّل لحد 00:17 بدبي. الفراغ من 04:09.

## المصادر

- <https://cafeastrology.com/events/mercury-enters-capricorn-december-2026/>
"""
    v = weekly_view(parse_weekly_md(md), "Asia/Damascus", "ar")
    page = str(v)
    assert "دبي" not in page and "http" not in page and "###" not in page
    assert "قبل <b class='t'>12:29</b>، خُد" in v["sections"][1]["html"] and "عند <b class='t'>12:29</b>." in v["sections"][1]["html"]
    day = v["sections"][2]["days"][0]
    assert "لحد <b class='t'>23:17 (الخميس 24/12)</b>." in day["html"] and "من <b class='t'>03:09</b>." in day["html"]
