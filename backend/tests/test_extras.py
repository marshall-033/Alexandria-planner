from datetime import date, datetime, timedelta, timezone

import pytest

from app import db as dbmod
from app import repeat as rp
from app import streak as sk
from app.models import Recurrence, Status, Sticker, User

from .test_stickers import act, team  # noqa: F401 - fixture


def user_today() -> date:
    """Today as repeats see it: in the user's zone (test users keep the default one), not the machine's."""
    return rp.local_today(User(timezone="Europe/Moscow"))


def rule(freq, start, every=1, weekdays="", monthday=None):
    return Recurrence(freq=freq, every=every, weekdays=weekdays, monthday=monthday, start_date=start, next_date=start)


# ---------------------------------------------------------------- rules (pure)


def test_rules_daily_weekly_weekdays():
    mon = date(2026, 11, 23)
    assert rp.next_after(rule("daily", mon), mon) == mon + timedelta(days=1)
    assert rp.next_after(rule("daily", mon, every=3), mon) == mon + timedelta(days=3)
    fri = date(2026, 11, 27)
    assert rp.next_after(rule("weekdays", mon), fri) == date(2026, 11, 30)  # skips the weekend
    r = rule("weekly", mon, weekdays="15")
    assert rp.next_after(r, mon) == fri and rp.next_after(r, fri) == date(2026, 11, 30)
    r2 = rule("weekly", date(2026, 11, 25), every=2, weekdays="1")  # Wed start, every other Monday
    assert rp.next_after(r2, date(2026, 11, 25)) == date(2026, 12, 7)
    assert not rp.matches(r2, date(2026, 11, 30))


def test_rules_monthly_clamps_to_month_end():
    r = rule("monthly", date(2026, 1, 31), monthday=31)
    assert rp.next_after(r, date(2026, 1, 31)) == date(2026, 2, 28)
    assert rp.next_after(r, date(2026, 2, 28)) == date(2026, 3, 31)
    assert rp.next_after(r, date(2026, 3, 31)) == date(2026, 4, 30)
    q = rule("monthly", date(2026, 1, 15), every=3, monthday=15)
    assert rp.next_after(q, date(2026, 1, 15)) == date(2026, 4, 15)
    with pytest.raises(Exception):
        rp.validate("weekly", 1, "", None)
    with pytest.raises(Exception):
        rp.validate("monthly", 1, "", None)


def test_streak_counts_working_days_only():
    u = User(streak_count=0, streak_best=0, streak_last=None, digest_days="12345")
    fri, sat, mon, tue, thu = date(2026, 11, 27), date(2026, 11, 28), date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 3)
    assert sk.record(u, 0, 0, fri)["count"] == 1
    assert sk.record(u, 0, 0, fri)["count"] == 1        # same day twice counts once
    st = sk.record(u, 0, 0, sat)
    assert st["count"] == 1 and not st["workday"]       # weekend neither counts nor breaks
    assert sk.record(u, 0, 0, mon)["count"] == 2        # Friday → Monday is "in a row"
    st = sk.record(u, 1, 0, tue)
    assert st["count"] == 2 and not st["clean"]         # unsorted inbox: today not counted yet, series still alive
    assert sk.record(u, 0, 0, thu)["count"] == 1        # Tuesday was missed: starts again
    assert u.streak_best == 2


def test_streak_milestone():
    u = User(streak_count=2, streak_best=2, streak_last=date(2026, 11, 30), digest_days="1234567")
    assert sk.record(u, 0, 0, date(2026, 12, 1))["milestone"] == 3


# ---------------------------------------------------------------- checklist API


async def test_checklist_permissions_and_counts(client, team):
    _, ivan = team["ivan"]
    _, petr = team["petr"]
    r = await ivan.post("/api/stickers", json={"title": "Командировка", "checklist": ["Билеты", " ", "Гостиница"]})
    s = r.json()
    assert [i["text"] for i in s["checklist"]] == ["Билеты", "Гостиница"] and s["can_check"]
    sid = s["id"]
    # the recipient ticks, the board shows the progress
    first = s["checklist"][0]["id"]
    d = (await client.patch(f"/api/stickers/{sid}/checklist/{first}", json={"done": True})).json()
    assert d["checklist_done"] == 1 and d["checklist_total"] == 2
    assert any(h["action"] == "checked" for h in d["history"])
    board = (await client.get("/api/board")).json()
    assert (board[0]["checklist_done"], board[0]["checklist_total"]) == (1, 2)
    # an outsider cannot see it, let alone tick
    assert (await petr.patch(f"/api/stickers/{sid}/checklist/{first}", json={"done": False})).status_code == 404
    # add, reorder, delete
    d = (await ivan.post(f"/api/stickers/{sid}/checklist", json={"text": "Отчёт"})).json()
    ids = [i["id"] for i in d["checklist"]]
    d = (await ivan.put(f"/api/stickers/{sid}/checklist/order", json={"ids": ids[::-1]})).json()
    assert [i["text"] for i in d["checklist"]] == ["Отчёт", "Гостиница", "Билеты"]
    assert (await ivan.put(f"/api/stickers/{sid}/checklist/order", json={"ids": ids[:1]})).status_code == 422
    d = (await ivan.delete(f"/api/stickers/{sid}/checklist/{ids[2]}")).json()
    assert d["checklist_total"] == 2
    # archived: read-only
    assert (await act(ivan, sid, "withdraw")).status_code == 200
    assert (await ivan.post(f"/api/stickers/{sid}/checklist", json={"text": "Ещё"})).status_code == 403


