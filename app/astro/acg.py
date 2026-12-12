"""Astrocartography: where on Earth each planet sat on an angle at the moment of birth.

Pure spherical math over two inputs from app/astro/ephem.py (each planet's right ascension and
declination, and Greenwich sidereal time), so it doesn't depend on any astrology library.

For a planet at right ascension α and declination δ, with Greenwich sidereal time θ:
  MC line  (culminating):  longitude = α − θ, at every latitude
  IC line  (anti-culminating): the MC longitude + 180°
  ASC line (rising):  longitude = α − H₀ − θ,   cos H₀ = −tan φ · tan δ
  DSC line (setting): longitude = α + H₀ − θ
Rising and setting lines exist only where |tan φ · tan δ| ≤ 1; there they bend into the MC/IC line.

All longitudes are east-positive degrees in [−180, 180); latitudes are degrees."""
from __future__ import annotations

import math

R_KM = 6371.0088
KM_PER_DEG = math.pi * R_KM / 180.0
LAT_MAX = 80.0          # the map stops here; beyond it lines crowd into the poles
ANGLES = ("asc", "dsc", "mc", "ic")
ORB_KM = 700.0          # a line's influence fades to nothing at this distance
NEAR_KM = 800.0         # lines listed as "near" a place


def wrap(lon: float) -> float:
    return (lon + 180.0) % 360.0 - 180.0


def _h0(lat: float, dec: float) -> float | None:
    t = -math.tan(math.radians(lat)) * math.tan(math.radians(dec))
    if t < -1.0 or t > 1.0:
        return None
    return math.degrees(math.acos(t))


def _limit(dec: float) -> float:
    """Highest |latitude| where the planet still rises and sets."""
    return min(LAT_MAX, 90.0 - abs(dec)) if abs(dec) > 1e-9 else LAT_MAX


