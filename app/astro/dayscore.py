"""Love, work and energy of a sign on one day, 3 to 10, from where the planets really are.

The same date and sign always give the same three numbers; nothing is random and nobody writes them by hand.
Ali chose the shape of the rule (31 Dec 2026): each area listens to its own planets, and the Moon is the loudest,
because she is what changes from one day to the next. For each area:

  1. every planet in WEIGHT is judged by its place counted from the sign (1 = in the sign itself): PLACE;
     a friendly planet standing in the area's own houses (AREA) gets a little more, the Moon a lot (MOON_AREA);
  2. the Moon's aspect that day with the planet that rules the area is added (ASPECT, within ORB degrees);
  3. the day is sampled eight times and averaged, so a Moon that changes sign at noon counts half and half;
  4. the sum is put on the 3-10 scale by the mean and spread it has over four years (SCALE, see calibrate())."""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

from . import ephem

BODY = {"sun": 0, "moon": 1, "mercury": 2, "venus": 3, "mars": 4, "jupiter": 5, "saturn": 6}
AREAS = ("love", "work", "energy")
WEIGHT = {"love": {"moon": 4.0, "venus": 3.0, "jupiter": 1.0, "mars": .7, "saturn": .7},
          "work": {"moon": 4.0, "mercury": 2.5, "sun": 1.2, "jupiter": 1.0, "saturn": .9},
          "energy": {"moon": 4.0, "mars": 3.0, "sun": 1.5, "jupiter": .7}}
#        in it   2nd    3rd      4th       5th       6th      7th      8th      9th      10th      11th     12th
PLACE = (1.0,    0.0,   0.6,     -0.7,     1.0,      -0.3,    -0.4,    -0.5,    1.0,     -0.3,     0.6,     -0.5)
PRESS = {("saturn", a): -.6 for a in AREAS} | {("mars", "love"): -.6}      # in the sign itself these two press on it
HARD = ("mars", "saturn")
AREA = {"love": (5, 7), "work": (6, 10), "energy": (1, 3)}
MOON_AREA = {"love": (4, 5, 7), "work": (2, 6, 10), "energy": (1, 3, 9)}   # the houses the Moon lights up for each area
RULER = {"love": "venus", "work": "mercury", "energy": "mars"}
ASPECT = {0: 1.2, 60: .9, 90: -1.2, 120: 1.2, 180: -1.0}
ORB = 6.0
SAMPLES = 8
SCALE = {"love": (1.486, 2.684), "work": (1.876, 2.761), "energy": (1.695, 3.42)}     # area -> (mean, spread)


@lru_cache(maxsize=64)
def _sky(day: date) -> tuple[dict[str, float], ...]:
    E, start = ephem._lib(), day.toordinal() + 1721424.5
    out = []
    for i in range(SAMPLES):
        jd = start + (i + .5) / SAMPLES
        out.append({k: float(E.calc_ut(jd, n, 0)[0][0]) % 360.0 for k, n in BODY.items()})
    return tuple(out)


def raw(day: date, sign: int, area: str) -> float:
    total = 0.0
    for sky in _sky(day):
        for p, w in WEIGHT[area].items():
            place = (int(sky[p] // 30) - sign) % 12 + 1
            v = PRESS.get((p, area), PLACE[0]) if place == 1 else PLACE[place - 1]
            if p == "moon":                          # half her place, half which house she lights up: without this
                v = .4 * v + (1.0 if place in MOON_AREA[area] else -.15)      # the three numbers move together
            elif place in AREA[area] and p not in HARD:
                v += .6
            total += w * v
        gap = abs((sky["moon"] - sky[RULER[area]] + 180) % 360 - 180)
        total += sum(2.5 * v * (1 - abs(gap - a) / ORB) for a, v in ASPECT.items() if abs(gap - a) < ORB)
    return total / SAMPLES


def scores(day: date, sign: int) -> dict[str, int]:
    return dict(_scores(day, sign))


@lru_cache(maxsize=256)
def _scores(day: date, sign: int) -> dict[str, int]:
    out = {}
    for area in AREAS:
        mean, spread = SCALE[area]
        out[area] = max(3, min(10, round(6.6 + 1.7 * (raw(day, sign, area) - mean) / spread)))
    return out


def calibrate(first: date = date(2025, 1, 1), days: int = 1461, step: int = 5) -> dict:
    """The numbers in SCALE. Run again after any change to the tables above."""
    from statistics import mean, pstdev
    ds = [first + timedelta(days=i) for i in range(0, days, step)]
    xs = {a: [raw(d, s, a) for d in ds for s in range(12)] for a in AREAS}
    return {a: (round(mean(x), 3), round(pstdev(x), 3)) for a, x in xs.items()}