# ---------------------------------------------------------------- repeats


async def test_repeat_create_now_and_tick(client, team):
    _, ivan = team["ivan"]
    today = user_today()
    every_day = {"freq": "daily"}
    r = await ivan.post("/api/repeats", json={"title": "Обход", "personal": True, "checklist": ["Склад"],
                                              "deadline": (today + timedelta(days=1)).isoformat(), "rule": every_day})
    assert r.status_code == 201, r.text
    body = r.json()
    first = body["sticker"]
    assert first and first["repeat"]["freq"] == "daily" and first["repeat_id"] == body["repeat"]["id"]
    assert first["checklist"][0]["text"] == "Склад" and first["deadline"] == (today + timedelta(days=1)).isoformat()
    rid = body["repeat"]["id"]
    assert body["repeat"]["next_date"] == (today + timedelta(days=1)).isoformat()

    later = datetime.now(timezone.utc) + timedelta(days=1)
    async with dbmod.sessionmaker()() as db:
        st = await rp.tick(db, later)
    assert st == {"created": 0, "skipped_open": 1, "stopped": 0}  # yesterday's one is still open: no duplicate

    assert (await act(ivan, first["id"], "resolve")).status_code == 200  # personal: done
    async with dbmod.sessionmaker()() as db:
        st = await rp.tick(db, later + timedelta(days=5))  # server was off for days: one sticker, not five
        assert st["created"] == 1
        rec = await db.get(Recurrence, rid)
        assert rec.next_date > (later + timedelta(days=5)).date()
        s = await db.get(Sticker, rec.last_sticker_id)
        assert s.recurrence_id == rid and s.status == Status.triaged

    # pause, resume, delete keeps the stickers
    assert (await ivan.patch(f"/api/repeats/{rid}", json={"active": False})).json()["active"] is False
    assert (await ivan.patch(f"/api/repeats/{rid}", json={"active": True})).json()["active"] is True
    assert (await client.delete(f"/api/repeats/{rid}")).status_code == 404  # not the owner
    assert (await ivan.delete(f"/api/repeats/{rid}")).status_code == 204
    assert (await ivan.get("/api/repeats")).json() == []
    assert (await ivan.get(f"/api/stickers/{first['id']}")).json()["repeat_id"] is None


async def test_repeat_waits_for_its_day_and_checks_recipient(client, team):
    _, ivan = team["ivan"]
    other_day = str((user_today() + timedelta(days=2)).isoweekday())
    r = await ivan.post("/api/repeats", json={"title": "Отчёт", "rule": {"freq": "weekly", "weekdays": other_day}})
    assert r.status_code == 201 and r.json()["sticker"] is None
    assert r.json()["repeat"]["next_date"] == (user_today() + timedelta(days=2)).isoformat()
    bad = await ivan.post("/api/repeats", json={"title": "x", "recipient_ids": [9999], "rule": {"freq": "daily"}})
    assert bad.status_code == 404
    assert (await ivan.post("/api/repeats", json={"title": "x", "rule": {"freq": "weekly"}})).status_code == 422


async def test_repeat_stops_when_recipient_leaves(client, team):
    petr_id, _ = team["petr"]
    _, ivan = team["ivan"]
    tomorrow = str((user_today() + timedelta(days=1)).isoweekday())
    rid = (await ivan.post("/api/repeats", json={"title": "Пете", "recipient_ids": [petr_id],
                                                 "rule": {"freq": "weekly", "weekdays": tomorrow}})).json()["repeat"]["id"]
    assert (await client.patch(f"/api/admin/users/{petr_id}", json={"is_active": False})).status_code == 200
    async with dbmod.sessionmaker()() as db:
        st = await rp.tick(db, datetime.now(timezone.utc) + timedelta(days=1))
    assert st["stopped"] == 1
    rep = (await ivan.get("/api/repeats")).json()[0]
    assert rep["id"] == rid and rep["active"] is False and rep["error"] == "user.not_found"


# ---------------------------------------------------------------- templates, streak API


async def test_templates_are_personal(client, team):
    _, ivan = team["ivan"]
    t = await ivan.post("/api/templates", json={"name": "Закупка", "title": "Закупить", "checklist": ["Счёт", ""], "deadline_days": 3})
    assert t.status_code == 201 and t.json()["checklist"] == ["Счёт"]
    assert [x["name"] for x in (await ivan.get("/api/templates")).json()] == ["Закупка"]
    again = await ivan.post("/api/templates", json={"name": "закупка ", "title": "Закупить срочно"})
    assert again.json()["id"] == t.json()["id"] and again.json()["title"] == "Закупить срочно"  # same name: replaced
    assert len((await ivan.get("/api/templates")).json()) == 1
    assert (await client.get("/api/templates")).json() == []
    assert (await client.delete(f"/api/templates/{t.json()['id']}")).status_code == 404
    assert (await ivan.delete(f"/api/templates/{t.json()['id']}")).status_code == 204


async def test_streak_endpoint(client, team):
    _, ivan = team["ivan"]
    st = (await client.post("/api/streak")).json()
    assert st["clean"] is True
    await ivan.post("/api/stickers", json={"title": "Входящий"})
    st = (await client.post("/api/streak")).json()
    assert st["clean"] is False  # the manager has something unsorted now
