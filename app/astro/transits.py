"""Weekly personal timing: transits to the natal chart (western, tropical) and the Vimshottari dasha with
gochara from the natal Moon (vedic, sidereal Lahiri, whole sign).

This file only finds *what happens* in a week and when; the texts come from the timing database
(app/interp.py, store `timing`). It needs no chart library: transiting positions come from the ephemeris
behind app/astro/ephem.py, and the natal chart is the one app/astro/engine.py already computed
(see natal_from_chart).

Choices (README of the timing database, agreed with Ali on 13 Dec 2026):
- orbs: 1° for the outer planets and the fast ones, 2° for Jupiter and Saturn; the Moon only when it
  perfects the aspect inside the week, and at most one Moon entry;
- a hit on ASC is also a hit on DSC (MC/IC): only one of the pair is kept;
- 3 to 5 western items ranked by weight + exactness, at most two per transiting planet and two from the slow
  planets; a slow aspect told in an earlier week comes back only when it is exact (29 Dec 2026, Ali: "Saturn on my
  Venus" every time felt like a machine), otherwise it is one line under the forecast;
- vedic: the current pratyantar dasha (PD), the next one when it starts inside the week, the antar (AD)
  or maha (MD) dasha only when it changes inside the week, and the grahas that change house from the
  natal Moon this week (vedha softens a favourable one);
- unknown birth time: no houses, angles, natal Moon target, dashas; gochara only when the Moon sign is
  the same all day.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import ephem
from .names import DASHA_LORDS, DASHA_YEARS

YEAR_DAYS = 365.2425                     # same year as engine.vimshottari, so dates match the chart screen
PLANETS = ["sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto"]
GRAHAS = ["sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu"]
ASPECTS = {"conjunction": 0, "sextile": 60, "square": 90, "trine": 120, "opposition": 180}
ORB = {"sun": 1.0, "moon": 1.0, "mercury": 1.0, "venus": 1.0, "mars": 1.0,
       "jupiter": 2.0, "saturn": 2.0, "uranus": 1.0, "neptune": 1.0, "pluto": 1.0}
STEP_H = {"moon": 1, "sun": 4, "mercury": 4, "venus": 4, "mars": 6}       # sampling step in hours (else 12)
VEDHA_FREE = ({"sun", "saturn"}, {"moon", "mercury"})                  # pairs that don't obstruct each other
MAX_WESTERN, MAX_GOCHARA = 5, 2
SLOW = ("jupiter", "saturn", "uranus", "neptune", "pluto")               # weeks to months on one natal point
MAX_SLOW = 2


# ───────────── positions ─────────────

def jd(t: datetime) -> float:
    return ephem.julian_day_ut(t)


_cache: dict = {}


def tropical(body: str, j: float) -> float:
    """Ecliptic longitude of date, tropical. body is a planet or 'rahu' (mean node)."""
    key = (body, round(j, 5))
    v = _cache.get(key)
    if v is None:
        E = ephem._lib()
        num = getattr(E, "MEAN_NODE", 10) if body in ("rahu", "ketu") else getattr(E, body.upper(), PLANETS.index(body))
        res = E.calc_ut(j, num, 0)
        xx = res[0] if isinstance(res[0], (tuple, list)) else res
        v = float(xx[0]) % 360.0
        if body == "ketu":
            v = (v + 180.0) % 360.0
        if len(_cache) > 50000:
            _cache.clear()
        _cache[key] = v
    return v


def ayanamsa(j: float) -> float:
    """Lahiri ayanamsa. From the ephemeris when it offers one, else a fit to Swiss Ephemeris Lahiri
    (1900-2100, error under 0.002°)."""
    key = ("ayan", round(j, 3))
    if key in _cache:
        return _cache[key]
    E = ephem._lib()
    a = None
    try:
        E.set_sid_mode(getattr(E, "SIDM_LAHIRI", 1))
        r = E.get_ayanamsa_ut(j)
        r = float(r[0] if isinstance(r, (tuple, list)) else r)
        a = r if 20.0 < r < 27.0 else None
    except Exception:
        pass
    if a is None:
        a = 23.857073 + 1.396870 * (j - 2451544.5) / 36525.0
    _cache[key] = a
    return a


def sidereal(body: str, j: float) -> float:
    return (tropical(body, j) - ayanamsa(j)) % 360.0


def _sep(a: float, b: float) -> float:
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180 else d


def house_of(lon: float, cusps: list[float]) -> int:
    for i in range(12):
        a, b = cusps[i], cusps[(i + 1) % 12]
        if (lon - a) % 360.0 < (b - a) % 360.0:
            return i + 1
    return 12


# ───────────── natal input ─────────────

def natal_from_chart(chart: dict, b) -> dict:
    """The parts of an engine.compute() chart this module needs, JSON-safe (cached per profile)."""
    w = chart["western"]
    tk = bool(chart["meta"]["time_known"])
    out = {"v": 1, "utc": chart["meta"]["utc"], "time_known": tk,
           "pos": {k: w["points"][k]["abs"] for k in PLANETS if k in w["points"]},
           "asc": w["asc"]["abs"] if tk and w.get("asc") else None,
           "mc": w["mc"]["abs"] if tk and w.get("mc") else None,
           "houses": list(w.get("houses") or []) if tk else [],
           "moon_sid": chart["vedic"]["points"]["moon"]["abs"]}
    out["moon_sign"] = int(out["moon_sid"] // 30)
    out["moon_sign_sure"] = tk or _moon_sign_all_day(b)
    return out


def _moon_sign_all_day(b) -> bool:
    """Birth time unknown: is the sidereal Moon in the same sign from the first to the last minute of
    the birth day? Then gochara from the Moon still holds."""
    try:
        z = ZoneInfo(b.tz)
        t0 = datetime(b.year, b.month, b.day, 0, 0, tzinfo=z).astimezone(timezone.utc)
        t1 = datetime(b.year, b.month, b.day, 23, 59, tzinfo=z).astimezone(timezone.utc)
        return int(sidereal("moon", jd(t0)) // 30) == int(sidereal("moon", jd(t1)) // 30)
    except Exception:
        return False


def _targets(n: dict) -> dict[str, float]:
    t = {k: v for k, v in n["pos"].items() if n["time_known"] or k != "moon"}
    if n["time_known"] and n.get("asc") is not None:
        t.update(asc=n["asc"], dsc=(n["asc"] + 180) % 360, mc=n["mc"], ic=(n["mc"] + 180) % 360)
    return t


# ───────────── dasha ─────────────

def _children(lord: str, start: datetime, days: float) -> list[dict]:
    out, t, i = [], start, DASHA_LORDS.index(lord)
    for k in range(9):
        sub = DASHA_LORDS[(i + k) % 9]
        d = days * DASHA_YEARS[sub] / 120.0
        out.append({"lord": sub, "start": t, "days": d})
        t = t + timedelta(days=d)
    return out


def dasha_at(moon_sid: float, birth_utc: datetime, at: datetime) -> list[dict]:
    """[MD, AD, PD] running at `at`, each {lord, start, end}."""
    span = 360.0 / 27
    idx = int(moon_sid // span) % 27
    first = DASHA_LORDS[idx % 9]
    frac = (moon_sid % span) / span
    t = birth_utc - timedelta(days=frac * DASHA_YEARS[first] * YEAR_DAYS)
    i = DASHA_LORDS.index(first)
    md = None
    for k in range(27):
        lord = DASHA_LORDS[(i + k) % 9]
        days = DASHA_YEARS[lord] * YEAR_DAYS
        if t <= at < t + timedelta(days=days):
            md = {"lord": lord, "start": t, "days": days}
            break
        t = t + timedelta(days=days)
    if md is None:
        return []
    out = [md]
    for _ in range(2):
        cur = out[-1]
        kids = _children(cur["lord"], cur["start"], cur["days"])
        out.append(next((c for c in kids if c["start"] <= at < c["start"] + timedelta(days=c["days"])), kids[-1]))
    return [{"lord": p["lord"], "start": p["start"], "end": p["start"] + timedelta(days=p["days"])} for p in out]


# ───────────── western ─────────────

def _samples(body: str, start: datetime, end: datetime) -> list[tuple[float, float]]:
    step = timedelta(hours=STEP_H.get(body, 12))
    t = _grid(start, step)
    out = []
    while t <= end + step:
        j = jd(t)
        out.append((j, tropical(body, j)))
        t += step
    return out


def _grid(t: datetime, step: timedelta) -> datetime:
    """Round down to a fixed UTC grid, so every user's week reuses the same cached positions."""
    s = int(step.total_seconds())
    ts = int(t.timestamp())
    return datetime.fromtimestamp(ts - ts % s, tz=timezone.utc)


