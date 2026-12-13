"""Weekly review: once a week (on the last of the person's working days) the board offers to go through
stickers that have not moved for a long time, and shows what got done during the week."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from fastapi import APIRouter
from sqlalchemy import func, select

from .. import repeat as rp
from .. import stickers as lc
from ..deps import DB, CurrentUser
from ..models import AuditEvent, PlacementRole, Sticker, User
from .stickers import StickerOut, board_stickers, listing

router = APIRouter(prefix="/api", tags=["review"])

STALE_DAYS = 14


def review_day(user: User) -> int:
    """ISO weekday of the review: the last working day of the week (Friday for 12345)."""
    days = [int(c) for c in (user.digest_days or "12345") if c.isdigit()]
    return max(days) if days else 5


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


class ReviewOut(BaseModel):
    due: bool          # today is the review day (or later in the week) and this week's review is not done yet
    done_this_week: bool
    stale: list[StickerOut]
    finished: int      # stickers I closed or resolved since Monday
    finished_titles: list[str]
    created: int       # stickers I wrote since Monday
    next_week: list[StickerOut]  # deadlines in the next 7 days


@router.get("/review", response_model=ReviewOut)
async def review(db: DB, user: CurrentUser) -> dict:
    today = rp.local_today(user)
    monday = week_start(today)
    try:
        tz = ZoneInfo(user.timezone)
    except Exception:  # noqa: BLE001
        tz = timezone.utc
    since = datetime.combine(monday, time(0), tzinfo=tz).astimezone(timezone.utc)
    board = await board_stickers(db, user)
    quiet = datetime.now(timezone.utc) - timedelta(days=STALE_DAYS)
    mine = [s for s in board if (p := lc.placement_of(s, user)) is not None and p.role != PlacementRole.delegate]
    stale = sorted((s for s in mine if s.updated_at <= quiet and s.status != lc.Status.delegated), key=lambda s: s.updated_at)
    nxt = [s for s in board if s.deadline and today <= s.deadline <= today + timedelta(days=7)]
    acted = select(AuditEvent.sticker_id).where(AuditEvent.actor_id == user.id, AuditEvent.at >= since,
                                                AuditEvent.action == "status", AuditEvent.data["new"].as_string().in_(["resolved", "closed"]))
    finished = list(await db.scalars(select(Sticker).where(Sticker.id.in_(acted)).order_by(Sticker.id.desc())))
    created = await db.scalar(select(func.count()).select_from(Sticker).where(Sticker.author_id == user.id, Sticker.created_at >= since))
    done = user.review_at is not None and user.review_at >= monday
    return {
        "due": not done and today.isoweekday() >= review_day(user),
        "done_this_week": done,
        "stale": await listing(db, user, stale[:30]),
        "finished": len(finished),
        "finished_titles": [s.title for s in finished[:8]],
        "created": created or 0,
        "next_week": await listing(db, user, sorted(nxt, key=lambda s: s.deadline)[:10]),
    }


@router.post("/review/done", status_code=204)
async def review_done(db: DB, user: CurrentUser) -> None:
    user.review_at = rp.local_today(user)
    await db.commit()
