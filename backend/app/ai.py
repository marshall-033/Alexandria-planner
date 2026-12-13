"""Optional AI helper through any OpenAI-compatible chat API: a local Ollama or LM Studio, or a cloud service.

The admin sets it up in Admin → AI (AppSetting "ai": url, model, api_key). Nothing is sent anywhere until then.
Two things it does, both only on a person's click:
  suggest  — for a sticker being written: which quadrant and, if the text names one, which deadline;
  summary  — for a long discussion: where it stands now, in a few lines.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AppSetting

KEY = "ai"
DEFAULTS = {"enabled": False, "url": "", "model": "", "api_key": ""}
LANG = {"ru": "Russian", "en": "English", "de": "German", "cs": "Czech", "be": "Belarusian", "kk": "Kazakh", "ka": "Georgian",
        "pl": "Polish", "uk": "Ukrainian", "es": "Spanish", "pt": "Portuguese", "fr": "French", "it": "Italian", "tr": "Turkish",
        "zh": "Chinese", "ja": "Japanese", "ko": "Korean"}


class AIError(Exception):
    pass


async def load(db: AsyncSession) -> dict:
    row = await db.get(AppSetting, KEY)
    return {**DEFAULTS, **(row.value if row is not None and isinstance(row.value, dict) else {})}


async def save(db: AsyncSession, value: dict) -> None:
    row = await db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=value))
    else:
        row.value = value


def public(cfg: dict) -> dict:
    return {"enabled": cfg["enabled"], "url": cfg["url"], "model": cfg["model"], "has_key": bool(cfg.get("api_key"))}


def endpoint(url: str) -> str:
    u = url.strip().rstrip("/")
    if u.endswith("/chat/completions"):
        return u
    if not re.search(r"/v\d+$", u):
        u += "/v1"  # "http://ollama:11434" works as typed
    return u + "/chat/completions"


async def chat(cfg: dict, system: str, user: str, *, timeout: float = 60) -> str:
    headers = {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}
    body = {"model": cfg["model"], "temperature": 0.2, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.post(endpoint(cfg["url"]), json=body, headers=headers)
    except httpx.HTTPError as e:
        raise AIError(str(e) or e.__class__.__name__) from None
    if r.status_code >= 400:
        try:
            msg = r.json().get("error", {})
            msg = msg.get("message") if isinstance(msg, dict) else msg
        except ValueError:
            msg = r.text
        raise AIError(f"{r.status_code}: {str(msg)[:160]}")
    try:
        return r.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError):
        raise AIError("unexpected answer") from None


def _json(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)  # reasoning models think out loud first
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise AIError("unexpected answer")
    try:
        return json.loads(m.group(0))
    except ValueError:
        raise AIError("unexpected answer") from None


SUGGEST = """You help sort work notes on an Eisenhower matrix. Quadrants:
do = urgent and important; plan = important, not urgent; delegate = urgent, not important; drop = neither.
Today is {today} ({weekday}). Reply with JSON only:
{{"quadrant": "do|plan|delegate|drop", "deadline": "YYYY-MM-DD or null", "reason": "one short sentence in {lang}"}}
Set a deadline only if the note names or clearly implies a date or a time frame."""


async def suggest(cfg: dict, title: str, body: str, locale: str, today: date) -> dict:
    sys = SUGGEST.format(today=today.isoformat(), weekday=today.strftime("%A"), lang=LANG.get(locale, "English"))
    d = _json(await chat(cfg, sys, f"Title: {title}\n\n{body[:4000]}"))
    q = str(d.get("quadrant", "")).strip().lower()
    if q not in ("do", "plan", "delegate", "drop"):
        raise AIError("unexpected answer")
    deadline = None
    try:
        dl = date.fromisoformat(str(d.get("deadline") or "")[:10])
        if today <= dl <= today + timedelta(days=730):  # sane dates only
            deadline = dl
    except ValueError:
        pass
    return {"quadrant": q, "deadline": deadline, "reason": str(d.get("reason") or "")[:300]}


SUMMARY = """Summarize a work discussion for a busy colleague, in {lang}.
Three to five short lines: what is asked, what was agreed or answered, what is still open and who has to act.
Plain text, no headings, no greetings."""


async def summary(cfg: dict, title: str, body: str, messages: list[tuple[str, str]], locale: str) -> str:
    talk = "\n".join(f"{who}: {text}" for who, text in messages)[-12000:]
    out = await chat(cfg, SUMMARY.format(lang=LANG.get(locale, "English")), f"Sticker: {title}\n{body[:3000]}\n\nDiscussion:\n{talk}")
    return re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()[:2000]
