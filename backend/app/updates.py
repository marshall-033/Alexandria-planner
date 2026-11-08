"""Release update checks and one-time admin notifications."""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from . import __version__
from .config import get_settings
from .models import AppSetting, Notification, User

log = logging.getLogger("planner.updates")

MANUAL_COOLDOWN_SECONDS = 60
UPDATER_HEARTBEAT_TTL = timedelta(minutes=2)
_GITHUB_TIMEOUT = httpx.Timeout(10, connect=5)
_VER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-beta\.(\d+))?$", re.IGNORECASE)


@dataclass(frozen=True)
class ParsedVersion:
    major: int
    minor: int
    patch: int
    beta: int | None = None  # None = final

    def cmp_key(self) -> tuple[int, int, int, int, int]:
        # Final release of X.Y.Z is newer than X.Y.Z-beta.N.
        return (self.major, self.minor, self.patch, 1 if self.beta is None else 0, self.beta or 0)


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    parsed: ParsedVersion
    url: str
    published_at: str | None

    def out(self) -> dict[str, str | None]:
        return {"version": self.version, "url": self.url, "published_at": self.published_at}


@dataclass
class Snapshot:
    checked_at: datetime
    stable: ReleaseInfo | None
    beta: ReleaseInfo | None
    beta_running: ParsedVersion | None


class CheckTooSoon(Exception):
    pass


class UpdaterUnavailable(Exception):
    pass


class ApplyAlreadyRunning(Exception):
    pass


class ApplyNoTargetUpdate(Exception):
    pass


_lock = asyncio.Lock()
_snapshot: Snapshot | None = None
_last_manual: datetime | None = None
_warned_fetch_error = False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _is_tests() -> bool:
    return "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules


def parse_version(value: str | None) -> ParsedVersion | None:
    text = (value or "").strip()
    if not text:
        return None
    m = _VER_RE.match(text)
    if m:
        return ParsedVersion(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)) if m.group(4) else None)
    try:
        mod = importlib.import_module("packaging.version")
        Version, InvalidVersion = mod.Version, mod.InvalidVersion
    except Exception:
        return None
    try:
        v = Version(text[1:] if text.lower().startswith("v") else text)
    except InvalidVersion:
        return None
    if len(v.release) < 3 or len(v.release) > 3 or v.post is not None or v.dev is not None or v.local:
        return None
    major, minor, patch = v.release
    if v.pre is None:
        return ParsedVersion(major, minor, patch)
    if v.pre[0] != "b":
        return None
    return ParsedVersion(major, minor, patch, int(v.pre[1]))


def _cmp(a: ParsedVersion, b: ParsedVersion) -> int:
    ka, kb = a.cmp_key(), b.cmp_key()
    if ka == kb:
        return 0
    return -1 if ka < kb else 1


def _normalize(tag: str | None) -> tuple[str, ParsedVersion] | None:
    raw = (tag or "").strip()
    if not raw:
        return None
    ver = raw[1:] if raw.lower().startswith("v") else raw
    parsed = parse_version(ver)
    if parsed is None:
        return None
    return ver, parsed


def pick_latest(releases: list[dict[str, Any]]) -> tuple[ReleaseInfo | None, ReleaseInfo | None]:
    rows: list[tuple[ReleaseInfo, bool]] = []
    for r in releases:
        if r.get("draft"):
            continue
        parsed = _normalize(r.get("tag_name"))
        if parsed is None:
            continue
        version, p = parsed
        rows.append((ReleaseInfo(version=version, parsed=p, url=r.get("html_url") or "", published_at=r.get("published_at")), bool(r.get("prerelease"))))

    stable: ReleaseInfo | None = None
    for rel, prerelease in rows:
        if prerelease:
            continue
        if stable is None or _cmp(rel.parsed, stable.parsed) > 0:
            stable = rel

    beta: ReleaseInfo | None = None
    for rel, prerelease in rows:
        include = prerelease or (stable is not None and _cmp(rel.parsed, stable.parsed) > 0)
        if include and (beta is None or _cmp(rel.parsed, beta.parsed) > 0):
            beta = rel
    return stable, beta


