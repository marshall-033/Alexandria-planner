"""Checklists inside stickers, repeating stickers, personal templates, the clean-days streak."""

from datetime import date, timedelta

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update

from ..regions import get_region
from .. import holidays_cal
from .. import repeat as rp
from .. import stickers as lc
from .. import streak as sk
from ..deps import DB, CurrentUser
from ..models import ChecklistItem, PlacementRole, Recurrence, Sticker, StickerTemplate, User
from .stickers import StickerDetail, StickerIn, board_stickers, detail, load

router = APIRouter(prefix="/api", tags=["extras"])

MAX_ITEMS = 50


# ---------------------------------------------------------------- checklist


def can_check(s: Sticker, user: User) -> bool:
    """The author and the people handling the sticker; never once it is archived."""
    if s.status in lc.ARCHIVED:
        return False
    if s.author_id == user.id:
        return True
    p = lc.placement_of(s, user)
    return p is not None and p.role in (PlacementRole.recipient, PlacementRole.delegate)


class ItemIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class ItemPatch(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    done: bool | None = None


class OrderIn(BaseModel):
    ids: list[int] = Field(max_length=MAX_ITEMS)


async def editable(db: DB, sticker_id: int, user: User) -> Sticker:
    s = await load(db, sticker_id, user)
    if not can_check(s, user):
        raise HTTPException(403, "sticker.action_not_allowed")
    return s


async def item_of(db: DB, s: Sticker, item_id: int) -> ChecklistItem:
    it = await db.get(ChecklistItem, item_id)
    if it is None or it.sticker_id != s.id:
        raise HTTPException(404, "checklist.not_found")
    return it


@router.post("/stickers/{sticker_id}/checklist", response_model=StickerDetail, status_code=201)
async def add_item(sticker_id: int, data: ItemIn, db: DB, user: CurrentUser) -> dict:
    s = await editable(db, sticker_id, user)
    n = await db.scalar(select(func.count()).select_from(ChecklistItem).where(ChecklistItem.sticker_id == s.id))
    if n >= MAX_ITEMS:
        raise HTTPException(422, "checklist.too_many")
    top = await db.scalar(select(func.max(ChecklistItem.position)).where(ChecklistItem.sticker_id == s.id))
    db.add(ChecklistItem(sticker_id=s.id, text=data.text.strip(), position=(top if top is not None else -1) + 1))
    await db.commit()
    return await detail(db, s, user)


@router.patch("/stickers/{sticker_id}/checklist/{item_id}", response_model=StickerDetail)
async def edit_item(sticker_id: int, item_id: int, data: ItemPatch, db: DB, user: CurrentUser) -> dict:
    s = await editable(db, sticker_id, user)
    it = await item_of(db, s, item_id)
    if data.text is not None:
        it.text = data.text.strip()
    if data.done is not None and data.done != it.done:
        it.done = data.done
        it.done_at = lc.utcnow() if data.done else None
        it.done_by_id = user.id if data.done else None
        lc.audit(db, s, user, "checked" if data.done else "unchecked", text=it.text)
    await db.commit()
    return await detail(db, s, user)


@router.delete("/stickers/{sticker_id}/checklist/{item_id}", response_model=StickerDetail)
async def delete_item(sticker_id: int, item_id: int, db: DB, user: CurrentUser) -> dict:
    s = await editable(db, sticker_id, user)
    await db.delete(await item_of(db, s, item_id))
    await db.commit()
    return await detail(db, s, user)


@router.put("/stickers/{sticker_id}/checklist/order", response_model=StickerDetail)
async def reorder(sticker_id: int, data: OrderIn, db: DB, user: CurrentUser) -> dict:
    s = await editable(db, sticker_id, user)
    items = {i.id: i for i in await db.scalars(select(ChecklistItem).where(ChecklistItem.sticker_id == s.id))}
    if sorted(data.ids) != sorted(items):
        raise HTTPException(422, "checklist.bad_order")
    for pos, iid in enumerate(data.ids):
        items[iid].position = pos
    await db.commit()
    return await detail(db, s, user)


# ---------------------------------------------------------------- repeating stickers


class RuleIn(BaseModel):
    freq: str = Field(pattern=r"^(daily|weekdays|weekly|monthly)$")
    every: int = Field(default=1, ge=1, le=12)
    weekdays: str = Field(default="", pattern=r"^[1-7]{0,7}$")
    monthday: int | None = Field(default=None, ge=1, le=31)


class RepeatIn(StickerIn):
    rule: RuleIn


class RepeatOut(BaseModel):
    id: int
    title: str
    personal: bool
    recipient_ids: list[int]
    rule: dict
    next_date: date
    active: bool
    error: str | None
    last_sticker_id: int | None


class RepeatCreated(BaseModel):
    repeat: RepeatOut
    sticker: StickerDetail | None  # None when today is not one of the rule's days


class RepeatPatch(BaseModel):
    active: bool


def repeat_out(r: Recurrence) -> dict:
    return dict(id=r.id, title=r.title, personal=r.personal, recipient_ids=list(r.recipient_ids or []), rule=rp.describe(r),
                next_date=r.next_date, active=r.active, error=r.error, last_sticker_id=r.last_sticker_id)


async def own_repeat(db: DB, rid: int, user: User) -> Recurrence:
    r = await db.get(Recurrence, rid)
    if r is None or r.owner_id != user.id:
        raise HTTPException(404, "repeat.not_found")
    return r


@router.get("/repeats", response_model=list[RepeatOut])
async def list_repeats(db: DB, user: CurrentUser) -> list[dict]:
    rows = await db.scalars(select(Recurrence).where(Recurrence.owner_id == user.id).order_by(Recurrence.active.desc(), Recurrence.next_date))
    return [repeat_out(r) for r in rows]


@router.post("/repeats", response_model=RepeatCreated, status_code=201)
async def create_repeat(data: RepeatIn, db: DB, user: CurrentUser) -> dict:
    """The schedule starts today. If today is one of its days, the first sticker is created right away."""
    rule = data.rule
    rp.validate(rule.freq, rule.every, rule.weekdays, rule.monthday)
    from ..mode import get_mode  # noqa: PLC0415

    personal = data.personal or await get_mode(db) == "solo"
    recipients = [] if personal else await lc.resolve_recipients(db, user, data.recipient_ids)
    today = rp.local_today(user)
    r = Recurrence(
        owner_id=user.id, title=data.title.strip()[:200], body=data.body.strip(), urgent=data.urgent, important=data.important,
        personal=personal, recipient_ids=recipients if data.recipient_ids else [], checklist=[t.strip() for t in data.checklist if t.strip()],
        deadline_days=(data.deadline - today).days if data.deadline and data.deadline >= today else None,
        freq=rule.freq, every=rule.every, weekdays="".join(sorted(set(rule.weekdays))), monthday=rule.monthday,
        start_date=today, next_date=today,
    )
    db.add(r)
    await db.flush()
    await holidays_cal.current(db)
    sticker = None
    if rp.matches(r, today):
        sticker = await rp.make_sticker(db, r, user, today)  # raises before writing if the recipient is wrong
    nxt = rp.next_after(r, today)
    if nxt is None:
        raise HTTPException(422, "repeat.bad_rule")
    r.next_date = nxt
    await db.commit()
    out = {"repeat": repeat_out(r), "sticker": None}
    if sticker is not None:
        s = await load(db, sticker.id, user)
        out["sticker"] = await detail(db, s, user)
    return out


@router.patch("/repeats/{rid}", response_model=RepeatOut)
async def toggle_repeat(rid: int, data: RepeatPatch, db: DB, user: CurrentUser) -> dict:
    r = await own_repeat(db, rid, user)
    if data.active and not r.active:
        today = rp.local_today(user)
        await holidays_cal.current(db)
        nxt = rp.next_after(r, today - timedelta(days=1))  # today itself still counts after a pause
        if nxt is None:
            raise HTTPException(422, "repeat.bad_rule")
        r.next_date, r.error = nxt, None
    r.active = data.active
    await db.commit()
    return repeat_out(r)


@router.delete("/repeats/{rid}", status_code=204)
async def delete_repeat(rid: int, db: DB, user: CurrentUser) -> None:
    r = await own_repeat(db, rid, user)
    # stickers already made stay, they just lose the link; done explicitly, not via ON DELETE SET NULL,
    # because SQLite enforces foreign keys only when the connection asks for it
    await db.execute(update(Sticker).where(Sticker.recurrence_id == r.id).values(recurrence_id=None))
    await db.delete(r)
    await db.commit()


# ---------------------------------------------------------------- templates


class TemplateIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=20000)
    urgent: bool = False
    important: bool = False
    personal: bool = False
    recipient_id: int | None = None
    checklist: list[str] = Field(default_factory=list, max_length=MAX_ITEMS)
    deadline_days: int | None = Field(default=None, ge=0, le=365)


