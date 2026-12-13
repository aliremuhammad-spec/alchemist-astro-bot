"""Weekly transits and dashas: dates add up, aspects are found where the sky has them, picks follow the rules."""
from datetime import datetime, timedelta, timezone

import pytest

swe = pytest.importorskip("swisseph")   # independent positions for the checks

from app.astro import transits as T

BIRTH = datetime(1993, 4, 6, 13, 35, tzinfo=timezone.utc)
JB = swe.julday(1993, 4, 6, 13 + 35 / 60)
POS = {p: swe.calc_ut(JB, i)[0][0] for i, p in enumerate(T.PLANETS)}
CUSPS, ASCMC = swe.houses(JB, 35.52, 35.79, b"P")
swe.set_sid_mode(swe.SIDM_LAHIRI)
NATAL = {"v": 1, "utc": BIRTH.isoformat(), "time_known": True, "pos": POS, "asc": ASCMC[0], "mc": ASCMC[1],
         "houses": list(CUSPS)[:12], "moon_sid": (POS["moon"] - swe.get_ayanamsa_ut(JB)) % 360}
NATAL["moon_sign"], NATAL["moon_sign_sure"] = int(NATAL["moon_sid"] // 30), True
REF = {"gochara": {g: {"favorable": [3, 6, 11], "vedha": {"3": 12, "6": 9, "11": 5}} for g in T.GRAHAS}}


def entry(cat, k1=None, k2=None, k3=None):
    twin = None
    if cat == "transit_aspect" and k2 in ("asc", "dsc", "mc", "ic"):
        other = {"asc": "dsc", "dsc": "asc", "mc": "ic", "ic": "mc"}[k2]
        flip = {"conjunction": "opposition", "opposition": "conjunction", "square": "square",
                "trine": "sextile", "sextile": "trine"}[k3]
        twin = f"{cat}.{k1}.{other}.{flip}"
    extra = {"weight": 1 if k1 == "moon" else 5, "possible": not (k1 == k2 == "pluto"), "same_moment_as": twin}
    if cat == "gochara_from_moon":
        extra.update(classically_favorable=k2 in ("3", "6", "11"), vedha_house={"3": 12, "6": 9, "11": 5}.get(k2))
    return {"id": ".".join(str(k) for k in (cat, k1, k2, k3) if k), "extra": extra}


def test_dasha_levels_nest_and_tile():
    at = datetime(2026, 12, 13, tzinfo=timezone.utc)
    md, ad, pd = T.dasha_at(NATAL["moon_sid"], BIRTH, at)
    assert md["start"] <= ad["start"] <= pd["start"] <= at < pd["end"] <= ad["end"] <= md["end"]
    kids = T._children(ad["lord"], ad["start"], (ad["end"] - ad["start"]).total_seconds() / 86400)
    assert kids[0]["lord"] == ad["lord"]
    last = kids[-1]["start"] + timedelta(days=kids[-1]["days"])
    assert abs((last - ad["end"]).total_seconds()) < 1


def test_ayanamsa_fit_matches_swiss_ephemeris():
    for y in (1950, 1993, 2026, 2060):
        j = swe.julday(y, 6, 1, 0)
        fit = 23.857073 + 1.396870 * (j - 2451544.5) / 36525.0
        assert abs(fit - swe.get_ayanamsa_ut(j)) < 0.003


def test_week_rules_hold_for_a_year():
    start = datetime(2026, 12, 8, tzinfo=timezone.utc)
    for k in range(52):
        wk = T.week(NATAL, start + timedelta(days=7 * k), entry, REF)
        west = wk["western"]
        assert 1 <= len(west) <= 5
        ids = [h["id"] for h in west]
        assert len(ids) == len(set(ids)) and not ({h.get("twin") for h in west} & set(ids))
        assert sum(h["body"] == "moon" for h in west) <= 1
        assert all(sum(h["body"] == b for h in west) <= 2 for b in T.PLANETS)
        assert not any(h["id"] == "transit_aspect.pluto.pluto.conjunction" for h in west)
        assert sum(d["level"] == 3 and not d["new"] for d in wk["dasha"]) == 1
        for h in west:
            if h["kind"] == "aspect" and h["body"] != "moon":
                assert h["start"] <= wk["end"] and h["end"] >= wk["start"][:10]
        for g in wk["gochara"]:
            assert wk["start"] <= g["ingress"] <= wk["end"] and (g["softened"] is False or g["favorable"])


def test_exact_aspect_is_where_the_sky_has_it():
    start = datetime(2026, 12, 8, tzinfo=timezone.utc)
    hits = T.western_hits(NATAL, start, start + timedelta(days=7), entry)
    exact = [h for h in hits if h["kind"] == "aspect" and h["exact"]]
    assert exact
    for h in exact:
        t = datetime.fromisoformat(h["exact"])
        j = swe.julday(t.year, t.month, t.day, t.hour + t.minute / 60 + t.second / 3600)
        lon = swe.calc_ut(j, T.PLANETS.index(h["body"]))[0][0]
        target = T._targets(NATAL)[h["target"]]
        d = abs((lon - target) % 360)
        d = min(d, 360 - d)
        assert abs(d - T.ASPECTS[h["aspect"]]) < (0.5 if h["body"] == "moon" else 0.1), h


def test_unknown_time_drops_houses_angles_moon_and_dasha():
    n = dict(NATAL, time_known=False, asc=None, mc=None, houses=[], moon_sign_sure=False)
    wk = T.week(n, datetime(2026, 12, 8, tzinfo=timezone.utc), entry, REF)
    assert not wk["dasha"] and not wk["gochara"]
    assert all(h["kind"] == "aspect" and h["target"] not in ("moon", "asc", "dsc", "mc", "ic") for h in wk["western"])
