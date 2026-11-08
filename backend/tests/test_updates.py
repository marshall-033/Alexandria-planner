import json
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import select

from app import db as dbmod
from app import updates
from app import __version__
from app.config import get_settings
from app.models import Notification

from .test_stickers import team  # noqa: F401 - fixture


@pytest.fixture(autouse=True)
def reset_updates_state():
    updates.reset_state()
    yield
    updates.reset_state()


@pytest.fixture
def updater_dir(tmp_path, monkeypatch):
    root = tmp_path / "updater"
    root.mkdir()
    monkeypatch.setattr(get_settings(), "updater_dir", root)
    return root


def _rel(version: str, *, prerelease: bool = False) -> dict:
    return {
        "tag_name": f"v{version}",
        "prerelease": prerelease,
        "draft": False,
        "html_url": f"https://github.com/marshall-033/Alexandria-planner/releases/tag/v{version}",
        "published_at": "2026-11-01T00:00:00Z",
    }


def _info(version: str) -> updates.ReleaseInfo:
    parsed = updates.parse_version(version)
    assert parsed is not None
    return updates.ReleaseInfo(version=version, parsed=parsed, url=f"https://example/{version}", published_at=None)


def _heartbeat(root: Path):
    (root / "heartbeat").write_text("ok")


async def _seed_available_update(client, monkeypatch):  # noqa: F811
    st = get_settings()
    monkeypatch.setattr(st, "update_check", True)
    monkeypatch.setattr(st, "update_repo", "marshall-033/Alexandria-planner")
    monkeypatch.setattr(updates, "MANUAL_COOLDOWN_SECONDS", 0)

    async def fake_fetch(_repo):
        return [_rel("0.3.0"), _rel("0.3.0-beta.1", prerelease=True)]

    monkeypatch.setattr(updates, "fetch_releases", fake_fetch)
    r = await client.post("/api/admin/updates/check")
    assert r.status_code == 200


def test_version_ordering_beta_and_final():
    v = updates.parse_version
    assert v("v0.2.0-beta.1")
    assert updates._cmp(v("0.2.0-beta.1"), v("0.2.0-beta.2")) < 0
    assert updates._cmp(v("0.2.0-beta.2"), v("0.2.0")) < 0
    assert updates._cmp(v("0.2.0"), v("0.2.1")) < 0


def test_availability_beta_only_when_stable_not_newer():
    stable = _info("0.1.2")
    beta = _info("0.2.0-beta.1")
    stable_u, beta_u = updates.resolve_available("0.1.2", stable, beta)
    assert stable_u is None
    assert beta_u is not None and beta_u.version == "0.2.0-beta.1"


def test_availability_stable_for_beta_current():
    stable = _info("0.2.0")
    beta = _info("0.2.0-beta.1")
    stable_u, beta_u = updates.resolve_available("0.2.0-beta.1", stable, beta)
    assert stable_u is not None and stable_u.version == "0.2.0"
    assert beta_u is None


async def test_updates_endpoints_admin_only(client, team):  # noqa: F811
    _, ivan = team["ivan"]
    assert (await ivan.get("/api/admin/updates")).status_code == 403
    assert (await ivan.post("/api/admin/updates/check")).status_code == 403
    assert (await ivan.post("/api/admin/updates/apply", json={"target": "stable"})).status_code == 403


async def test_updates_disabled_setting(client, admin, monkeypatch):  # noqa: F811
    st = get_settings()
    monkeypatch.setattr(st, "update_check", False)

    async def fail(_repo):
        raise AssertionError("fetch should not run when checks are disabled")

    monkeypatch.setattr(updates, "fetch_releases", fail)
    r = await client.get("/api/admin/updates")
    assert r.status_code == 200
    assert r.json() == {
        "enabled": False,
        "current": __version__,
        "checked_at": None,
        "stable_update": None,
        "beta_update": None,
        "updater": {
            "available": False,
            "state": "idle",
            "message": "",
            "finished_at": None,
            "version": None,
            "request_exists": False,
        },
    }
    r = await client.post("/api/admin/updates/check")
    assert r.status_code == 200
    assert r.json()["enabled"] is False


