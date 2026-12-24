"""Nightly backup of the user data, sent to the admins on Telegram as a .json.gz file.

The private interpretation databases and the GitHub forecast tables are left out:
they are big and can be uploaded / fetched again. Restore with scripts/restore_backup.py."""
from __future__ import annotations

import gzip
import json
import logging
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.types import BufferedInputFile

from . import db
from .config import settings

log = logging.getLogger("backup")

# parents before children, so a restore can insert in this order
TABLES = ["users", "profiles", "daily_prefs", "broadcast_chats", "subscriptions", "payments",
          "referrals", "founders", "report_log", "notices", "feedback", "kv", "ad_tickets", "ad_events", "ad_flags", "erased",
          "match_invites", "matches", "main_changes", "relocations", "weekly_transits",
          "booking_requests", "booking_inbox"]
# Never put these kv keys in a file that leaves the server: the private DBs, and the salt that keeps the
# fingerprints of deleted accounts one-way (with it, the fingerprints could be matched to ids).
SKIP_KV = ("interp", "compat", "acgdb", "timingdb", "erase_salt", "backup_msgs")
KEEP_DAYS = 30                      # promised in docs/PRIVACY.md


async def dump() -> tuple[bytes, dict[str, int]]:
    data: dict[str, list] = {}
    counts: dict[str, int] = {}
    async with db.pool().acquire() as c:
        for t in TABLES:
            rows = await c.fetch(f"SELECT row_to_json(x)::text AS j FROM {t} x")
            items = [json.loads(r["j"]) for r in rows]
            if t == "kv":
                items = [i for i in items if not str(i.get("key", "")).startswith(SKIP_KV)]
            data[t] = items
            counts[t] = len(items)
    doc = {"app": "alchemist-astro-bot", "version": 1,
           "created_at": datetime.now(timezone.utc).isoformat(), "tables": data}
    from starlette.concurrency import run_in_threadpool
    raw = await run_in_threadpool(lambda: gzip.compress(json.dumps(doc, ensure_ascii=False, default=str).encode(), 9))
    return raw, counts


async def target() -> list[int]:
    """A private channel set with /backupchat (the bot can delete old files there), else the admins."""
    ch = await db.kv_get("backup_chat", "")
    return [int(ch)] if ch else sorted(settings.admin_ids)


async def _remember(chat_id: int, message_id: int) -> None:
    items = json.loads(await db.kv_get("backup_msgs", "[]") or "[]")
    items.append({"c": chat_id, "m": message_id, "t": int(datetime.now(timezone.utc).timestamp())})
    await db.kv_set("backup_msgs", json.dumps(items[-200:]))


async def prune(bot: Bot) -> int:
    """Delete backup files older than KEEP_DAYS. Works in a channel where the bot is an admin;
    in a private chat Telegram only lets a bot delete messages younger than 48 hours."""
    items = json.loads(await db.kv_get("backup_msgs", "[]") or "[]")
    cutoff = int(datetime.now(timezone.utc).timestamp()) - KEEP_DAYS * 86400
    keep, gone = [], 0
    for it in items:
        if it["t"] >= cutoff:
            keep.append(it)
            continue
        try:
            await bot.delete_message(it["c"], it["m"])
            gone += 1
        except Exception as e:  # too old for a private chat, or already deleted by hand
            log.info("backup %s/%s not deleted: %s", it["c"], it["m"], e)
    if len(keep) != len(items):
        await db.kv_set("backup_msgs", json.dumps(keep))
    return gone


async def send(bot: Bot, to: list[int] | None = None) -> dict[str, int]:
    raw, counts = await dump()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M")
    caption = (f"🗄 نسخة احتياطية {stamp} UTC\n"
               f"مستخدمين {counts['users']} · خرائط {counts['profiles']} · اشتراكات {counts['subscriptions']} · "
               f"دفعات {counts['payments']}\nالحجم {len(raw) / 1024:.0f} KB · للاسترجاع: scripts/restore_backup.py")
    for uid in to or await target():
        try:
            msg = await bot.send_document(uid, BufferedInputFile(raw, filename=f"alchemist-backup-{stamp}.json.gz"),
                                          caption=caption, disable_notification=True)
            await _remember(uid, msg.message_id)
        except Exception as e:  # an admin who never opened the bot, etc.
            log.warning("backup to %s failed: %s", uid, e)
    return counts


async def send_content(bot: Bot, to: int) -> dict[str, int]:
    """The private interpretation databases, one .json.gz each, to the admin who asked. No user data in them, so
    they are not in the 30-day deletion list. Each file can be uploaded again from the dashboard as it is."""
    from starlette.concurrency import run_in_threadpool

    from . import interp
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sent = {}
    for kind, store in interp.STORES.items():
        if not store.ready():
            continue
        n = store.status()["entries"]
        raw = await run_in_threadpool(store.export_gz)
        await bot.send_document(to, BufferedInputFile(raw, filename=f"alchemist-db-{kind}-{stamp}.json.gz"),
                                caption=f"📚 {kind} · {n} · {len(raw) / 1024 / 1024:.1f} MB", disable_notification=True)
        sent[kind] = n
    return sent


async def nightly(bot: Bot) -> None:
    try:
        await send(bot)
        await prune(bot)
    except Exception as e:
        log.exception("nightly backup failed")
        for uid in settings.admin_ids:
            try:
                await bot.send_message(uid, f"⚠️ فشلت النسخة الاحتياطية الليلية: {str(e)[:300]}")
            except Exception:
                pass