def _window(body: str, target: float, angle: float, j0: float, orb: float) -> tuple[float, float]:
    """Days around j0 while the aspect stays within orb: 5-day strides, then single days
    (up to ~15 months each side, retrograde passes included while they stay in orb)."""
    def inside(j):
        return abs(_sep(tropical(body, j), target) - angle) <= orb

    def edge(sign: int) -> float:
        j = j0
        for _ in range(90):
            if not inside(j + 5 * sign):
                break
            j += 5 * sign
        for _ in range(5):
            if not inside(j + sign):
                break
            j += sign
        return j
    return edge(-1), edge(1)


def _from_jd(j: float) -> datetime:
    return datetime(2000, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=j - 2451545.0)


def western_hits(n: dict, start: datetime, end: datetime, entry=lambda *_: None) -> list[dict]:
    """Every aspect within orb this week, every house ingress; `entry(category, k1, k2, k3)` returns the
    database entry (or None): its weight ranks the hit, `possible` and `same_moment_as` filter it."""
    hits = []
    targets = _targets(n)
    j_start, j_end = jd(start), jd(end)
    for body in PLANETS:
        smp = [(j, lon) for j, lon in _samples(body, start, end)]
        for tname, tlon in targets.items():
            for aname, ang in ASPECTS.items():
                best = None                      # (|dev| at its smallest this week, jd, exact jd or None)
                for br in ((ang,) if ang in (0, 180) else (ang, -ang)):
                    dev = [(j, (lon - tlon - br + 180.0) % 360.0 - 180.0) for j, lon in smp]
                    inweek = [(j, d) for j, d in dev if j_start <= j <= j_end]
                    if not inweek:
                        continue
                    jm, dm = min(inweek, key=lambda x: abs(x[1]))
                    exact = None
                    for (ja, da), (jb, db) in zip(dev, dev[1:]):
                        if (da == 0 or (da < 0) != (db < 0)) and abs(da) < 30 and abs(db) < 30:
                            jx = ja + (jb - ja) * (abs(da) / ((abs(da) + abs(db)) or 1))
                            if j_start <= jx <= j_end:
                                exact = jx
                                break
                    cand = (0.0, exact, exact) if exact else (abs(dm), jm, None)
                    if best is None or cand[0] < best[0]:
                        best = cand
                if best is None:
                    continue
                dm, jm, exact = best
                if abs(dm) > ORB[body]:
                    continue
                if body == "moon" and exact is None:
                    continue
                e = entry("transit_aspect", body, tname, aname)
                if e is None or (e.get("extra") or {}).get("possible") is False:
                    continue
                ex = e.get("extra") or {}
                w = float(ex.get("weight") or 3)
                score = w + 2.0 * (1 - abs(dm) / ORB[body]) + (1.0 if exact else 0.0)
                h = {"id": e["id"], "kind": "aspect", "body": body, "target": tname, "aspect": aname,
                     "orb": round(abs(dm), 2), "score": round(score, 3), "twin": ex.get("same_moment_as"),
                     "exact": _from_jd(exact).isoformat() if exact else None, "_w": (tlon, ang, jm)}
                hits.append(h)
        if n["time_known"] and len(n.get("houses") or []) == 12 and body != "moon":
            prev = None
            for j, lon in smp:
                hs = house_of(lon, n["houses"])
                if prev is not None and hs != prev and j_start <= j <= j_end:
                    e = entry("transit_house", body, str(hs), None)
                    if e:
                        w = float((e.get("extra") or {}).get("weight") or 3)
                        hits.append({"id": e["id"], "kind": "house", "body": body, "house": hs,
                                     "score": round(w + 1.5, 3), "ingress": _from_jd(j).isoformat()})
                prev = hs
    return hits


