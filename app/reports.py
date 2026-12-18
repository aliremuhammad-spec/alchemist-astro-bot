"""One-at-a-time PDF report queue.

Render's free instance has 0.1 CPU and 512 MB: two WeasyPrint renders at once can exhaust memory, and a
burst (say, launch day) would time out HTTP requests. Requests are therefore accepted immediately, queued,
built one by one by a single worker, and delivered to the user's chat. Quota is charged only on delivery.
"""
from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from aiogram import Bot
from aiogram.types import BufferedInputFile
from fastapi.concurrency import run_in_threadpool

log = logging.getLogger(__name__)

_FAILED = {
    "ar": "⚠️ صار خطأ أثناء تجهيز التقرير، وما انحسب عليك. جرّب مرة تانية بعد شوي.",
    "en": "⚠️ Something went wrong while preparing the report; it was not counted. Please try again shortly.",
    "ru": "⚠️ При подготовке отчёта произошла ошибка, он не был засчитан. Попробуйте ещё раз чуть позже.",
    "kk": "⚠️ Есепті дайындау кезінде қате шықты, ол есептелмеді. Сәл кейінірек қайталап көріңіз.",
}


@dataclass
class Job:
    uid: int
    kind: str                                   # natal | synastry
    lang: str
    build: Callable[[], tuple[bytes, str, str]]  # -> (pdf, filename, caption); runs in a thread
    on_done: Callable[[], Awaitable[None]]       # charge quota / log usage
    queued_at: float = field(default_factory=lambda: asyncio.get_event_loop().time())


_queue: asyncio.Queue[Job] | None = None
_pending: dict[int, Job] = {}
_running: Job | None = None
_worker: asyncio.Task | None = None


PENDING_KEY = "reports_pending"     # who was waiting when the server stopped (the queue lives in memory)


def start(bot: Bot) -> None:
    global _queue, _worker
    _queue = asyncio.Queue()
    _worker = asyncio.create_task(_work(bot))
    from . import jobs
    jobs.spawn(_tell_interrupted(bot))


async def _save_pending() -> None:
    import json
    from . import db
    items = [{"u": j.uid, "l": j.lang} for j in _pending.values()]
    try:
        await db.kv_set(PENDING_KEY, json.dumps(items))
    except Exception:
        log.warning("could not save pending reports")


async def _tell_interrupted(bot: Bot) -> None:
    """After a restart, tell anyone whose report was still queued to ask again (nothing was charged)."""
    import json
    from . import db
    try:
        items = json.loads(await db.kv_get(PENDING_KEY, "[]") or "[]")
        if not items:
            return
        await db.kv_set(PENDING_KEY, "[]")
    except Exception:
        return
    for it in items:
        try:
            await bot.send_message(it["u"], "⚠️ انعاد تشغيل الخادم قبل ما يخلص تقريرك، وما انحسب عليك. "
                                            "اطلبه مرة تانية من التطبيق." if it.get("l") != "en" else
                                   "⚠️ The server restarted before your report was ready; it was not counted. "
                                   "Please request it again from the app.")
        except Exception:
            pass


def busy(uid: int) -> bool:
    return uid in _pending


def position(uid: int) -> int:
    """1 = being built now."""
    if _running and _running.uid == uid:
        return 1
    order = [j.uid for j in list(_queue._queue)] if _queue else []  # noqa: SLF001
    return (order.index(uid) + 1 + (1 if _running else 0)) if uid in order else 0


async def enqueue(job: Job) -> int:
    if job.uid in _pending:
        raise RuntimeError("report_in_progress")
    _pending[job.uid] = job
    await _queue.put(job)
    await _save_pending()
    return position(job.uid)


async def _work(bot: Bot) -> None:
    global _running
    while True:
        job = await _queue.get()
        _running = job
        delivered = False
        try:
            from . import heavy
            pdf, filename, caption = await heavy.run(job.build)
            del_msg = await bot.send_document(job.uid, BufferedInputFile(pdf, filename), caption=caption)
            delivered = bool(del_msg)
            del pdf
            await job.on_done()
        except Exception as e:
            if delivered:      # the user has the PDF; only the bookkeeping failed, don't tell them it failed
                log.exception("report %s for %s delivered but on_done failed", job.kind, job.uid)
                continue
            log.exception("report %s for %s failed", job.kind, job.uid)
            try:
                await bot.send_message(job.uid, _FAILED.get(job.lang, _FAILED["en"]))
            except Exception:
                pass
            del e
        finally:
            from . import heavy
            heavy.release_memory()
            _running = None
            _pending.pop(job.uid, None)
            _queue.task_done()
            await _save_pending()
