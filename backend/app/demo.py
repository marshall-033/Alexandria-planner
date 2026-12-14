"""Example content for the first launch ("Start with an example"): a few fictional colleagues and stickers
in every state, so a new install shows a living board instead of an empty one.

Texts per interface language live in app/demo_content/<lang>.json (the same fictional people as the user
guide); a language without its own file uses English. The colleagues cannot sign in (no password) and
can be deleted in Admin → People like anyone else.
"""

import json
from datetime import date, timedelta
from functools import cache
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from . import stickers as lc
from .models import ChecklistItem, Department, Outcome, Quadrant, Role, User
from .names import free_login, full_name

_DIR = Path(__file__).parent / "demo_content"


@cache
def content(locale: str) -> dict:
    f = _DIR / f"{locale}.json"
    return json.loads((f if f.exists() else _DIR / "en.json").read_text(encoding="utf-8"))


async def _person(db: AsyncSession, first: str, last: str, dept: Department | None, locale: str, tz: str) -> User:
    u = User(login=await free_login(db, first, last), first_name=first, last_name=last, display_name=full_name(first, last),
             password_hash="!", role=Role.employee, department_id=dept.id if dept else None, locale=locale, timezone=tz)
    db.add(u)
    await db.flush()
    return u


async def _checklist(db: AsyncSession, sticker_id: int, items: list[str], done: int = 0) -> None:
    for i, text in enumerate(items):
        db.add(ChecklistItem(sticker_id=sticker_id, text=text, position=i, done=i < done))


async def seed(db: AsyncSession, admin: User, mode: str) -> None:
    c = content(admin.locale)
    today = date.today()
    if mode == "solo":
        plan = [("a", "ab", True, True, 1), ("k", "kb", False, True, 4), ("p1", None, False, True, 9),
                ("p2", None, True, True, None), ("c", None, True, False, None), ("e", None, False, False, None),
                ("j", None, False, False, None)]
        for key, body, urgent, important, days in plan:
            s = await lc.create(db, admin, title=c[key], body=c.get(body, "") if body else "", urgent=urgent, important=important,
                                deadline=today + timedelta(days=days) if days else None, personal=True, source="demo")
            if key == "k":
                await _checklist(db, s.id, c["xs"], done=1)
        return

    dept = await db.get(Department, admin.department_id) if admin.department_id else None
    iv = await _person(db, *c["iv"], dept, admin.locale, admin.timezone)
    ma = await _person(db, *c["ma"], dept, admin.locale, admin.timezone)
    ol = await _person(db, *c["ol"], dept, admin.locale, admin.timezone)
    to = [admin.id]

    async def sticker(author: User, key: str, body: str | None = None, urgent=False, important=False, days=None):
        return await lc.create(db, author, title=c[key], body=c[body] if body else "", urgent=urgent, important=important,
                               deadline=today + timedelta(days=days) if days is not None else None, recipient_ids=to, source="demo")

    # inbox: waiting to be sorted
    await sticker(ma, "main", "mainb", urgent=True, important=True, days=1)
    await sticker(iv, "in1", "in1b", important=True, days=4)
    await sticker(ol, "in3", urgent=True)
    # on the board
    s = await sticker(iv, "a", "ab", urgent=True, important=True, days=2)
    await lc.move(db, s, admin, Quadrant.do)
    s = await sticker(ma, "k", "kb", important=True, days=5)
    await lc.move(db, s, admin, Quadrant.plan)
    await lc.apply_action(db, s, admin, "start", {})
    await _checklist(db, s.id, c["xs"], done=1)
    s = await sticker(ol, "c", urgent=True)
    await lc.move(db, s, admin, Quadrant.delegate)
    await lc.apply_action(db, s, admin, "delegate", {"user_id": iv.id, "text": c["cn"]})
    s = await sticker(iv, "trip", "tripb", important=True)
    await lc.move(db, s, admin, Quadrant.plan)
    await lc.apply_action(db, s, admin, "ask", {"text": c["tripq"]})
    await lc.apply_action(db, s, iv, "answer", {"text": c["tripa"]})
    s = await sticker(ma, "e")
    await lc.move(db, s, admin, Quadrant.drop)
    # already answered
    s = await sticker(ol, "r1", urgent=True, important=True)
    await lc.move(db, s, admin, Quadrant.do)
    await lc.apply_action(db, s, admin, "resolve", {"outcome": Outcome.done.value, "text": c["r1a"]})
    # the admin's own notes
    await lc.create(db, admin, title=c["p1"], important=True, personal=True, source="demo")
    await lc.create(db, admin, title=c["p2"], urgent=True, important=True, personal=True, source="demo")


# ---------------------------------------------------------------- public demo (PLANNER_DEMO=true)

DEMO_LOGIN = "demo"
DEMO_PASSWORD = "demo-planner"
# changing these from a shared demo would lock others out or make the server call strangers' hosts
LOCKED = ("/api/auth/password", "/api/auth/totp", "/api/admin/hooks", "/api/admin/telegram", "/api/admin/mail", "/api/admin/ldap", "/api/admin/ai",
          "/api/admin/backup", "/api/admin/restore", "/api/admin/updates", "/api/admin/channels", "/api/telegram/link")


def locked(method: str, path: str) -> bool:
    return method not in ("GET", "HEAD", "OPTIONS") and path.startswith(LOCKED)


def protect(user) -> None:
    """In the public demo nobody may change, switch off or remove the shared account (not even another admin)."""
    from fastapi import HTTPException

    from .config import get_settings

    if get_settings().demo and user.login == DEMO_LOGIN:
        raise HTTPException(403, "demo.locked")


async def reset(db: AsyncSession) -> None:
    """Empty every table and build the example company again, signed in as demo / demo-planner."""
    from .db import Base
    from .mode import set_mode
    from .models import AppSetting
    from .regions import set_region
    from .security import hash_password

    for table in reversed(Base.metadata.sorted_tables):
        await db.execute(table.delete())
    db.expunge_all()  # objects of the old company must not shadow the new rows
    await set_mode(db, "team")
    await set_region(db, "world")
    db.add(AppSetting(key="setup_done", value=True))
    dept = Department(name=content("en")["dept"])
    db.add(dept)
    await db.flush()
    boss = User(login=DEMO_LOGIN, first_name=content("en")["boss"][0], last_name=content("en")["boss"][1],
                display_name=full_name(*content("en")["boss"]), password_hash=hash_password(DEMO_PASSWORD),
                role=Role.manager, is_admin=True, department_id=dept.id, locale="en", timezone="UTC")
    db.add(boss)
    await db.flush()
    dept.manager_id = boss.id
    await seed(db, boss, "team")
    await db.commit()


async def loop(sm) -> None:
    import asyncio
    import logging

    from .config import get_settings

    while True:
        try:
            async with sm() as db:
                await reset(db)
        except Exception:  # noqa: BLE001
            logging.getLogger("planner.demo").exception("demo reset failed")
        await asyncio.sleep(get_settings().demo_reset_hours * 3600)