def resolve_available(current: str, stable: ReleaseInfo | None, beta: ReleaseInfo | None,
                      beta_running: ParsedVersion | None = None) -> tuple[ReleaseInfo | None, ReleaseInfo | None]:
    cur = parse_version(current)
    if cur is None:
        return None, None
    stable_update = stable if stable and _cmp(stable.parsed, cur) > 0 else None

    beta_update: ReleaseInfo | None = None
    if beta and _cmp(beta.parsed, cur) > 0:
        if stable is None or _cmp(beta.parsed, stable.parsed) > 0:
            beta_update = beta
    if beta_update and beta_running and _cmp(beta_running, beta_update.parsed) >= 0:
        beta_update = None
    return stable_update, beta_update


def _updater_path(name: str) -> Path:
    return get_settings().updater_dir / name


def _updater_available() -> bool:
    root = get_settings().updater_dir
    try:
        if not root.is_dir() or not os.access(root, os.W_OK):
            return False
        heartbeat = root / "heartbeat"
        if not heartbeat.is_file():
            return False
        age = _now() - datetime.fromtimestamp(heartbeat.stat().st_mtime, tz=timezone.utc)
        return age < UPDATER_HEARTBEAT_TTL
    except OSError:
        return False


def _read_updater_status() -> dict[str, Any] | None:
    try:
        raw = _updater_path("status.json").read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def updater_payload() -> dict[str, Any]:
    request_exists = _updater_path("request.json").exists()
    state = "pending" if request_exists else "idle"
    message = ""
    finished_at = None
    version = None
    data = _read_updater_status()
    if data:
        raw_state = data.get("state")
        if isinstance(raw_state, str) and raw_state in {"idle", "pending", "running", "done", "failed"}:
            state = raw_state
        raw_message = data.get("message")
        if isinstance(raw_message, str):
            message = raw_message
        raw_finished = data.get("finished_at")
        if isinstance(raw_finished, str) or raw_finished is None:
            finished_at = raw_finished
        raw_version = data.get("version")
        if isinstance(raw_version, str) or raw_version is None:
            version = raw_version
    if request_exists and state != "running":
        state = "pending"
    if not request_exists and state == "pending":
        state = "idle"
    return {
        "available": _updater_available(),
        "state": state,
        "message": message,
        "finished_at": finished_at,
        "version": version,
        "request_exists": request_exists,
    }


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    tmp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


def apply_request(*, target: str, requested_by: int) -> dict[str, Any]:
    if target not in {"stable", "beta"}:
        raise ApplyNoTargetUpdate
    status = payload()
    updater = status["updater"]
    if updater.get("request_exists") or updater.get("state") in {"pending", "running"}:
        raise ApplyAlreadyRunning
    if not updater.get("available"):
        raise UpdaterUnavailable
    rel = status.get("stable_update" if target == "stable" else "beta_update")
    if not isinstance(rel, dict) or not isinstance(rel.get("version"), str):
        raise ApplyNoTargetUpdate
    request = {
        "id": str(uuid4()),
        "target": target,
        "version": rel["version"],
        "requested_by": requested_by,
        "requested_at": _now().isoformat(),
    }
    request_path = _updater_path("request.json")
    if request_path.exists():
        raise ApplyAlreadyRunning
    try:
        _write_json_atomic(request_path, request)
    except OSError as e:
        raise UpdaterUnavailable from e
    log.info(
        "admin action update_apply user_id=%s target=%s version=%s request_id=%s",
        requested_by,
        target,
        rel["version"],
        request["id"],
    )
    return request


