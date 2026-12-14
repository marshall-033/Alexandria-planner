"""Backup and restore from the admin area: one .zip with every table (JSON lines) and every attached file.

Works the same on SQLite and PostgreSQL, so a backup also moves an install from one to the other.
A backup is restored only into the same schema version (alembic revision) it was made with:
update first, then restore. Sign-in sessions are not part of a backup; everybody signs in again.
"""

from __future__ import annotations

import base64
import enum
import io
import json
import zipfile
from datetime import date, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import insert, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from . import __version__
from .config import get_settings
from .db import Base
from .models import utcnow

SKIP = {"auth_sessions"}
FORMAT = 1
# columns that point "forward" in a reference cycle: inserted empty, filled in a second pass
LATE = {("departments", "manager_id"), ("stickers", "recurrence_id"), ("recurrences", "last_sticker_id")}


def _enc(v):
    if isinstance(v, datetime):
        return {"$dt": v.isoformat()}
    if isinstance(v, date):
        return {"$d": v.isoformat()}
    if isinstance(v, (bytes, bytearray, memoryview)):
        return {"$b": base64.b64encode(bytes(v)).decode()}
    if isinstance(v, enum.Enum):
        return v.value
    if isinstance(v, Decimal):
        return str(v)
    return v


def _dec(v):
    if isinstance(v, dict) and len(v) == 1:
        (k, x), = v.items()
        if k == "$dt":
            return datetime.fromisoformat(x)
        if k == "$d":
            return date.fromisoformat(x)
        if k == "$b":
            return base64.b64decode(x)
    return v


async def revision(db: AsyncSession) -> str | None:
    try:
        async with db.begin_nested():  # on PostgreSQL a failed query must not abort the whole transaction
            return await db.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:  # noqa: BLE001 - tests create tables without alembic
        return None


async def make(db: AsyncSession) -> bytes:
    buf = io.BytesIO()
    files = get_settings().data_dir / "attachments"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        counts = {}
        for table in Base.metadata.sorted_tables:
            if table.name in SKIP:
                continue
            rows = (await db.execute(select(table))).mappings().all()
            counts[table.name] = len(rows)
            z.writestr(f"tables/{table.name}.jsonl", "".join(json.dumps({k: _enc(v) for k, v in r.items()}, ensure_ascii=False) + "\n" for r in rows))
        n = 0
        if files.is_dir():
            for f in files.iterdir():
                if f.is_file():
                    z.write(f, f"attachments/{f.name}")
                    n += 1
        z.writestr("manifest.json", json.dumps({
            "format": FORMAT, "app": "alexandria-planner", "version": __version__, "revision": await revision(db),
            "created_at": utcnow().isoformat(), "tables": counts, "files": n,
        }, indent=2))
    return buf.getvalue()


async def restore(db: AsyncSession, data: bytes) -> dict:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        man = json.loads(z.read("manifest.json"))
    except (zipfile.BadZipFile, KeyError, ValueError):
        raise HTTPException(422, "backup.not_a_backup") from None
    if man.get("app") != "alexandria-planner" or man.get("format") != FORMAT:
        raise HTTPException(422, "backup.not_a_backup")
    if man.get("revision") != await revision(db):
        raise HTTPException(409, "backup.other_version")
    tables = [t for t in Base.metadata.sorted_tables if t.name not in SKIP]
    loaded: dict[str, list[dict]] = {}
    for t in tables:
        name = f"tables/{t.name}.jsonl"
        lines = z.read(name).decode().splitlines() if name in z.namelist() else []
        loaded[t.name] = [{k: _dec(v) for k, v in json.loads(line).items()} for line in lines if line]

    for t in reversed(Base.metadata.sorted_tables):
        await db.execute(t.delete())
    late: list[tuple] = []
    for t in tables:
        rows = loaded[t.name]
        if not rows:
            continue
        cols = {c.name for c in t.columns}
        clean = []
        for r in rows:
            r = {k: v for k, v in r.items() if k in cols}
            for tn, cn in LATE:
                if tn == t.name and r.get(cn) is not None:
                    late.append((t, cn, r["id"], r[cn]))
                    r[cn] = None
            clean.append(r)
        for i in range(0, len(clean), 500):
            await db.execute(insert(t), clean[i:i + 500])
    for t, cn, rid, val in late:
        await db.execute(update(t).where(t.c.id == rid).values({cn: val}))
    if db.bind.dialect.name == "postgresql":  # next ids continue after the restored ones
        for t in tables:
            if "id" in t.c and t.c.id.autoincrement and loaded[t.name]:
                await db.execute(text(f"SELECT setval(pg_get_serial_sequence('{t.name}', 'id'), (SELECT MAX(id) FROM {t.name}))"))

    files = get_settings().data_dir / "attachments"
    files.mkdir(parents=True, exist_ok=True)
    n = 0
    for name in z.namelist():
        if name.startswith("attachments/") and "/" not in name[len("attachments/"):] and name != "attachments/":
            (files / name.split("/", 1)[1]).write_bytes(z.read(name))
            n += 1
    await db.commit()
    db.expunge_all()
    return {"tables": {k: len(v) for k, v in loaded.items()}, "files": n, "made": man.get("created_at")}
