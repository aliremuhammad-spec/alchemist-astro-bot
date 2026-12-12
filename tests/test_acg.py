"""Astrocartography: the planet lines sit where the sky says they should, and best cities behave."""
from datetime import datetime, timezone

import pytest

swe = pytest.importorskip("swisseph")   # only for the independent horizon check

from app.astro import acg, acgmap, ephem

UTC = datetime(1990, 5, 17, 6, 30, tzinfo=timezone.utc)
JD = ephem.julian_day_ut(UTC)
EQ, GST = ephem.equatorial(JD), ephem.sidereal_deg(JD)
LINES = acg.lines(EQ, GST)


def _alt(p, lat, lon):
    ra, dec = EQ[p]
    return swe.azalt(JD, swe.EQU2HOR, (lon, lat, 0), 0, 0, (ra, dec, 1))[1]


def test_lines_match_the_sky():
    assert set(LINES) == set(ephem.ACG_PLANETS)
    for p, ln in LINES.items():
        for lat in (-40, 0, 35):
            assert _alt(p, lat, ln["mc"]) > _alt(p, lat, ln["ic"])        # MC: culminating, IC: below
        for a in ("asc", "dsc"):
            for lat, lon in ln[a][::15]:
                assert abs(_alt(p, lat, lon)) < 0.05, (p, a, lat, lon)    # rising/setting: on the horizon


def test_distances_and_near():
    lat, lon = LINES["venus"]["asc"][len(LINES["venus"]["asc"]) // 2]
    d = acg.distances(lat, lon, EQ, GST)
    assert d[("venus", "asc")] < 5
    assert all(r["km"] <= acg.NEAR_KM for r in acg.near(lat, lon, EQ, GST))


def test_best_cities_caps_countries():
    cities = [{"id": i, "name": f"c{i}", "ar": "", "lat": la, "lng": lo, "cc": cc, "pop": 1}
              for i, (la, lo, cc) in enumerate([(lat, lon, "AA") for lat, lon in LINES["jupiter"]["asc"][10:60:5]]
                                               + [(10.0, 10.0, "BB"), (-30.0, 140.0, "CC")])]
    for theme in acg.THEMES:
        rows = acg.best_cities(cities, EQ, GST, theme, n=10)
        assert sum(r["cc"] == "AA" for r in rows) <= 2
        assert rows == sorted(rows, key=lambda r: -r["score"])


def test_map_svg_and_paths():
    paths = acgmap.line_paths(LINES)
    assert {x["angle"] for x in paths} == {"asc", "dsc", "mc", "ic"}
    svg = acgmap.map_svg(LINES, "light", [{"lat": 33.5, "lng": 36.3, "label": "دمشق"}], "test", {"sun"})
    assert svg.startswith("<svg") and "دمشق" in svg
