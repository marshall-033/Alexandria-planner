"""AI helper endpoints: admin setup, and the two on-click helpers for everyone."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import ai
from ..deps import DB, AdminUser, CurrentUser
from ..models import Comment
from .stickers import load

router = APIRouter(prefix="/api", tags=["ai"])


class AiIn(BaseModel):
    url: str = Field(min_length=8, max_length=300, pattern=r"^https?://")
    model: str = Field(min_length=1, max_length=120)
    api_key: str | None = Field(default=None, max_length=400)  # None = keep the saved one


@router.get("/admin/ai")
async def get_ai(db: DB, _: AdminUser) -> dict:
    return ai.public(await ai.load(db))


@router.put("/admin/ai")
async def put_ai(data: AiIn, db: DB, _: AdminUser) -> dict:
    """Saves only after the model really answers."""
    cfg = {**await ai.load(db), "enabled": True, "url": data.url.strip(), "model": data.model.strip()}
    if data.api_key:
        cfg["api_key"] = data.api_key.strip()
    try:
        await ai.chat(cfg, "Reply with one word.", "Say OK.", timeout=90)
    except ai.AIError as e:
        raise HTTPException(422, f"ai.failed:{e}") from None
    await ai.save(db, cfg)
    await db.commit()
    return ai.public(cfg)


@router.delete("/admin/ai", status_code=204)
async def delete_ai(db: DB, _: AdminUser) -> None:
    await ai.save(db, {**await ai.load(db), "enabled": False})
    await db.commit()


async def ready(db) -> dict:
    cfg = await ai.load(db)
    if not cfg["enabled"]:
        raise HTTPException(409, "ai.off")
    return cfg


class SuggestIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    today: date | None = None  # the person's own date: their time zone decides "tomorrow"


@router.post("/ai/suggest")
async def suggest(data: SuggestIn, db: DB, user: CurrentUser) -> dict:
    cfg = await ready(db)
    try:
        return await ai.suggest(cfg, data.title, data.body, user.locale, data.today or date.today())
    except ai.AIError as e:
        raise HTTPException(502, f"ai.failed:{e}") from None


@router.post("/ai/summary/{sticker_id}")
async def summary(sticker_id: int, db: DB, user: CurrentUser) -> dict:
    cfg = await ready(db)
    s = await load(db, sticker_id, user)
    rows = (await db.scalars(select(Comment).where(Comment.sticker_id == s.id).order_by(Comment.id))).all()
    msgs = [(c.author.display_name, c.body) for c in rows if c.body]
    if not msgs:
        raise HTTPException(409, "ai.nothing")
    try:
        return {"text": await ai.summary(cfg, s.title, s.body or "", msgs, user.locale)}
    except ai.AIError as e:
        raise HTTPException(502, f"ai.failed:{e}") from None
