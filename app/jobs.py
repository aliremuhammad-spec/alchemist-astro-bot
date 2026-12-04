"""Long sends to every user (monthly announcement, admin broadcasts) that survive restarts.

Each job is a row in `jobs` with a cursor (the last user id handled). Progress is saved every few
users, so after a redeploy the job resumes from where it stopped instead of starting over or dying.
A short lease (locked_until) stops two instances, e.g. during a Render deploy overlap, from running
the same job at once."""
from __future__ import annotations

import asyncio
import json
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

from . import db, tg

log = logging.getLogger("jobs")
LEASE = 120          # seconds; renewed with every saved batch
BATCH = 20           # users per progress save
_tasks: set[asyncio.Task] = set()     # strong refs: the loop only keeps weak ones


def spawn(coro) -> asyncio.Task:
    """create_task that is neither garbage-collected mid-run nor silent about its errors."""
    task = asyncio.create_task(coro)
    _tasks.add(task)

    def _done(t: asyncio.Task) -> None:
        _tasks.discard(t)
        if not t.cancelled() and t.exception():
            log.error("background task failed", exc_info=t.exception())
    task.add_done_callback(_done)
    return task


async def start(bot: Bot, kind: str, payload: dict, report_to: int | None = None) -> int:
    job_id = await db.pool().fetchval(
        "INSERT INTO jobs(kind,payload,report_to) VALUES($1,$2::jsonb,$3) RETURNING id",
        kind, json.dumps(payload, ensure_ascii=False), report_to)
    spawn(_run(bot, job_id))
    return job_id


async def resume_all(bot: Bot) -> None:
    """At boot: pick up unfinished jobs from the last two days."""
    try:
        rows = await db.pool().fetch(
            "SELECT id FROM jobs WHERE status='running' AND created_at > now() - interval '2 days' ORDER BY id")
    except Exception:
        log.exception("resume jobs failed")
        return
    for r in rows:
        spawn(_run(bot, r["id"], wait_for_lease=True))


async def _claim(job_id: int):
    return await db.pool().fetchrow(
        f"""UPDATE jobs SET locked_until = now() + interval '{LEASE} seconds'
            WHERE id=$1 AND status='running' AND (locked_until IS NULL OR locked_until < now())
            RETURNING *""", job_id)


async def _deliver(bot: Bot, kind: str, payload: dict, uid: int, lang: str) -> bool | None:
    if kind == "announce":
        from . import announce
        return await tg.send(bot, uid, announce.text(lang, payload["month"]), announce.button(lang))
    if kind == "broadcast_text":
        return await tg.send(bot, uid, payload["text"])
    if kind == "broadcast_copy":
        for attempt in (1, 2):
            try:
                await bot.copy_message(uid, payload["from_chat"], payload["message_id"])
                return True
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after + 1)
            except Exception as e:  # noqa: BLE001
                return False if tg.is_permanent(e) else None
        return None
    raise ValueError(f"unknown job kind {kind}")


async def _run(bot: Bot, job_id: int, wait_for_lease: bool = False) -> None:
    job = await _claim(job_id)
    if not job and wait_for_lease:          # the old instance may still hold it during a deploy
        await asyncio.sleep(LEASE + 5)
        job = await _claim(job_id)
    if not job:
        return
    kind, payload = job["kind"], job["payload"]
    if isinstance(payload, str):
        payload = json.loads(payload)
    cursor, ok, fail = job["cursor_id"], job["ok"], job["fail"]
    p = db.pool()
    while True:
        if payload.get("ids") is not None:     # a segment picked when the job was created
            rows = await p.fetch("""SELECT id, lang FROM users WHERE NOT blocked AND id > $1
                                    AND id = ANY($3::bigint[]) ORDER BY id LIMIT $2""", cursor, BATCH, payload["ids"])
        else:
            rows = await p.fetch("SELECT id, lang FROM users WHERE NOT blocked AND id > $1 ORDER BY id LIMIT $2",
                                 cursor, BATCH)
        if not rows:
            break
        gone = []
        for r in rows:
            lang = "en" if r["lang"] == "en" else "ar"
            res = await _deliver(bot, kind, payload, r["id"], lang)
            if res is True:
                ok += 1
            else:
                fail += 1
                if res is False:
                    gone.append(r["id"])
            await asyncio.sleep(0.05)          # ~20 msg/s, under Telegram's broadcast limit
        cursor = rows[-1]["id"]
        if gone:
            await p.execute("UPDATE users SET blocked=TRUE WHERE id = ANY($1::bigint[])", gone)
        await p.execute(
            f"""UPDATE jobs SET cursor_id=$2, ok=$3, fail=$4, locked_until = now() + interval '{LEASE} seconds'
                WHERE id=$1""", job_id, cursor, ok, fail)
    await p.execute("UPDATE jobs SET status='done', locked_until=NULL WHERE id=$1", job_id)
    log.info("job %s (%s) done: ok=%d fail=%d", job_id, kind, ok, fail)
    if kind == "announce":
        await db.event(None, "monthly_announced", f"{payload.get('month')}:{ok}/{ok + fail}")
    if job["report_to"]:
        label = {"announce": f"إشعار توقعات {payload.get('month')}", "broadcast_text": "الإرسال من لوحة الإدارة",
                 "broadcast_copy": "البث"}.get(kind, kind)
        await tg.send(bot, job["report_to"], f"✅ انتهى {label}: وصل {ok}، فشل {fail}")