def payload() -> dict[str, Any]:
    st = get_settings()
    updater = updater_payload()
    if not st.update_check:
        return {
            "enabled": False,
            "current": __version__,
            "checked_at": None,
            "stable_update": None,
            "beta_update": None,
            "updater": updater,
        }
    if _snapshot is None:
        return {
            "enabled": True,
            "current": __version__,
            "checked_at": None,
            "stable_update": None,
            "beta_update": None,
            "updater": updater,
        }
    stable_update, beta_update = resolve_available(__version__, _snapshot.stable, _snapshot.beta, _snapshot.beta_running)
    return {
        "enabled": True,
        "current": __version__,
        "checked_at": _snapshot.checked_at.isoformat(),
        "stable_update": stable_update.out() if stable_update else None,
        "beta_update": beta_update.out() if beta_update else None,
        "updater": updater,
    }


async def fetch_releases(repo: str) -> list[dict[str, Any]]:
    url = f"https://api.github.com/repos/{repo}/releases"
    headers = {"User-Agent": f"Alexandria-Planner/{__version__}"}
    async with httpx.AsyncClient(timeout=_GITHUB_TIMEOUT, headers=headers) as c:
        r = await c.get(url, params={"per_page": 20})
        r.raise_for_status()
        data = r.json()
    if not isinstance(data, list):
        raise ValueError("bad releases payload")
    return data


async def _beta_running_version() -> ParsedVersion | None:
    from .api.channels import beta_health

    health = await beta_health()
    if not health or not health.get("ok"):
        return None
    tag = health.get("version")
    norm = _normalize(tag) if isinstance(tag, str) else None
    return norm[1] if norm else None


async def _announce(db: AsyncSession, stable_update: ReleaseInfo | None, beta_update: ReleaseInfo | None) -> None:
    to_send: list[tuple[str, ReleaseInfo]] = []
    if stable_update:
        to_send.append(("stable", stable_update))
    if beta_update:
        to_send.append(("beta", beta_update))
    if not to_send:
        return

    admins = list(await db.scalars(select(User).where(
        User.is_admin.is_(True), User.is_active.is_(True), User.deleted_at.is_(None),
    )))
    if not admins:
        return

    touched = False
    for kind, rel in to_send:
        key = f"updates.announced.{kind}.{rel.version}"
        if await db.get(AppSetting, key) is not None:
            continue
        db.add(AppSetting(key=key, value={"version": rel.version, "url": rel.url, "at": _now().isoformat()}))
        event = "update_stable" if kind == "stable" else "update_beta"
        for u in admins:
            db.add(Notification(user_id=u.id, event=event, data={"version": rel.version, "text": rel.url}))
        db.info.setdefault("live", set()).update({u.id for u in admins})
        touched = True
    if not touched:
        return
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()


async def run_check(db: AsyncSession) -> bool:
    global _snapshot, _warned_fetch_error

    st = get_settings()
    try:
        releases = await fetch_releases(st.update_repo)
        stable, beta = pick_latest(releases)
        beta_running = await _beta_running_version()
    except (httpx.HTTPError, ValueError) as e:
        if not _warned_fetch_error:
            log.warning("update check failed: %s", e)
            _warned_fetch_error = True
        return False
    _warned_fetch_error = False
    _snapshot = Snapshot(checked_at=_now(), stable=stable, beta=beta, beta_running=beta_running)
    stable_update, beta_update = resolve_available(__version__, stable, beta, beta_running)
    await _announce(db, stable_update, beta_update)
    return True


async def check_now(db: AsyncSession, *, manual: bool = True) -> dict[str, Any]:
    global _last_manual
    st = get_settings()
    if not st.update_check:
        return payload()
    async with _lock:
        if manual:
            now = _now()
            if _last_manual and now - _last_manual < timedelta(seconds=MANUAL_COOLDOWN_SECONDS):
                raise CheckTooSoon
            _last_manual = now
        await run_check(db)
    return payload()


def should_start_loop() -> bool:
    st = get_settings()
    return st.update_check and not _is_tests()


async def loop(sm: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            async with sm() as db:
                await check_now(db, manual=False)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - background checks must not crash the app
            log.exception("update loop pass failed")
        await asyncio.sleep(max(1, get_settings().update_check_hours) * 3600)


def reset_state() -> None:
    global _snapshot, _last_manual, _warned_fetch_error
    _snapshot = None
    _last_manual = None
    _warned_fetch_error = False