def _lats(dec: float, step: float) -> list[float]:
    lim = _limit(dec) - 1e-6
    n = int(lim // step)
    lats = [i * step for i in range(-n, n + 1)]
    return sorted(set([-lim] + lats + [lim]))


def lines(eq: dict[str, tuple[float, float]], gst: float, step: float = 1.0) -> dict[str, dict]:
    """planet -> {"mc": lon, "ic": lon, "asc": [[lat, lon], …], "dsc": [[lat, lon], …]}.
    The rising/setting polylines run south to north; a renderer splits them where they cross ±180°."""
    out = {}
    for p, (ra, dec) in eq.items():
        mc = wrap(ra - gst)
        asc, dsc = [], []
        for lat in _lats(dec, step):
            h = _h0(lat, dec)
            if h is None:
                continue
            asc.append([round(lat, 3), round(wrap(ra - h - gst), 3)])
            dsc.append([round(lat, 3), round(wrap(ra + h - gst), 3)])
        out[p] = {"mc": round(mc, 3), "ic": round(wrap(mc + 180.0), 3), "asc": asc, "dsc": dsc,
                  "ra": ra, "dec": dec}
    return out


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_KM * math.asin(min(1.0, math.sqrt(a)))


def _meridian_km(lat: float, lon: float, line_lon: float) -> float:
    """To a half meridian, pole to pole (an MC or IC line)."""
    d = math.radians(wrap(lon - line_lon))
    if abs(d) > math.pi / 2:
        return (90.0 - abs(lat)) * KM_PER_DEG       # the nearest point is the pole
    return R_KM * math.asin(min(1.0, abs(math.sin(d)) * math.cos(math.radians(lat))))


def _horizon_km(lat: float, lon: float, ra: float, dec: float, gst: float) -> tuple[float, float]:
    """(km to the rising line, km to the setting line).

    Together the two lines are one great circle: the places where the planet sits on the horizon,
    90° from the point where it stands overhead. So a place's distance to that circle is exactly the
    planet's altitude there. The nearest point is on the rising half when the planet is east of the
    place's meridian (sin H < 0), else on the setting half; the other half is then reached at best
    through the two points where the halves meet, at latitude ±(90° − |δ|)."""
    phi, d = math.radians(lat), math.radians(dec)
    h = math.radians(wrap(lon + gst - ra))
    alt = math.asin(max(-1.0, min(1.0, math.sin(phi) * math.sin(d) + math.cos(phi) * math.cos(d) * math.cos(h))))
    near_ = abs(math.degrees(alt)) * KM_PER_DEG
    top = 90.0 - abs(dec)                   # where the halves meet: one at the lower, one at the upper meridian
    sub = wrap(ra - gst)
    j1 = (top if dec >= 0 else -top, wrap(sub + 180.0))
    j2 = (-top if dec >= 0 else top, sub)
    far = min(_haversine_km(lat, lon, *j1), _haversine_km(lat, lon, *j2))
    return (near_, far) if math.sin(h) < 0 else (far, near_)


def distances(lat: float, lon: float, eq: dict[str, tuple[float, float]], gst: float) -> dict[tuple[str, str], float]:
    """(planet, angle) -> km from the place to that line."""
    out = {}
    for p, (ra, dec) in eq.items():
        mc = wrap(ra - gst)
        out[(p, "mc")] = _meridian_km(lat, lon, mc)
        out[(p, "ic")] = _meridian_km(lat, lon, mc + 180.0)
        out[(p, "asc")], out[(p, "dsc")] = _horizon_km(lat, lon, ra, dec, gst)
    return out


def near(lat: float, lon: float, eq, gst, within_km: float = NEAR_KM) -> list[dict]:
    """Lines within reach of a place, nearest first."""
    ds = distances(lat, lon, eq, gst)
    rows = [{"planet": p, "angle": a, "km": round(d)} for (p, a), d in ds.items() if d <= within_km]
    return sorted(rows, key=lambda r: r["km"])


# ───────────── best cities ─────────────
# How much each line helps each theme (+) or makes it harder (−). A city's score is the sum over lines of
# weight × closeness, closeness falling from 1 on the line to 0 at ORB_KM.
THEMES = ("overall", "love", "career", "home")
_NATURE = {"sun": 2.0, "moon": 1.5, "mercury": 1.0, "venus": 3.0, "mars": -0.5, "jupiter": 3.0,
           "saturn": -1.5, "uranus": -0.3, "neptune": -0.7, "pluto": -1.0}
_ANGLE_W = {"asc": 1.0, "mc": 1.0, "dsc": 0.8, "ic": 0.8}
_THEME_W = {
    "love": {("venus", "dsc"): 3, ("venus", "asc"): 2.5, ("venus", "ic"): 1.5, ("venus", "mc"): 1,
             ("moon", "dsc"): 1.5, ("moon", "ic"): 1, ("jupiter", "dsc"): 2, ("jupiter", "asc"): 1,
             ("sun", "dsc"): 1, ("mars", "dsc"): 0.5, ("mars", "asc"): 0.5,
             ("saturn", "dsc"): -2.5, ("saturn", "asc"): -1, ("pluto", "dsc"): -1.5,
             ("neptune", "dsc"): -1, ("uranus", "dsc"): -1},
    "career": {("sun", "mc"): 3, ("jupiter", "mc"): 3, ("mercury", "mc"): 2, ("venus", "mc"): 1.5,
               ("mars", "mc"): 1.5, ("moon", "mc"): 1, ("pluto", "mc"): 0.5, ("uranus", "mc"): 0.5,
               ("saturn", "mc"): 0.5, ("sun", "asc"): 1.5, ("jupiter", "asc"): 1, ("mercury", "asc"): 1,
               ("neptune", "mc"): -1.5, ("saturn", "asc"): -1},
    "home": {("moon", "ic"): 3, ("jupiter", "ic"): 3, ("venus", "ic"): 2.5, ("sun", "ic"): 1,
             ("moon", "asc"): 1, ("venus", "asc"): 1, ("jupiter", "asc"): 1,
             ("saturn", "ic"): -2.5, ("pluto", "ic"): -1.5, ("mars", "ic"): -1.5, ("uranus", "ic"): -1.5,
             ("neptune", "ic"): -1},
}


def _weight(theme: str, p: str, a: str) -> float:
    if theme == "overall":
        return _NATURE[p] * _ANGLE_W[a]
    return float(_THEME_W[theme].get((p, a), 0.0))


def score(ds: dict[tuple[str, str], float], theme: str) -> tuple[float, list[tuple[str, str, float]]]:
    total, parts = 0.0, []
    for (p, a), d in ds.items():
        if d >= ORB_KM:
            continue
        w = _weight(theme, p, a)
        if not w:
            continue
        s = w * (1.0 - d / ORB_KM)
        total += s
        parts.append((p, a, s))
    parts.sort(key=lambda x: -x[2])
    return total, parts


def best_cities(cities: list[dict], eq, gst, theme: str = "overall", n: int = 10,
                per_country: int = 2) -> list[dict]:
    """cities: dicts with lat, lng, cc (and anything else, passed through). Best first, at most
    per_country from one country, and only places some helpful line actually reaches."""
    scored = []
    for c in cities:
        ds = distances(c["lat"], c["lng"], eq, gst)
        s, parts = score(ds, theme)
        good = [x for x in parts if x[2] > 0]
        if s <= 0 or not good:
            continue
        lines_ = [{"planet": p, "angle": a, "km": round(ds[(p, a)])} for p, a, _ in good[:2]]
        scored.append((s, c, lines_))
    scored.sort(key=lambda x: -x[0])
    out, per = [], {}
    for s, c, lines_ in scored:
        cc = c.get("cc", "")
        if per.get(cc, 0) >= per_country:
            continue
        per[cc] = per.get(cc, 0) + 1
        out.append({**c, "score": round(s, 2), "lines": lines_})
        if len(out) >= n:
            break
    return out
