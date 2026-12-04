"""One gate for CPU- and memory-heavy work (charts, synastry, PNG renders, PDFs).

The free instance has 0.1 CPU and 512 MB. Running many chart builds at once doesn't make any of them
faster; it only stacks memory until the container is killed. So at most SLOTS heavy jobs run together
and the rest wait their turn (the event loop stays free for the bot meanwhile)."""
from __future__ import annotations

import asyncio
import ctypes
import gc
import logging

from starlette.concurrency import run_in_threadpool

log = logging.getLogger(__name__)
SLOTS = 2
_sem: asyncio.Semaphore | None = None


def _gate() -> asyncio.Semaphore:
    global _sem
    if _sem is None:
        _sem = asyncio.Semaphore(SLOTS)
    return _sem


async def run(fn, *args, **kwargs):
    async with _gate():
        return await run_in_threadpool(fn, *args, **kwargs)


def release_memory() -> None:
    """Give freed memory back to the OS after a big job (a PDF peaks around 350 MB)."""
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except Exception:  # not glibc
        pass