def old_news(h: dict, told) -> bool:
    """A slow aspect the reader already had in an earlier week. It is news again only in the week it is exact."""
    return h["body"] in SLOW and h["id"] in told and not h.get("exact")


def pick_western(hits: list[dict], told=()) -> list[dict]:
    """told: ids of earlier weeks. Without it the same Saturn or Pluto aspect led every week for months."""
    hits = sorted(hits, key=lambda h: -h["score"])
    out, seen, per, moon, slow = [], set(), {}, 0, 0
    fresh = [h for h in hits if not old_news(h, told)]
    for h in fresh or hits[:1]:
        if h["id"] in seen or (h.get("twin") and h["twin"] in seen):
            continue
        if per.get(h["body"], 0) >= 2:
            continue
        if h["body"] == "moon":
            if moon:
                continue
            moon += 1
        if h["body"] in SLOW:
            if slow >= MAX_SLOW:
                continue
            slow += 1
        out.append(h)
        seen.add(h["id"])
        per[h["body"]] = per.get(h["body"], 0) + 1
        if len(out) >= MAX_WESTERN:
            break
    return _dated(out)


def still_running(hits: list[dict], told, shown: list[dict]) -> list[dict]:
    """The slow aspects left out as old news, strongest first, for one quiet line at the end."""
    ids = {h["id"] for h in shown}
    old = [h for h in sorted(hits, key=lambda h: -h["score"]) if old_news(h, told) and h["id"] not in ids]
    return _dated([h for i, h in enumerate(old) if h["id"] not in {x["id"] for x in old[:i]} | {x.get("twin") for x in old[:i]}][:3])


