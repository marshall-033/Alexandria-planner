from tests.test_stickers import team  # noqa: F401

WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 40
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 40


async def test_avatar_upload_view_replace_remove(client, team):
    uid, ivan = team["ivan"]
    r = await ivan.put("/api/profile/avatar", files={"file": ("me.webp", WEBP, "image/webp")})
    assert r.status_code == 200 and r.json()["avatar_rev"] == 1
    got = await client.get(f"/api/avatars/{uid}?v=1")  # a colleague sees it
    assert got.status_code == 200 and got.content == WEBP and got.headers["content-type"] == "image/webp"
    assert "immutable" in got.headers["cache-control"]
    brief = [u for u in (await client.get("/api/directory/users")).json() if u["id"] == uid][0]
    assert brief["avatar_rev"] == 1
    r = await ivan.put("/api/profile/avatar", files={"file": ("me.jpg", JPEG, "image/webp")})  # type comes from the bytes
    assert r.json()["avatar_rev"] == 2
    assert (await client.get(f"/api/avatars/{uid}")).headers["content-type"] == "image/jpeg"
    r = await ivan.delete("/api/profile/avatar")
    assert r.json()["avatar_rev"] is None
    assert (await client.get(f"/api/avatars/{uid}")).status_code == 404


async def test_avatar_rejects_other_files_and_strangers(app, client, team):
    from tests.conftest import new_client

    _, ivan = team["ivan"]
    bad = await ivan.put("/api/profile/avatar", files={"file": ("x.svg", b"<svg onload=alert(1)>", "image/svg+xml")})
    assert bad.status_code == 415
    big = await ivan.put("/api/profile/avatar", files={"file": ("x.jpg", JPEG + b"\x00" * 400_000, "image/jpeg")})
    assert big.status_code == 413
    async with await new_client(app) as anon:
        assert (await anon.get("/api/avatars/1")).status_code == 401
