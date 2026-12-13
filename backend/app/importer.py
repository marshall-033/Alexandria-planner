"""Bring tasks from another tool as personal stickers on one's own board.

Understood formats (detected by content, not by file name):
  trello   board export (Menu → Print, export and share → Export as JSON): open cards with description,
           due date and checklists; a red label or a label named urgent/срочно makes a card urgent
  todoist  project CSV export: TYPE=task rows; priority 1..4 (Todoist p1 is 4 in the file)
  csv      any table with a header: title (or name/task/задача), body/description, deadline/due,
           and either quadrant (do/plan/delegate/drop) or urgent/important columns
"""

from __future__ import annotations

import csv
import io
import json
from datetime import date, datetime

from fastapi import HTTPException

from .models import Quadrant

MAX_ITEMS = 1000
URGENT_WORDS = ("urgent", "срочно", "asap", "dringend", "naléhavé", "pilne", "urgente")


def _date(v) -> date | None:
    if not v:
        return None
    s = str(v).strip()
    for parse in (lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")).date(), date.fromisoformat):
        try:
            return parse(s[:25] if "T" in s else s[:10])
        except ValueError:
            pass
    for fmt in ("%d.%m.%Y", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            pass
    return None


def _flag(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "y", "да", "x", "+", "ja", "ano", "tak")


def item(title: str, body: str = "", q: Quadrant = Quadrant.plan, deadline: date | None = None, checklist=None) -> dict:
    return {"title": title.strip()[:200], "body": (body or "").strip()[:20000], "urgent": q.urgent, "important": q.important,
            "deadline": deadline, "checklist": [c.strip()[:300] for c in (checklist or []) if c and c.strip()][:50]}


def from_trello(d: dict) -> list[dict]:
    lists = {l["id"]: l for l in d.get("lists", [])}
    checklists: dict[str, list[str]] = {}
    for c in d.get("checklists", []):
        checklists.setdefault(c.get("idCard"), []).extend(i.get("name", "") for i in c.get("checkItems", []) if i.get("state") != "complete")
    out = []
    for card in d.get("cards", []):
        if card.get("closed") or lists.get(card.get("idList"), {}).get("closed"):
            continue
        labels = card.get("labels", [])
        urgent = any(l.get("color") == "red" or any(w in (l.get("name") or "").lower() for w in URGENT_WORDS) for l in labels)
        q = Quadrant.do if urgent else Quadrant.plan
        out.append(item(card.get("name", ""), card.get("desc", ""), q, _date(card.get("due")), checklists.get(card["id"])))
    return out


def from_todoist(rows: list[dict]) -> list[dict]:
    pq = {"4": Quadrant.do, "3": Quadrant.plan, "2": Quadrant.delegate, "1": Quadrant.drop}
    out = []
    for r in rows:
        if (r.get("TYPE") or "").lower() != "task":
            continue
        out.append(item(r.get("CONTENT", ""), r.get("DESCRIPTION", ""), pq.get(str(r.get("PRIORITY", "")).strip(), Quadrant.plan), _date(r.get("DATE"))))
    return out


def from_csv(rows: list[dict]) -> list[dict]:
    def col(r: dict, *names: str) -> str:
        low = {k.strip().lower(): v for k, v in r.items() if k}
        for n in names:
            if low.get(n):
                return low[n]
        return ""

    out = []
    for r in rows:
        title = col(r, "title", "name", "task", "subject", "задача", "название", "заголовок", "titel", "název")
        if not title.strip():
            continue
        qv = col(r, "quadrant", "квадрант").strip().lower()
        try:
            q = Quadrant(qv)
        except ValueError:
            q = Quadrant.from_flags(_flag(col(r, "urgent", "срочно", "dringend")), _flag(col(r, "important", "важно", "wichtig")) if col(r, "important", "важно", "wichtig") else True)
        out.append(item(title, col(r, "body", "description", "notes", "описание", "текст"), q, _date(col(r, "deadline", "due", "due date", "срок", "дата"))))
    return out


def parse(data: bytes) -> tuple[str, list[dict]]:
    text = data.decode("utf-8-sig", "replace").strip()
    if not text:
        raise HTTPException(422, "import.empty")
    if text[0] == "{":
        try:
            d = json.loads(text)
        except ValueError:
            raise HTTPException(422, "import.unknown") from None
        if isinstance(d, dict) and "cards" in d:
            kind, items = "trello", from_trello(d)
        else:
            raise HTTPException(422, "import.unknown")
    else:
        sample = text[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
        if not rows:
            raise HTTPException(422, "import.empty")
        head = {k.strip().upper() for k in rows[0] if k}
        kind, items = ("todoist", from_todoist(rows)) if {"TYPE", "CONTENT", "PRIORITY"} <= head else ("csv", from_csv(rows))
    items = [i for i in items if i["title"]]
    if not items:
        raise HTTPException(422, "import.empty")
    return kind, items[:MAX_ITEMS]