def _dated(out: list[dict]) -> list[dict]:
    for h in out:                                  # dates only for what is shown (the costly part)
        w = h.pop("_w", None)
        if w and h["body"] != "moon":
            a, b = _window(h["body"], w[0], w[1], w[2], ORB[h["body"]])
            h["start"], h["end"] = _from_jd(a).isoformat(), _from_jd(b).isoformat()
    return out


# ───────────── vedic ─────────────

def gochara_hits(n: dict, start: datetime, end: datetime, reference: dict, entry=lambda *_: None) -> list[dict]:
    if not n.get("moon_sign_sure"):
        return []
    ms = n["moon_sign"]
    table = reference.get("gochara") or {}
    out = []
    step = timedelta(hours=6)
    for g in GRAHAS:
        if g == "moon":
            continue
        t, prev = _grid(start, step), None
        while t <= end:
            j = jd(t)
            hs = (int(sidereal(g, j) // 30) - ms) % 12 + 1
            if prev is not None and hs != prev:
                e = entry("gochara_from_moon", g, str(hs), None)
                if e:
                    ex = e.get("extra") or {}
                    fav = bool(ex.get("classically_favorable"))
                    vh = ex.get("vedha_house") or (table.get(g, {}).get("vedha") or {}).get(str(hs))
                    blockers = []
                    if fav and vh:
                        for o in GRAHAS:
                            if o == g or {g, o} in VEDHA_FREE:
                                continue
                            if (int(sidereal(o, j) // 30) - ms) % 12 + 1 == int(vh):
                                blockers.append(o)
                    w = float(ex.get("weight") or 3)
                    out.append({"id": e["id"], "kind": "gochara", "body": g, "house": hs, "favorable": fav,
                                "softened": bool(blockers), "vedha_by": blockers, "score": w,
                                "ingress": _from_jd(j).isoformat()})
            prev = hs
            t += step
    out.sort(key=lambda h: -h["score"])
    return out[:MAX_GOCHARA]


def dasha_items(n: dict, start: datetime, end: datetime, entry=lambda *_: None) -> list[dict]:
    if not n["time_known"]:
        return []
    birth = datetime.fromisoformat(n["utc"])
    if birth.tzinfo is None:
        birth = birth.replace(tzinfo=timezone.utc)
    a = dasha_at(n["moon_sid"], birth, start)
    b = dasha_at(n["moon_sid"], birth, end - timedelta(seconds=1))
    if not a or not b:
        return []
    items = []

    def add(level: int, lv: list[dict], new: bool):
        lords = [p["lord"] for p in lv[:level + 1]]
        cat = ("dasha_md", "dasha_ad", "dasha_pd")[level]
        e = entry(cat, *(lords + [None, None])[:3])
        if e:
            p = lv[level]
            items.append({"id": e["id"], "kind": "dasha", "level": level + 1, "lords": lords, "new": new,
                          "start": p["start"].isoformat(), "end": p["end"].isoformat()})

    for lvl in (0, 1):
        if a[lvl]["lord"] != b[lvl]["lord"] or a[lvl]["start"] != b[lvl]["start"]:
            add(lvl, b, True)
    add(2, a, False)
    if a[2]["start"] != b[2]["start"]:
        add(2, b, True)
    return items


# ───────────── the week ─────────────

def week(n: dict, start: datetime, entry, reference: dict | None = None, told=()) -> dict:
    """The whole week for one natal chart. start: local midnight of the send day (aware).
    told: ids of the western items of earlier weeks."""
    start = start.astimezone(timezone.utc)
    end = start + timedelta(days=7)
    hits = western_hits(n, start, end, entry)
    west = pick_western(hits, told)
    return {"v": 1, "start": start.isoformat(), "end": end.isoformat(), "time_known": n["time_known"],
            "western": west, "running": still_running(hits, told, west), "gochara": gochara_hits(n, start, end, reference or {}, entry),
            "dasha": dasha_items(n, start, end, entry)}
