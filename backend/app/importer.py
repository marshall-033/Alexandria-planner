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
URGENT_WORDS = ("urgent", "срочно", "asap", "dringend", "naléhavé", "pilne", "urgente", "терміново", "acil", "紧急", "緊急", "긴급")

# Column headers people use in a hand-made table, in every interface language.
TITLE_COLS = ("title", "name", "task", "subject", "задача", "название", "заголовок", "titel", "název", "úkol", "tytuł", "zadanie",
              "назва", "завдання", "título", "tarea", "tarefa", "titre", "tâche", "titolo", "attività", "compito", "başlık", "görev",
              "标题", "任务", "タイトル", "タスク", "件名", "제목", "할 일", "작업", "სათაური", "დავალება", "тапсырма", "атауы", "назва задачы")
BODY_COLS = ("body", "description", "notes", "описание", "текст", "beschreibung", "popis", "opis", "notatki", "опис", "descripción",
             "notas", "descrição", "notes", "commentaire", "descrizione", "note", "açıklama", "notlar", "描述", "备注", "説明", "メモ",
             "설명", "메모", "აღწერა", "сипаттама", "апісанне")
DUE_COLS = ("deadline", "due", "due date", "срок", "дата", "frist", "fällig", "termín", "termin", "термін", "fecha límite",
            "vencimiento", "prazo", "échéance", "scadenza", "son tarih", "截止日期", "期限", "마감", "마감일", "기한", "ვადა", "мерзім", "тэрмін")
QUAD_COLS = ("quadrant", "квадрант", "quadrant", "kvadrant", "kwadrant", "ćwiartka", "cuadrante", "quadrante", "çeyrek", "象限", "사분면", "კვადრანტი")
URGENT_COLS = ("urgent", "срочно", "dringend", "naléhavé", "pilne", "терміново", "urgente", "acil", "紧急", "緊急", "긴급", "სასწრაფო", "шұғыл", "тэрмінова")
IMPORTANT_COLS = ("important", "важно", "wichtig", "důležité", "ważne", "важливо", "importante", "önemli", "重要", "중요", "მნიშვნელოვანი", "маңызды", "важна")


def _date(v, month_first: bool = False) -> date | None:
    """ISO first; 05/01/2027 is 5 January everywhere except North America, where it is May 1."""
    if not v:
        return None
    s = str(v).strip()
    for parse in (lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")).date(), date.fromisoformat):
        try:
            return parse(s[:25] if "T" in s else s[:10])
        except ValueError:
            pass
    slash = ("%m/%d/%Y", "%d/%m/%Y") if month_first else ("%d/%m/%Y", "%m/%d/%Y")
    for fmt in ("%d.%m.%Y", *slash, "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            pass
    return None


def _flag(v) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "y", "да", "x", "+", "ja", "ano", "tak", "так", "sí", "si", "sim", "oui", "evet", "是", "はい", "예", "კი", "иә", "✓", "✔")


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


def from_todoist(rows: list[dict], month_first: bool = False) -> list[dict]:
    pq = {"4": Quadrant.do, "3": Quadrant.plan, "2": Quadrant.delegate, "1": Quadrant.drop}
    out = []
    for r in rows:
        if (r.get("TYPE") or "").lower() != "task":
            continue
        out.append(item(r.get("CONTENT", ""), r.get("DESCRIPTION", ""), pq.get(str(r.get("PRIORITY", "")).strip(), Quadrant.plan), _date(r.get("DATE"), month_first)))
    return out


def from_csv(rows: list[dict], month_first: bool = False) -> list[dict]:
    def col(r: dict, *names: str) -> str:
        low = {k.strip().lower(): v for k, v in r.items() if k}
        for n in names:
            if low.get(n):
                return low[n]
        return ""

    out = []
    for r in rows:
        title = col(r, *TITLE_COLS)
        if not title.strip():
            continue
        qv = col(r, *QUAD_COLS).strip().lower()
        try:
            q = Quadrant(qv)
        except ValueError:
            imp = col(r, *IMPORTANT_COLS)
            q = Quadrant.from_flags(_flag(col(r, *URGENT_COLS)), _flag(imp) if imp else True)
        out.append(item(title, col(r, *BODY_COLS), q, _date(col(r, *DUE_COLS), month_first)))
    return out


def parse(data: bytes, month_first: bool = False) -> tuple[str, list[dict]]:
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
        kind, items = ("todoist", from_todoist(rows, month_first)) if {"TYPE", "CONTENT", "PRIORITY"} <= head else ("csv", from_csv(rows, month_first))
    items = [i for i in items if i["title"]]
    if not items:
        raise HTTPException(422, "import.empty")
    return kind, items[:MAX_ITEMS]
