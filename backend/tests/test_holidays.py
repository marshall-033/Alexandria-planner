from datetime import date

from app import holidays_cal
from app import repeat as rp
from app.models import Recurrence


async def test_holidays(client, admin):
    # the test setup has no region given: "world" → off
    r = await client.get("/api/admin/holidays")
    assert r.json()["country"] is None
    assert (await client.get("/api/holidays", params={"start": "2027-01-01", "end": "2027-01-31"})).json() == []
    assert (await client.put("/api/admin/holidays", json={"country": "XX"})).status_code == 422
    assert (await client.put("/api/admin/holidays", json={"country": "PL"})).status_code == 200
    h = (await client.get("/api/holidays", params={"start": "2027-01-01", "end": "2027-01-07"})).json()
    assert [x["date"] for x in h] == ["2027-01-01", "2027-01-06"]
    # weekday repeats skip the holiday: 1 Jan 2027 is a Friday → next working day is Monday 4 Jan
    r = Recurrence(freq="weekdays", every=1, weekdays="", start_date=date(2026, 12, 28))
    assert rp.next_after(r, date(2026, 12, 31)) == date(2027, 1, 4)
    assert (await client.put("/api/admin/holidays", json={"country": None})).status_code == 200
    assert rp.next_after(r, date(2026, 12, 31)) == date(2027, 1, 1)


def test_region_table():
    for country in holidays_cal.BY_REGION.values():
        assert holidays_cal.valid(country, None), country
