"""Mini App endpoints for paid readings: browsing and booking (users) and the partner dashboard."""
from __future__ import annotations

import base64
import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from . import db, heavy, readings
from .api import _chart_out, current_user
from .config import settings
from .ratelimit import check

router = APIRouter(prefix="/api")


# ───────────── users ─────────────

@router.get("/readers")
async def list_readers(lang: str = "", user: dict = Depends(current_user)):
    return {"readers": await readings.listing(lang or None), "langs": list(readings.LANGS),
            "terms_version": readings.TERMS_VERSION}


@router.get("/readers/{rid}/photo")
async def reader_photo(rid: int, draft: int = 0):
    r = await readings.by_id(rid)
    data = r and (r["photo_draft"] if draft and r["photo_draft"] is not None else r["photo"])
    if not data:
        raise HTTPException(404)
    return Response(bytes(data), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


class OrderIn(BaseModel):
    reader_id: int
    service_id: str = Field(max_length=12)
    profile_id: int
    question: str = Field("", max_length=1500)
    terms: bool


@router.post("/readings/order")
async def order(body: OrderIn, request: Request, user: dict = Depends(current_user)):
    if not body.terms:
        raise HTTPException(400, "terms")
    check(user["id"], "light")
    try:
        o = await readings.create_order(user["id"], body.reader_id, body.service_id, body.profile_id, body.question,
                                        user["lang"])
    except OverflowError:
        raise HTTPException(409, "busy")
    except PermissionError:
        raise HTTPException(400, "self")
    except LookupError as e:
        raise HTTPException(404, str(e))
    from .bot.readings_bot import invoice_link
    return {"order_id": o["id"], "stars": o["stars"], "link": await invoice_link(request.app.state.bot, o, user["lang"])}


@router.get("/readings/mine")
async def mine(user: dict = Depends(current_user)):
    rows = await db.pool().fetch(
        """SELECT o.id, o.status, o.stars, o.created_at, o.due_at, o.rating, o.service->>'title' AS title,
                  r.card->>'name' AS reader FROM reading_orders o JOIN readers r ON r.id=o.reader_id
           WHERE o.user_id=$1 AND o.status <> 'awaiting_payment' ORDER BY o.id DESC LIMIT 50""", user["id"])
    return [{**dict(r), "created_at": r["created_at"].isoformat(), "due_at": r["due_at"] and r["due_at"].isoformat()}
            for r in rows]


# ───────────── partners ─────────────

async def reader_user(user: dict = Depends(current_user)) -> dict:
    r = await readings.by_user(user["id"])
    if not r:
        raise HTTPException(403, "not_reader")
    return {"user": user, "reader": r}


@router.get("/reader/me")
async def reader_me(ctx: dict = Depends(reader_user)):
    r = ctx["reader"]
    per_usd = await readings.rate()
    return {"id": r["id"], "status": r["status"], "house": r["is_house"], "card": readings._jl(r["card"]) or {},
            "services": readings._jl(r["services"]) or [], "draft": readings._jl(r["draft"]),
            "draft_status": r["draft_status"], "draft_note": r["draft_note"], "has_photo": r["photo"] is not None,
            "has_photo_draft": r["photo_draft"] is not None, "max_open": r["max_open"],
            "open": await readings.open_count(r["id"]), "commission_pct": r["commission_pct"],
            "review_left": r["review_left"], "terms_at": r["terms_at"] and r["terms_at"].isoformat(),
            "stars_per_usd": per_usd, "langs": list(readings.LANGS), "delivery": list(readings.DELIVERY),
            "ledger": await readings.ledger(r["id"])}


@router.post("/reader/terms")
async def reader_terms(ctx: dict = Depends(reader_user)):
    await db.pool().execute("UPDATE readers SET terms_at=now() WHERE id=$1", ctx["reader"]["id"])
    return {"ok": True}


class DraftIn(BaseModel):
    card: dict
    services: list


@router.post("/reader/draft")
async def reader_draft(body: DraftIn, request: Request, ctx: dict = Depends(reader_user)):
    r, user = ctx["reader"], ctx["user"]
    if not r["terms_at"]:
        raise HTTPException(400, "terms")
    check(user["id"], "light")
    try:
        state = await readings.save_draft(user["id"], body.card, body.services, user["id"] in settings.admin_ids)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if state == "pending":
        from .bot.readings_bot import notify_draft
        await notify_draft(request.app.state.bot, r["id"])
    return {"state": state}


class PhotoIn(BaseModel):
    data: str = Field(max_length=400_000)       # data:image/jpeg;base64,… resized in the browser (≤256 px)


@router.post("/reader/photo")
async def reader_photo_upload(body: PhotoIn, ctx: dict = Depends(reader_user)):
    head, _, b64 = body.data.partition(",")
    if not head.startswith("data:image/jpeg"):
        raise HTTPException(400, "jpeg")
    raw = base64.b64decode(b64, validate=True)
    if len(raw) > 250_000 or raw[:3] != b"\xff\xd8\xff":
        raise HTTPException(400, "image")
    await db.pool().execute("UPDATE readers SET photo_draft=$2 WHERE id=$1", ctx["reader"]["id"], raw)
    return {"ok": True}


@router.get("/reader/orders")
async def reader_orders(ctx: dict = Depends(reader_user)):
    rows = await db.pool().fetch(
        """SELECT o.*, u.first_name FROM reading_orders o JOIN users u ON u.id=o.user_id
           WHERE o.reader_id=$1 AND o.status IN ('paid','review','delivered','refunded') ORDER BY o.id DESC LIMIT 60""",
        ctx["reader"]["id"])
    out = []
    for o in rows:
        out.append({"id": o["id"], "status": o["status"], "stars": o["stars"], "question": o["question"],
                    "lang": o["lang"], "first_name": o["first_name"], "service": readings._jl(o["service"]),
                    "profile": readings._jl(o["profile"]), "due_at": o["due_at"] and o["due_at"].isoformat(),
                    "created_at": o["created_at"].isoformat(), "rating": o["rating"]})
    return out


@router.get("/reader/orders/{oid}/chart")
async def reader_order_chart(oid: int, theme: str = "dark", ctx: dict = Depends(reader_user)):
    o = await readings.order(oid)
    is_admin = ctx["user"]["id"] in settings.admin_ids
    if not o or (o["reader_id"] != ctx["reader"]["id"] and not is_admin):
        raise HTTPException(404)
    check(ctx["user"]["id"], "chart")
    from .astro.engine import compute
    snap = readings._jl(o["profile"])
    c = await heavy.run(compute, readings.snapshot_birth(snap))
    out = await heavy.run(_chart_out, c, "north", o["lang"], theme)
    out["profile"] = snap
    out["question"] = o["question"]
    out["service"] = readings._jl(o["service"])
    return json.loads(json.dumps(out, default=str))
