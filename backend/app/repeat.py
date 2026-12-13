"""Repeating stickers: schedule rules and the scheduler pass that creates the next sticker.

Rules
  daily     every N days, counted from the start date
  weekdays  Monday to Friday, except public holidays of the organisation's country
  weekly    on the chosen ISO weekdays, every N weeks (weeks counted from the start date's week)
  monthly   on day D of every N-th month; D past the month's end means its last day (31 → 30 Apr, 28/29 Feb)

Decisions
  * "Today" is the owner's local date, the same zone the digests use.
  * A missed run (server was off for a week) creates one sticker, not a pile of them, then jumps to the next date.
  * While the previous sticker of the series is still open, no duplicate is added: the open one stays on the board
    (it is already overdue if it had a deadline). The series simply moves to its next date.
  * If the sticker cannot be created any more (recipient left, owner deactivated) the series stops itself and says why.
"""

import calendar
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import holidays_cal
from . import stickers as lc
from .models import ChecklistItem, Recurrence, Status, Sticker, User

log = logging.getLogger("planner.repeat")

FREQS = ("daily", "weekdays", "weekly", "monthly")
OPEN = lc.ACTIVE | {Status.snoozed}
HORIZON = 800  # days to look ahead for the next date; any valid rule matches far sooner


def local_today(user: User, now: datetime | None = None) -> date:
    now = now or datetime.now(timezone.utc)
    try:
        return now.astimezone(ZoneInfo(user.timezone)).date()
    except Exception:  # noqa: BLE001 - unknown zone name
        return now.astimezone(ZoneInfo("Europe/Moscow")).date()


def validate(freq: str, every: int, weekdays: str, monthday: int | None) -> None:
    if freq not in FREQS:
        raise HTTPException(422, "repeat.bad_rule")
    if not 1 <= every <= 12:
        raise HTTPException(422, "repeat.bad_rule")
    if freq == "weekly" and (not weekdays or any(c not in "1234567" for c in weekdays)):
        raise HTTPException(422, "repeat.bad_rule")
    if freq == "monthly" and not (monthday and 1 <= monthday <= 31):
        raise HTTPException(422, "repeat.bad_rule")


def matches(r: Recurrence, d: date) -> bool:
    if d < r.start_date:
        return False
    every = max(1, r.every or 1)
    if r.freq == "daily":
        return (d - r.start_date).days % every == 0
    if r.freq == "weekdays":  # working days: Monday to Friday, public holidays excluded
        return d.isoweekday() <= 5 and not holidays_cal.is_holiday(d)
    if r.freq == "weekly":
        if str(d.isoweekday()) not in (r.weekdays or ""):
            return False
        start_monday = r.start_date - timedelta(days=r.start_date.weekday())
        return ((d - start_monday).days // 7) % every == 0
    if r.freq == "monthly":
        months = (d.year - r.start_date.year) * 12 + d.month - r.start_date.month
        last = calendar.monthrange(d.year, d.month)[1]
        return months % every == 0 and d.day == min(r.monthday or 1, last)
    return False


def next_after(r: Recurrence, d: date) -> date | None:
    x = d + timedelta(days=1)
    for _ in range(HORIZON):
        if matches(r, x):
            return x
        x += timedelta(days=1)
    return None


def describe(r: Recurrence) -> dict:
    """Machine-readable rule for the client, which words it in the user's language."""
    return {"freq": r.freq, "every": r.every, "weekdays": r.weekdays, "monthday": r.monthday}


async def make_sticker(db: AsyncSession, r: Recurrence, owner: User, day: date) -> Sticker:
    deadline = day + timedelta(days=r.deadline_days) if r.deadline_days is not None else None
    s = await lc.create(
        db, owner, title=r.title, body=r.body, urgent=r.urgent, important=r.important, deadline=deadline,
        personal=r.personal, recipient_ids=list(r.recipient_ids or []),
    )
    s.recurrence_id = r.id
    for i, text in enumerate(r.checklist or []):
        db.add(ChecklistItem(sticker_id=s.id, text=str(text)[:300], position=i))
    r.last_sticker_id = s.id
    return s


async def tick(db: AsyncSession, now: datetime | None = None) -> dict:
    stats = {"created": 0, "skipped_open": 0, "stopped": 0}
    await holidays_cal.current(db)
    due = list(await db.scalars(select(Recurrence).where(Recurrence.active.is_(True))))
    for r in due:
        owner = await db.get(User, r.owner_id)
        if owner is None or not owner.is_active or owner.deleted_at is not None:
            r.active, r.error = False, "owner_inactive"
            stats["stopped"] += 1
            continue
        today = local_today(owner, now)
        if r.next_date > today:
            continue
        last = await db.get(Sticker, r.last_sticker_id) if r.last_sticker_id else None
        if last is not None and last.status in OPEN:
            stats["skipped_open"] += 1
        else:
            try:  # lc.create() refuses before it writes anything, so a failure leaves no half-made sticker
                await make_sticker(db, r, owner, today)
                stats["created"] += 1
            except HTTPException as e:
                r.active, r.error = False, str(e.detail)[:64]
                stats["stopped"] += 1
                log.info("repeat %s stopped: %s", r.id, e.detail)
                continue
        nxt = next_after(r, today)
        if nxt is None:
            r.active, r.error = False, "repeat.bad_rule"
        else:
            r.next_date = nxt
    await db.commit()
    return stats
