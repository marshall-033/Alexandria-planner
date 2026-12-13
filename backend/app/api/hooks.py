"""Inbound addresses for other systems (monitoring, website forms, 1C, scripts).

POST /api/hooks/<token> with JSON, a form or plain text; every request becomes one sticker in the
recipient's inbox, authored by the hook's sender account. Field names other systems already use are
understood: title/subject/summary, body/message/text/description.
"""

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import date

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from .. import stickers as lc
from ..config import get_settings
from ..deps import DB, AdminUser
from ..models import Hook, utcnow
from ..senders import new_bot, rename_bot

router = APIRouter(prefix="/api", tags=["hooks"])

PER_MINUTE = 30
_hits: dict[int, deque] = defaultdict(deque)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hook_url(token: str) -> str:
    return f"{get_settings().base_url.rstrip('/')}/api/hooks/{token}"


class HookIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    user_id: int
    urgent: bool = False
    important: bool = True


class HookPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    user_id: int | None = None
    urgent: bool | None = None
    important: bool | None = None
    enabled: bool | None = None


def out(h: Hook, token: str | None = None) -> dict:
    return {
        "id": h.id, "name": h.name, "user_id": h.user_id, "user_name": h.user.display_name, "urgent": h.urgent,
        "important": h.important, "enabled": h.enabled, "count": h.count,
        "last_used_at": h.last_used_at.isoformat() if h.last_used_at else None,
        "url": hook_url(token) if token else None,  # shown once, after creating or renewing
    }


@router.get("/admin/hooks")
async def list_hooks(db: DB, _: AdminUser) -> list[dict]:
    return [out(h) for h in await db.scalars(select(Hook).order_by(Hook.id))]


@router.post("/admin/hooks", status_code=201)
async def create_hook(data: HookIn, db: DB, _: AdminUser) -> dict:
    await lc.active_user(db, data.user_id)
    token = secrets.token_urlsafe(24)
    bot = await new_bot(db, data.name.strip())
    h = Hook(name=data.name.strip(), token_hash=digest(token), bot_id=bot.id, user_id=data.user_id,
             urgent=data.urgent, important=data.important, enabled=True, count=0)
    db.add(h)
    await db.commit()
    await db.refresh(h)
    return out(h, token)


async def get_hook(db, hook_id: int) -> Hook:
    h = await db.get(Hook, hook_id)
    if h is None:
        raise HTTPException(404, "not_found")
    return h


@router.patch("/admin/hooks/{hook_id}")
async def update_hook(hook_id: int, data: HookPatch, db: DB, _: AdminUser) -> dict:
    h = await get_hook(db, hook_id)
    if data.user_id is not None:
        await lc.active_user(db, data.user_id)
        h.user_id = data.user_id
    if data.name is not None:
        h.name = data.name.strip()
        rename_bot(h.bot, h.name)
    for k in ("urgent", "important", "enabled"):
        if getattr(data, k) is not None:
            setattr(h, k, getattr(data, k))
    await db.commit()
    await db.refresh(h)
    return out(h)


@router.post("/admin/hooks/{hook_id}/token")
async def renew_token(hook_id: int, db: DB, _: AdminUser) -> dict:
    """New secret address; the old one stops working at once."""
    h = await get_hook(db, hook_id)
    token = secrets.token_urlsafe(24)
    h.token_hash = digest(token)
    await db.commit()
    return out(h, token)


@router.delete("/admin/hooks/{hook_id}", status_code=204)
async def delete_hook(hook_id: int, db: DB, _: AdminUser) -> None:
    """The sender account stays (its stickers keep their author); only the address goes."""
    h = await get_hook(db, hook_id)
    await db.delete(h)
    await db.commit()


def _flag(v) -> bool | None:
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in ("1", "true", "yes", "on", "high", "disaster", "critical")


async def _payload(request: Request) -> dict:
    ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
    raw = await request.body()
    if len(raw) > 64 * 1024:
        raise HTTPException(413, "hook.too_large")
    if ctype == "application/json":
        import json

        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            raise HTTPException(422, "hook.bad_json") from None
        if not isinstance(data, dict):
            raise HTTPException(422, "hook.bad_json")
        return data
    if ctype in ("application/x-www-form-urlencoded", "multipart/form-data"):
        return dict(await request.form())
    text = raw.decode("utf-8", "replace").strip()
    first, _, rest = text.partition("\n")
    return {"title": first, "body": rest}


def _pick(d: dict, *keys: str) -> str:
    for k in keys:
        v = d.get(k)
        if v not in (None, ""):
            return str(v)
    return ""


@router.post("/hooks/{token}", status_code=201)
async def receive(token: str, request: Request, db: DB) -> dict:
    h = await db.scalar(select(Hook).where(Hook.token_hash == digest(token)))
    if h is None or not h.enabled:
        raise HTTPException(404, "not_found")
    now = time.monotonic()
    q = _hits[h.id]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= PER_MINUTE:
        raise HTTPException(429, "hook.too_many")
    q.append(now)

    d = await _payload(request)
    title = _pick(d, "title", "subject", "summary", "name").strip()
    body = _pick(d, "body", "message", "text", "description", "details").strip()
    if not title:
        title, _, body = (body or "").partition("\n")
    if not title.strip():
        raise HTTPException(422, "hook.empty")
    urgent = _flag(d.get("urgent"))
    important = _flag(d.get("important"))
    deadline = None
    if d.get("deadline"):
        try:
            deadline = date.fromisoformat(str(d["deadline"])[:10])
        except ValueError:
            raise HTTPException(422, "hook.bad_deadline") from None
    s = await lc.create(db, h.bot, title=title[:200], body=body[:20000],
                        urgent=h.urgent if urgent is None else urgent,
                        important=h.important if important is None else important,
                        deadline=deadline, recipient_ids=[h.user_id], source="hook")
    h.count += 1
    h.last_used_at = utcnow()
    await db.commit()
    return {"id": s.id}


