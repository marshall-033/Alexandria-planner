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
    assert demo.locked("POST", "/api/auth/totp/setup") and demo.locked("POST", "/api/admin/hooks")
    # a visitor cannot lock the others out: no new admin, password or switch-off can touch the shared account
    me = (await client.get("/api/auth/me")).json()["user"]
    r = await client.post("/api/admin/users", json={"first_name": "Eve", "last_name": "X", "password": "Strong-pass-12345", "is_admin": True})
    assert r.status_code == 201
    eve = r.json()["id"]
    from httpx import ASGITransport, AsyncClient

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as other:
        r = await other.post("/api/auth/login", json={"login": r.json()["login"], "password": "Strong-pass-12345"})
        assert r.status_code == 200, r.text
        assert (await other.patch(f"/api/admin/users/{me['id']}", json={"password": "Mine-now-12345678"})).status_code == 403
        assert (await other.patch(f"/api/admin/users/{me['id']}", json={"is_active": False})).status_code == 403
        assert (await other.delete(f"/api/admin/users/{me['id']}")).status_code == 403
    assert (await client.patch(f"/api/admin/users/{eve}", json={"is_active": False})).status_code == 200


async def test_example_content_every_language(app, client):  # noqa: ARG001
    """The wizard's example team seeds cleanly in each interface language, CJK names included."""
    from sqlalchemy import select

    from app.locales import LOCALES
    from app.models import User
    from app.names import full_name

    for loc in LOCALES:
        c = demo.content(loc)
        assert set(c) == set(demo.content("en")), loc
        assert len(c["xs"]) == 3
        assert c is demo.content("en") or loc == "en" or c["main"] != demo.content("en")["main"], f"{loc} falls back to English"
    async with dbmod.sessionmaker()() as db:
        admin = User(login="adm", first_name="A", last_name="B", display_name="A B", password_hash="!", locale="ja", timezone="Asia/Tokyo", is_admin=True)
        db.add(admin)
        await db.flush()
        await demo.seed(db, admin, "team")
        await db.commit()
        names = set(await db.scalars(select(User.display_name)))
        logins = list(await db.scalars(select(User.login)))
    assert full_name(*demo.content("ja")["iv"]) in names
    assert len(logins) == len(set(logins)) and all(logins)
