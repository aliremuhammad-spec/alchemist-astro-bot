"""Per-user sliding-window limits for CPU-heavy endpoints (the free instance has 0.1 CPU, so one script
hammering /api/chart would slow the bot down for everyone)."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import HTTPException

from .config import settings

_hits: dict[tuple[int, str], deque] = defaultdict(deque)
LIMITS = {"chart": (12, 60), "view": (40, 60), "synastry": (10, 60), "light": (60, 60),
          "send": (4, 600),          # chart images + texts sent to the chat
          "card": (10, 600),         # daily cards sent to the chat
          "feedback": (5, 3600),
          "guide": (3, 600),         # the user guide PDF sent to the chat     # each one pings every admin
          "ip": (120, 60)}           # login-free routes (cities, sky), keyed by IP


def check_ip(request, kind: str = "ip") -> None:
    ip = (request.client.host if request.client else "") or "?"
    check(hash(ip) & 0x7FFFFFFFFFFF, kind)


def check(uid: int, kind: str) -> None:
    if uid in settings.admin_ids:
        return
    n, window = LIMITS[kind]
    q = _hits[(uid, kind)]
    now = time.monotonic()
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, "too_many_requests")
    q.append(now)
    if len(_hits) > 50_000:  # keep memory bounded
        for k in [k for k, v in _hits.items() if not v or now - v[-1] > 600]:
            _hits.pop(k, None)
