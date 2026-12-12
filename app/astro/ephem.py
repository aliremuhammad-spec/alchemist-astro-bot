"""The one place astrocartography touches an ephemeris library.

Astrocartography needs only each planet's apparent right ascension and declination at the birth moment;
sidereal time and the Julian day are plain formulas here, and everything else (app/astro/acg.py) is
spherical math. Swapping the ephemeris library later means rewriting this file only.

It uses libephemeris, the engine kerykeion 6 installs, and falls back to pyswisseph (same calc_ut
interface) where that is what's installed. The import is soft: if neither is there, only this feature
fails, with a clear error, and the rest of the bot starts normally."""
from __future__ import annotations

import math
from datetime import datetime, timezone

try:                                   # kerykeion 6.x
    import libephemeris as _E
except ImportError:                    # older kerykeion / local tests
    try:
        import swisseph as _E
    except ImportError:
        _E = None

ACG_PLANETS = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]


def available() -> bool:
    return _E is not None


def _lib():
    if _E is None:
        raise RuntimeError("no ephemeris library (libephemeris or pyswisseph) installed")
    return _E


def julian_day_ut(utc: datetime) -> float:
    """Julian day of a UTC moment (UT1 and UTC differ by under a second: invisible on a map)."""
    u = utc.astimezone(timezone.utc)
    y, m = u.year, u.month
    d = u.day + (u.hour + u.minute / 60 + u.second / 3600) / 24
    if m <= 2:
        y, m = y - 1, m + 12
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def equatorial(jd_ut: float) -> dict[str, tuple[float, float]]:
    """planet -> (right ascension, declination) in degrees, apparent, of date."""
    E = _lib()
    out = {}
    for n, key in enumerate(ACG_PLANETS):          # body numbers 0..9 are the Swiss Ephemeris ones
        res = E.calc_ut(jd_ut, getattr(E, key.upper(), n), getattr(E, "FLG_EQUATORIAL", 2048))
        xx = res[0] if isinstance(res[0], (tuple, list)) else res      # (values, flags) or values
        out[key] = (float(xx[0]) % 360.0, float(xx[1]))
    return out


def sidereal_deg(jd_ut: float) -> float:
    """Greenwich apparent sidereal time in degrees: IAU 1982 mean sidereal time plus the equation of the
    equinoxes from the main nutation terms (Meeus ch. 22), matching the apparent right ascensions above."""
    d = jd_ut - 2451545.0
    t = d / 36525.0
    gmst = 280.46061837 + 360.98564736629 * d + 0.000387933 * t * t - t ** 3 / 38710000.0
    om, l, lm = (math.radians(x) for x in (125.04452 - 1934.136261 * t, 280.4665 + 36000.7698 * t,
                                            218.3165 + 481267.8813 * t))
    dpsi = -17.20 * math.sin(om) - 1.32 * math.sin(2 * l) - 0.23 * math.sin(2 * lm) + 0.21 * math.sin(2 * om)
    eps = math.radians(23.4393 - 0.0130 * t)
    return (gmst + dpsi / 3600.0 * math.cos(eps)) % 360.0
