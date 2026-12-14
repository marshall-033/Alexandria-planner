import json

from .test_stickers import team  # noqa: F401 - fixture

TRELLO = {
    "name": "Work", "lists": [{"id": "L1", "name": "To do", "closed": False}, {"id": "L2", "name": "Old", "closed": True}],
    "cards": [
        {"id": "c1", "name": "Fix the printer", "desc": "Floor 2", "idList": "L1", "closed": False, "due": "2026-12-20T09:00:00.000Z",
         "labels": [{"color": "red", "name": ""}]},
        {"id": "c2", "name": "Plan the party", "desc": "", "idList": "L1", "closed": False, "due": None, "labels": []},
        {"id": "c3", "name": "Archived card", "idList": "L1", "closed": True, "labels": []},
        {"id": "c4", "name": "In a closed list", "idList": "L2", "closed": False, "labels": []},
    ],
    "checklists": [{"idCard": "c2", "checkItems": [{"name": "Venue", "state": "incomplete"}, {"name": "Date", "state": "complete"}]}],
}
TODOIST = "TYPE,CONTENT,DESCRIPTION,PRIORITY,INDENT,AUTHOR,RESPONSIBLE,DATE,DATE_LANG,TIMEZONE\n" \
          "section,Inbox,,1,1,,,,,\ntask,Call the bank,,4,1,,,2026-12-18,en,UTC\ntask,Read a book,,1,1,,,,en,UTC\n"
PLAIN = "Задача;Срок;Квадрант\nКупить молоко;18.12.2026;do\nПрочитать отчёт;;plan\n"


async def test_import_formats(client, team):
    ivan_id, ivan = team["ivan"]
    r = await ivan.post("/api/import", params={"dry": True}, content=json.dumps(TRELLO))
    assert r.json()["kind"] == "trello" and r.json()["count"] == 2
    assert (await ivan.get("/api/board")).json() == []  # dry run writes nothing
    assert (await ivan.post("/api/import", content=json.dumps(TRELLO))).status_code == 200
    assert (await ivan.post("/api/import", content=TODOIST)).json()["kind"] == "todoist"
    assert (await ivan.post("/api/import", content=PLAIN.encode())).json()["kind"] == "csv"
    board = {s["title"]: s for s in (await ivan.get("/api/board")).json()}
    assert set(board) == {"Fix the printer", "Plan the party", "Call the bank", "Read a book", "Купить молоко", "Прочитать отчёт"}
    assert board["Fix the printer"]["my_quadrant"] == "do" and board["Fix the printer"]["deadline"] == "2026-12-20"
    assert board["Plan the party"]["checklist_total"] == 1
    assert board["Call the bank"]["my_quadrant"] == "do" and board["Read a book"]["my_quadrant"] == "drop"
    assert board["Купить молоко"]["deadline"] == "2026-12-18" and board["Купить молоко"]["source"] == "import:csv"
    assert (await ivan.post("/api/import", content=b"just some text")).status_code == 422


def test_headers_and_dates_in_other_languages():
    from datetime import date

    from app.importer import parse

    _, pl = parse("Tytuł,Termin,Kwadrant\nZamówić toner,2027-01-04,do\n".encode())
    assert pl[0]["title"] == "Zamówić toner" and pl[0]["urgent"] and pl[0]["deadline"] == date(2027, 1, 4)
    _, ja = parse("タイトル,期限,緊急\n請求書を送る,2027/01/05,はい\n".encode())
    assert ja[0]["urgent"] and ja[0]["deadline"] == date(2027, 1, 5)
    es = "Título;Fecha límite;Urgente;Importante\nLlamar;05/01/2027;sí;no\n".encode()
    assert parse(es)[1][0]["deadline"] == date(2027, 1, 5)  # day first, as in most of the world
    assert parse(es, month_first=True)[1][0]["deadline"] == date(2027, 5, 1)  # North America
    assert parse(es)[1][0]["important"] is False
