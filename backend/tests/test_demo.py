from app import db as dbmod
from app import demo
from app.config import get_settings


async def test_public_demo(app, client, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo", True)
    async with dbmod.sessionmaker()() as db:
        await demo.reset(db)
        await demo.reset(db)  # a second night: starts clean again, no duplicates
    st = (await client.get("/api/setup")).json()
    assert st["needed"] is False and st["demo"]["login"] == "demo"
    r = await client.post("/api/auth/login", json={"login": "demo", "password": demo.DEMO_PASSWORD})
    assert r.status_code == 200 and r.json()["pending"] is None  # no 2FA in the shared demo
    assert len((await client.get("/api/board")).json()) >= 8
    assert demo.locked("POST", "/api/auth/password") and demo.locked("PUT", "/api/admin/mail")
    assert not demo.locked("GET", "/api/admin/mail") and not demo.locked("POST", "/api/stickers")
