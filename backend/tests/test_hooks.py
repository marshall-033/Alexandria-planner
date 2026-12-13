from .conftest import new_client
from .test_stickers import team  # noqa: F401 - fixture


async def test_hook_makes_stickers(app, client, team):
    ivan_id, ivan = team["ivan"]
    r = await client.post("/api/admin/hooks", json={"name": "Zabbix", "user_id": ivan_id, "urgent": True})
    assert r.status_code == 201, r.text
    h = r.json()
    token = h["url"].rsplit("/", 1)[1]
    anon = await new_client(app)
    # JSON with Zabbix-style field names
    r = await anon.post(f"/api/hooks/{token}", json={"subject": "Problem: switch down", "message": "Host sw-01 unreachable"})
    assert r.status_code == 201, r.text
    # plain text: first line is the title
    r = await anon.post(f"/api/hooks/{token}", content="Disk full\n/var is 99%", headers={"content-type": "text/plain"})
    assert r.status_code == 201
    inbox = (await ivan.get("/api/board")).json()
    got = {s["title"]: s for s in inbox}
    assert set(got) >= {"Problem: switch down", "Disk full"}
    s = got["Problem: switch down"]
    assert s["author"]["display_name"] == "Zabbix" and s["source"] == "hook" and s["author_quadrant"] == "do"
    assert (await client.get("/api/admin/hooks")).json()[0]["count"] == 2
    # the sender is not a person: not in the admin's list, cannot sign in
    assert "Zabbix" not in [u["display_name"] for u in (await client.get("/api/admin/users")).json()]
    # wrong token, disabled hook, renewed token
    assert (await anon.post("/api/hooks/nope", json={"title": "x"})).status_code == 404
    await client.patch(f"/api/admin/hooks/{h['id']}", json={"enabled": False})
    assert (await anon.post(f"/api/hooks/{token}", json={"title": "x"})).status_code == 404
    await client.patch(f"/api/admin/hooks/{h['id']}", json={"enabled": True})
    new = (await client.post(f"/api/admin/hooks/{h['id']}/token")).json()["url"].rsplit("/", 1)[1]
    assert (await anon.post(f"/api/hooks/{token}", json={"title": "x"})).status_code == 404
    assert (await anon.post(f"/api/hooks/{new}", json={"title": "x"})).status_code == 201
    assert (await anon.post(f"/api/hooks/{new}", json={"body": ""})).status_code == 422
