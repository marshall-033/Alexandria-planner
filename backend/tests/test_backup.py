from .conftest import STRONG, new_client
from .test_stickers import team  # noqa: F401 - fixture


async def test_backup_and_restore(app, client, team):
    ivan_id, ivan = team["ivan"]
    s = (await ivan.post("/api/stickers", json={"title": "Before the backup"})).json()
    r = await ivan.post(f"/api/stickers/{s['id']}/attachments", files={"file": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 201, r.text
    r = await client.get("/api/admin/backup")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    zipped = r.content
    # life goes on after the backup
    await ivan.post("/api/stickers", json={"title": "After the backup"})
    r = await client.post("/api/admin/restore", content=zipped, headers={"content-type": "application/zip"})
    assert r.status_code == 200, r.text
    assert r.json()["files"] == 1
    # sessions are gone: sign in again
    assert (await client.get("/api/board")).status_code == 401
    c = await new_client(app)
    assert (await c.post("/api/auth/login", json={"login": "ivan", "password": STRONG})).status_code == 200
    titles = [x["title"] for x in (await c.get("/api/stickers/sent")).json()]
    assert titles == ["Before the backup"]
    d = (await c.get(f"/api/stickers/{s['id']}")).json()
    assert (await c.get(f"/api/attachments/{d['files'][0]['id']}")).content == b"hello"
    # ids continue after the restored ones
    n = (await c.post("/api/stickers", json={"title": "New"})).json()["id"]
    assert n > s["id"]
    assert (await client.post("/api/admin/restore", content=b"junk")).status_code in (401, 422)