async def test_apply_update_writes_request(client, admin, monkeypatch, updater_dir):  # noqa: F811
    _heartbeat(updater_dir)
    await _seed_available_update(client, monkeypatch)
    me = (await client.get("/api/auth/me")).json()["user"]["id"]

    r = await client.post("/api/admin/updates/apply", json={"target": "stable"})
    assert r.status_code == 202, r.text
    req = json.loads((updater_dir / "request.json").read_text())
    UUID(req["id"])
    assert req["target"] == "stable"
    assert req["version"] == "0.3.0"
    assert req["requested_by"] == me
    assert isinstance(req["requested_at"], str) and req["requested_at"]


async def test_updates_status_includes_updater_state(client, admin, updater_dir):  # noqa: F811
    _heartbeat(updater_dir)
    (updater_dir / "status.json").write_text(json.dumps({
        "state": "done",
        "message": "ok",
        "finished_at": "2026-11-08T00:00:00Z",
        "version": "0.2.1",
    }))
    (updater_dir / "request.json").write_text("{}")

    r = await client.get("/api/admin/updates")
    assert r.status_code == 200
    updater = r.json()["updater"]
    assert updater["available"] is True
    assert updater["state"] == "pending"
    assert updater["message"] == "ok"
    assert updater["finished_at"] == "2026-11-08T00:00:00Z"
    assert updater["version"] == "0.2.1"
    assert updater["request_exists"] is True


async def test_apply_update_refuses_when_pending(client, admin, monkeypatch, updater_dir):  # noqa: F811
    _heartbeat(updater_dir)
    await _seed_available_update(client, monkeypatch)

    assert (await client.post("/api/admin/updates/apply", json={"target": "stable"})).status_code == 202
    r = await client.post("/api/admin/updates/apply", json={"target": "stable"})
    assert r.status_code == 409
    assert r.json()["detail"] == "updates.apply_in_progress"


async def test_apply_update_fails_when_updater_unavailable(client, admin, monkeypatch, updater_dir):  # noqa: F811
    await _seed_available_update(client, monkeypatch)
    r = await client.post("/api/admin/updates/apply", json={"target": "stable"})
    assert r.status_code == 503
    assert r.json()["detail"] == "updates.updater_unavailable"


async def test_apply_update_fails_without_target_release(client, admin, monkeypatch, updater_dir):  # noqa: F811
    st = get_settings()
    monkeypatch.setattr(st, "update_check", True)
    monkeypatch.setattr(st, "update_repo", "marshall-033/Alexandria-planner")
    monkeypatch.setattr(updates, "MANUAL_COOLDOWN_SECONDS", 0)

    async def fake_fetch(_repo):
        return [_rel("0.2.0"), _rel("0.2.0-beta.1", prerelease=True)]

    monkeypatch.setattr(updates, "fetch_releases", fake_fetch)
    _heartbeat(updater_dir)
    assert (await client.post("/api/admin/updates/check")).status_code == 200

    r = await client.post("/api/admin/updates/apply", json={"target": "beta"})
    assert r.status_code == 409
    assert r.json()["detail"] == "updates.not_available"


async def test_notification_once_per_version(client, admin, monkeypatch):  # noqa: F811
    st = get_settings()
    monkeypatch.setattr(st, "update_check", True)
    monkeypatch.setattr(st, "update_repo", "marshall-033/Alexandria-planner")
    monkeypatch.setattr(updates, "MANUAL_COOLDOWN_SECONDS", 0)

    async def fake_fetch(_repo):
        return [_rel("0.3.0"), _rel("0.3.0-beta.1", prerelease=True)]

    monkeypatch.setattr(updates, "fetch_releases", fake_fetch)
    assert (await client.post("/api/admin/updates/check")).status_code == 200
    assert (await client.post("/api/admin/updates/check")).status_code == 200

    async with dbmod.sessionmaker()() as db:
        rows = list(await db.scalars(select(Notification).where(Notification.event == "update_stable")))
    assert len(rows) == 1



def test_update_notification_renders_version():
    from app.models import Notification
    from app.notify import render

    n = Notification(user_id=1, event="update_stable", data={"version": "0.2.1", "text": "https://example.org/r"})
    title, body = render(n, "ru")
    assert "0.2.1" in title and body == "https://example.org/r"