class TemplateOut(TemplateIn):
    id: int


MAX_TEMPLATES = 50


@router.get("/templates", response_model=list[TemplateOut])
async def list_templates(db: DB, user: CurrentUser) -> list[StickerTemplate]:
    rows = await db.scalars(select(StickerTemplate).where(StickerTemplate.owner_id == user.id))
    return sorted(rows, key=lambda x: x.name.casefold())


@router.post("/templates", response_model=TemplateOut, status_code=201)
async def save_template(data: TemplateIn, db: DB, user: CurrentUser) -> StickerTemplate:
    """Saving under a name one already has replaces that template instead of making a twin."""
    fields = data.model_dump()
    fields["checklist"] = [t.strip()[:300] for t in data.checklist if t.strip()]
    fields["name"], fields["title"] = data.name.strip(), data.title.strip()
    # compared in Python: SQLite's lower() folds ASCII only, «Закупка» and «закупка» must still be one name
    mine = list(await db.scalars(select(StickerTemplate).where(StickerTemplate.owner_id == user.id)))
    same = next((x for x in mine if x.name.casefold() == fields["name"].casefold()), None)
    if same is not None:
        for k, v in fields.items():
            setattr(same, k, v)
        await db.commit()
        return same
    if len(mine) >= MAX_TEMPLATES:
        raise HTTPException(422, "template.too_many")
    t = StickerTemplate(owner_id=user.id, **fields)
    db.add(t)
    await db.commit()
    return t


