from httpx import ASGITransport, AsyncClient


async def _client(tmp_path, monkeypatch):
    from app.config import get_settings

    static = tmp_path / "static"
    (static / "guide" / "ru").mkdir(parents=True)
    (static / "index.html").write_text('<html><base href="/" />SPA</html>')
    (static / "guide" / "ru" / "index.html").write_text("GUIDE-RU")
    monkeypatch.setattr(get_settings(), "static_dir", static)
    from app.main import create_app

    return AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://testserver")


async def test_folder_with_index_serves_it(tmp_path, monkeypatch):
    async with await _client(tmp_path, monkeypatch) as c:
        r = await c.get("/guide/ru/")
        assert r.status_code == 200 and r.text == "GUIDE-RU"
        r = await c.get("/guide/ru")
        assert r.status_code == 308 and r.headers["location"].endswith("/guide/ru/")
        r = await c.get("/board")
        assert r.status_code == 200 and "SPA" in r.text
        assert (await c.get("/guide/xx/")).text.count("SPA") == 1
        assert (await c.get("/../etc/")).status_code in (200, 404)