# ---------------------------------------------------------------- mailbox


class MailIn(BaseModel):
    host: str = Field(min_length=1, max_length=200)
    port: int | None = Field(default=None, ge=1, le=65535)
    ssl: bool = True
    user: str = Field(min_length=1, max_length=200)
    password: str | None = Field(default=None, max_length=500)  # None = keep the saved one
    folder: str = Field(default="INBOX", max_length=100)
    user_id: int
    urgent: bool = False
    important: bool = True
    enabled: bool = True
    address: str = Field(default="", max_length=200)  # shown to people: where to forward letters


@router.get("/admin/mail")
async def get_mail(db: DB, _: AdminUser) -> dict:
    from .. import mailin

    return mailin.public(await mailin.load(db))


@router.put("/admin/mail")
async def put_mail(data: MailIn, db: DB, _: AdminUser) -> dict:
    import asyncio

    from .. import mailin

    await lc.active_user(db, data.user_id)
    old = await mailin.load(db) or {}
    cfg = {**old, **data.model_dump(exclude={"password"})}
    if data.password:
        cfg["password"] = data.password
    if not cfg.get("password"):
        raise HTTPException(422, "mail.no_password")
    try:
        waiting = await asyncio.to_thread(mailin.check, cfg)
    except Exception as e:  # noqa: BLE001 - show the server's own words: wrong password, no such folder...
        raise HTTPException(422, f"mail.failed:{str(e)[:160]}") from None
    cfg["error"] = None
    await mailin.save(db, cfg)
    await db.commit()
    return {**mailin.public(cfg), "waiting": waiting}


@router.delete("/admin/mail", status_code=204)
async def delete_mail(db: DB, _: AdminUser) -> None:
    from .. import mailin

    await mailin.save(db, None)
    await db.commit()


# ---------------------------------------------------------------- backup


@router.get("/admin/backup")
async def download_backup(db: DB, _: AdminUser):
    from fastapi.responses import Response

    from .. import backup

    data = await backup.make(db)
    name = f"alexandria-planner-{utcnow().strftime('%Y%m%d-%H%M')}.zip"
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/admin/restore")
async def restore_backup(request: Request, db: DB, _: AdminUser) -> dict:
    """The body is the .zip itself. Replaces everything; everybody signs in again afterwards."""
    from .. import backup

    data = await request.body()
    if len(data) > 2 * 1024 * 1024 * 1024:
        raise HTTPException(413, "backup.too_large")
    return await backup.restore(db, data)


# ---------------------------------------------------------------- sign-in with the company directory


class LdapIn(BaseModel):
    enabled: bool = True
    url: str = Field(min_length=8, max_length=300, pattern=r"^ldaps?://")
    starttls: bool = False
    verify_cert: bool = True
    bind_dn: str = Field(default="", max_length=300)
    bind_password: str | None = Field(default=None, max_length=300)  # None = keep the saved one
    base_dn: str = Field(min_length=1, max_length=300)
    user_filter: str = Field(default="(&(objectClass=user)(sAMAccountName={login}))", max_length=300)
    attr_first: str = Field(default="givenName", max_length=60)
    attr_last: str = Field(default="sn", max_length=60)
    attr_mail: str = Field(default="mail", max_length=60)
    auto_create: bool = True
    department_id: int | None = None
    test_login: str | None = Field(default=None, max_length=100)


@router.get("/admin/ldap")
async def get_ldap(db: DB, _: AdminUser) -> dict:
    from .. import ldapauth

    return ldapauth.public(await ldapauth.load(db))


@router.put("/admin/ldap")
async def put_ldap(data: LdapIn, db: DB, _: AdminUser) -> dict:
    """Saves only after the service account really binds (and the test login, if given, is found)."""
    import asyncio

    from .. import ldapauth

    if "{login}" not in data.user_filter:
        raise HTTPException(422, "ldap.filter_needs_login")
    old = await ldapauth.load(db)
    cfg = {**old, **data.model_dump(exclude={"bind_password", "test_login"})}
    if data.bind_password:
        cfg["bind_password"] = data.bind_password
    try:
        result = await asyncio.to_thread(ldapauth.test_sync, cfg, data.test_login)
    except Exception as e:  # noqa: BLE001 - show the directory's own words
        raise HTTPException(422, f"ldap.failed:{str(e)[:160]}") from None
    await ldapauth.save(db, cfg)
    await db.commit()
    return {**ldapauth.public(cfg), "test": result}


@router.delete("/admin/ldap", status_code=204)
async def delete_ldap(db: DB, _: AdminUser) -> None:
    """Switches directory sign-in off. Directory accounts stay but cannot sign in until the admin sets a password."""
    from .. import ldapauth

    await ldapauth.save(db, {**(await ldapauth.load(db)), "enabled": False})
    await db.commit()