@router.delete("/templates/{tid}", status_code=204)
async def delete_template(tid: int, db: DB, user: CurrentUser) -> None:
    res = await db.execute(delete(StickerTemplate).where(StickerTemplate.id == tid, StickerTemplate.owner_id == user.id))
    if not res.rowcount:
        raise HTTPException(404, "template.not_found")
    await db.commit()


# ---------------------------------------------------------------- streak


class StreakOut(BaseModel):
    count: int
    best: int
    today: bool
    workday: bool
    clean: bool
    milestone: int | None


@router.post("/streak", response_model=StreakOut)
async def streak(db: DB, user: CurrentUser) -> dict:
    """Looks at the board as it is now; a clean board on a working day adds today to the series."""
    today = rp.local_today(user)
    rows = await board_stickers(db, user)
    inbox = 0
    overdue = 0
    for s in rows:
        p = lc.placement_of(s, user)
        if p is not None and p.role == PlacementRole.recipient and p.quadrant is None:
            inbox += 1
        if s.deadline and s.deadline < today:
            overdue += 1
    state = sk.record(user, inbox, overdue, today)
    await db.commit()
    return state


# ---------------------------------------------------------------- import from other tools


MAX_IMPORT = 2000  # one person's real task list; more is a mistake or abuse


@router.post("/import")
async def import_tasks(request: Request, db: DB, user: CurrentUser, dry: bool = False) -> dict:
    """The body is the exported file. dry=true only reads it and tells what would come in."""
    from .. import importer

    data = await request.body()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "import.too_large")
    kind, items = importer.parse(data, month_first=await get_region(db) == "north_america")
    if len(items) > MAX_IMPORT:
        raise HTTPException(413, "import.too_many")
    out = {"kind": kind, "count": len(items), "sample": [{"title": i["title"], "quadrant": lc.Quadrant.from_flags(i["urgent"], i["important"]).value,
                                                          "deadline": i["deadline"]} for i in items[:5]]}
    if dry:
        return out
    for i in items:
        s = await lc.create(db, user, title=i["title"], body=i["body"], urgent=i["urgent"], important=i["important"],
                            deadline=i["deadline"], personal=True, source=f"import:{kind}")
        for n, text in enumerate(i["checklist"]):
            db.add(ChecklistItem(sticker_id=s.id, text=text, position=n))
    await db.commit()
    return out


# ---------------------------------------------------------------- public holidays


@router.get("/holidays")
async def list_holidays(db: DB, user: CurrentUser, start: date, end: date) -> list[dict]:
    """Holidays in [start, end] (at most ~2 years), names in the person's language where the library has them."""
    if (end - start).days > 800:
        raise HTTPException(422, "holidays.range")
    await holidays_cal.current(db)
    return holidays_cal.between(start, end, user.locale)
