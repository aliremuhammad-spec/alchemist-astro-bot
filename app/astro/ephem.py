"""The one place astrocartography touches the ephemeris library.

Astrocartography needs only two things from it: each planet's apparent right ascension and declination
at the birth moment, and Greenwich apparent sidereal time. Everything else (app/astro/acg.py) is plain
spherical math, so swapping the ephemeris library later means rewriting this file only.

Today it uses pyswisseph, which kerykeion already installs and loads."""
from __future__ import annotations

from datetime import datetime, timezone

import swisseph as swe

ACG_PLANETS = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]
_IDS = {"sun": swe.SUN, "moon": swe.MOON, "mercury": swe.MERCURY, "venus": swe.VENUS, "mars": swe.MARS,
        "jupiter": swe.JUPITER, "saturn": swe.SATURN, "uranus": swe.URANUS, "neptune": swe.NEPTUNE,
        "pluto": swe.PLUTO}


def julian_day_ut(utc: datetime) -> float:
    u = utc.astimezone(timezone.utc)
    return swe.julday(u.year, u.month, u.day, u.hour + u.minute / 60 + u.second / 3600)


def equatorial(jd_ut: float) -> dict[str, tuple[float, float]]:
    """planet -> (right ascension, declination) in degrees, apparent, true equinox of date.
    Falls back to the built-in Moshier ephemeris when the data files aren't there (arc-seconds apart,
    far below what a map line can show)."""
    out = {}
    for key in ACG_PLANETS:
        xx, _ = swe.calc_ut(jd_ut, _IDS[key], swe.FLG_SWIEPH | swe.FLG_EQUATORIAL)
        out[key] = (xx[0] % 360.0, xx[1])
    return out


def sidereal_deg(jd_ut: float) -> float:
    """Greenwich apparent sidereal time, in degrees."""
    return (swe.sidtime(jd_ut) * 15.0) % 360.0
