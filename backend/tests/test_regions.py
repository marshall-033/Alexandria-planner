import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

from app.locales import LOCALES
from app.regions import REGIONS

from .conftest import STRONG

FRONT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "regions.ts"


def test_region_table_is_valid():
    for code, (langs, zones) in REGIONS.items():
        assert langs and all(lang in LOCALES for lang in langs), code
        for z in zones:
            ZoneInfo(z)


def test_frontend_table_matches():
    """src/regions.ts keeps a copy of the table for the wizard: both must agree."""
    src = FRONT.read_text(encoding="utf-8")
    body = src[src.index("export const REGIONS"):]
    found = {}
    for m in re.finditer(r"\{ code: '(\w+)', langs: (\[[^\]]*\]), zones: (\[[^\]]*\]) \}", body):
        found[m[1]] = (tuple(json.loads(m[2].replace("'", '"'))), tuple(json.loads(m[3].replace("'", '"'))))
    assert found == REGIONS


async def test_setup_stores_region(client):
    r = await client.post("/api/setup", json={"region": "russia", "mode": "solo", "first_name": "Олег", "last_name": "Журавлёв",
                                              "password": STRONG, "locale": "ru", "timezone": "Asia/Yekaterinburg"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["region"] == "russia"
    assert me["user"]["timezone"] == "Asia/Yekaterinburg"


async def test_setup_rejects_unknown_region_and_zone(client):
    base = {"mode": "solo", "first_name": "А", "last_name": "Б", "password": STRONG}
    assert (await client.post("/api/setup", json={**base, "region": "atlantis"})).status_code == 422
    assert (await client.post("/api/setup", json={**base, "timezone": "Mars/Olympus"})).status_code == 422


async def test_admin_changes_region(client, admin):
    assert (await client.get("/api/auth/me")).json()["region"] == "world"  # the fixture omits region: default
    r = await client.post("/api/admin/region", json={"region": "dach"})
    assert r.status_code == 200, r.text
    assert (await client.get("/api/auth/me")).json()["region"] == "dach"
    assert (await client.post("/api/admin/region", json={"region": "nowhere"})).status_code == 422


async def test_setup_with_example_team(client):
    r = await client.post("/api/setup", json={"mode": "team", "department": "Sales", "first_name": "Anna", "last_name": "Collins",
                                              "password": STRONG, "locale": "en", "demo": True})
    assert r.status_code == 200, r.text
    import pyotp
    secret = (await client.post("/api/auth/totp/setup")).json()["secret"]
    await client.post("/api/auth/totp/enable", json={"code": pyotp.TOTP(secret).now()})
    board = (await client.get("/api/board")).json()
    states = {s["status"] for s in board}
    assert len(board) >= 8 and {"new", "triaged", "delegated", "in_progress"} <= states
    assert len((await client.get("/api/admin/users")).json()) == 4


async def test_setup_with_example_diary(client):
    r = await client.post("/api/setup", json={"mode": "solo", "first_name": "Олег", "last_name": "Журавлёв",
                                              "password": STRONG, "locale": "ru", "demo": True})
    assert r.status_code == 200, r.text
    import pyotp
    secret = (await client.post("/api/auth/totp/setup")).json()["secret"]
    await client.post("/api/auth/totp/enable", json={"code": pyotp.TOTP(secret).now()})
    board = (await client.get("/api/board")).json()
    assert len(board) == 7 and all(s["kind"] == "personal" for s in board)
