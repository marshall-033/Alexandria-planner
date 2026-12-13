from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app import db as dbmod
from app.models import Sticker

from .test_stickers import act, team  # noqa: F401 - fixture


async def test_weekly_review(client, team):
    ivan_id, ivan = team["ivan"]
    old = (await ivan.post("/api/stickers", json={"title": "Forgotten idea"})).json()
    fresh = (await ivan.post("/api/stickers", json={"title": "Fresh one"})).json()
    done = (await ivan.post("/api/stickers", json={"title": "Done this week"})).json()
    for s in (old, fresh, done):
        await client.put(f"/api/stickers/{s['id']}/place", json={"quadrant": "plan"})
    assert (await act(client, done["id"], "resolve", outcome="done", text="ok")).status_code == 200
    async with dbmod.sessionmaker()() as db:
        await db.execute(update(Sticker).where(Sticker.id == old["id"]).values(updated_at=datetime.now(timezone.utc) - timedelta(days=20)))
        await db.commit()
    r = (await client.get("/api/review")).json()
    assert [s["title"] for s in r["stale"]] == ["Forgotten idea"]
    assert r["finished"] == 1 and r["finished_titles"] == ["Done this week"]
    assert r["done_this_week"] is False
    assert (await client.post("/api/review/done")).status_code == 204
    r = (await client.get("/api/review")).json()
    assert r["done_this_week"] is True and r["due"] is False
