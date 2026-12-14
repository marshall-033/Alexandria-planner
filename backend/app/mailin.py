"""Stickers from mail: the Planner reads a mailbox over IMAP and turns every unread letter into a sticker.

The admin sets the mailbox in Admin → Integrations (AppSetting "mail"). People forward letters there:
* the sender is a Planner user (their e-mail in the profile matches, and our mail server confirmed the address
*   with DMARC or DKIM) → the sticker is theirs, to the target person;
  a letter the target sends to themselves becomes a personal sticker;
* anyone else → a sender account named after the address (one per address, reused).
Subject = title, the plain-text part = body (quoted history trimmed), attachments are kept.
The letter is marked as read only after the sticker is saved, so nothing is lost on a crash.
"""

from __future__ import annotations

import asyncio
import email
import email.policy
import hashlib
import imaplib
import logging
import re
from email.message import EmailMessage
from email.utils import parseaddr

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from . import stickers as lc
from .models import AppSetting, User, utcnow
from .senders import new_bot

log = logging.getLogger("planner.mail")
KEY = "mail"
POLL_SECONDS = 120
MAX_PER_PASS = 50


async def load(db: AsyncSession) -> dict | None:
    row = await db.get(AppSetting, KEY)
    return row.value if row is not None and isinstance(row.value, dict) else None


async def save(db: AsyncSession, value: dict | None) -> None:
    row = await db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=value))
    else:
        row.value = value


def public(cfg: dict | None) -> dict:
    """What the admin page sees: never the password."""
    if not cfg:
        return {"configured": False}
    return {"configured": True, **{k: v for k, v in cfg.items() if k != "password"}, "has_password": bool(cfg.get("password"))}


# ---------------------------------------------------------------- IMAP (blocking, run in a thread)


def connect(cfg: dict) -> imaplib.IMAP4:
    cls = imaplib.IMAP4_SSL if cfg.get("ssl", True) else imaplib.IMAP4
    m = cls(cfg["host"], int(cfg.get("port") or (993 if cfg.get("ssl", True) else 143)), timeout=20)
    if not cfg.get("ssl", True) and cfg.get("starttls", True):
        m.starttls()
    m.login(cfg["user"], cfg["password"])
    return m


def fetch_unseen(cfg: dict) -> list[tuple[bytes, bytes]]:
    """[(uid, raw letter)] of unread letters, oldest first; does not mark them."""
    m = connect(cfg)
    try:
        m.select(cfg.get("folder") or "INBOX")
        typ, data = m.uid("SEARCH", None, "UNSEEN")
        uids = (data[0] or b"").split()[:MAX_PER_PASS] if typ == "OK" else []
        out = []
        for uid in uids:
            typ, msg = m.uid("FETCH", uid, "(BODY.PEEK[])")
            if typ == "OK" and msg and isinstance(msg[0], tuple):
                out.append((uid, msg[0][1]))
        return out
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass


def mark_seen(cfg: dict, uids: list[bytes]) -> None:
    if not uids:
        return
    m = connect(cfg)
    try:
        m.select(cfg.get("folder") or "INBOX")
        m.uid("STORE", b",".join(uids), "+FLAGS", "(\\Seen)")
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass


def check(cfg: dict) -> int:
    """Test the settings: number of unread letters waiting."""
    m = connect(cfg)
    try:
        typ, _ = m.select(cfg.get("folder") or "INBOX")
        if typ != "OK":
            raise imaplib.IMAP4.error("folder")
        typ, data = m.uid("SEARCH", None, "UNSEEN")
        return len((data[0] or b"").split()) if typ == "OK" else 0
    finally:
        try:
            m.logout()
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------- parsing

_QUOTE = re.compile(r"^(>|On .+ wrote:|-----Original Message-----|-{2,} ?Forwarded message|\d{1,2}[./]\d{1,2}[./]\d{2,4}.+(пишет|написал|wrote):)", re.I)


def text_of(msg: EmailMessage) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    body = part.get_content()
    if part.get_content_type() == "text/html":
        body = re.sub(r"<(br|/p|/div|/li)[^>]*>", "\n", body, flags=re.I)
        body = re.sub(r"<[^>]+>", "", body)
        import html

        body = html.unescape(body)
    lines = []
    for line in body.replace("\r", "").split("\n"):
        if _QUOTE.match(line.strip()) and lines:  # keep forwarded letters whole, cut reply history
            if not line.strip().lower().startswith(("-- forwarded", "---------- forwarded")):
                break
        lines.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def parse(raw: bytes) -> dict:
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    name, addr = parseaddr(str(msg.get("From", "")))
    subject = str(msg.get("Subject", "")).strip()
    for prefix in ("fwd:", "fw:", "re:", "пересл:", "отв:"):
        while subject.lower().startswith(prefix):
            subject = subject[len(prefix):].strip()
    files = []
    for part in msg.iter_attachments():
        data = part.get_payload(decode=True) or b""
        if data and len(data) <= lc.MAX_UPLOAD:
            files.append((part.get_filename() or "file", part.get_content_type(), data))
    body = text_of(msg)
    addr = addr.strip().lower()
    return {"name": name.strip(), "addr": addr, "subject": subject, "body": body, "files": files,
            "verified": verified(msg, addr)}


def _domain_ok(d: str, frm: str) -> bool:
    d, frm = d.strip().strip(";").lower().rsplit("@", 1)[-1], frm.lower()
    return bool(d) and (frm == d or frm.endswith("." + d) or d.endswith("." + frm))


def verified(msg: EmailMessage, addr: str) -> bool:
    """True only when the receiving mail server vouches for the From address.

    Anyone can write any From: line. The topmost Authentication-Results header is the one our own mail
    server added on receipt; it is trusted when DMARC passed, or DKIM passed for the From domain.
    Without it a letter still becomes a sticker, but from a separate e-mail sender, never from a colleague."""
    if "@" not in addr:
        return False
    dom = addr.rsplit("@", 1)[1]
    ar = msg.get_all("Authentication-Results") or []
    if not ar:
        return False
    top = str(ar[0]).lower()
    if re.search(r"\bdmarc=pass\b", top):
        m = re.search(r"header\.from=([^\s;]+)", top)
        return m is None or _domain_ok(m.group(1), dom)
    for m in re.finditer(r"\bdkim=pass\b[^;]*?header\.(?:d|i)=@?([^\s;]+)", top):
        if _domain_ok(m.group(1), dom):
            return True
    return False


# ---------------------------------------------------------------- stickers


async def sender_for(db: AsyncSession, name: str, addr: str, verified: bool = False) -> User:
    if addr and verified:
        u = await db.scalar(select(User).where(func.lower(User.email) == addr, User.is_bot.is_(False),
                                               User.is_active.is_(True), User.deleted_at.is_(None)))
        if u is not None:
            return u
    login = "mail." + hashlib.sha256(addr.encode()).hexdigest()[:12]
    bot = await db.scalar(select(User).where(User.login == login))
    if bot is None:
        bot = await new_bot(db, name or addr or "e-mail")
        bot.login = login
        bot.email = addr or None
    return bot


async def to_sticker(db: AsyncSession, cfg: dict, letter: dict) -> int:
    target = await lc.active_user(db, cfg["user_id"])
    author = await sender_for(db, letter["name"], letter["addr"], letter.get("verified", False))
    title = letter["subject"] or (letter["body"].split("\n", 1)[0] if letter["body"] else "") or "(no subject)"
    own = author.id == target.id
    s = await lc.create(db, author, title=title[:200], body=letter["body"][:20000], personal=own,
                        urgent=bool(cfg.get("urgent")), important=bool(cfg.get("important", True)),
                        recipient_ids=None if own else [target.id], source="mail")
    for fname, ctype, data in letter["files"][:10]:
        lc.store_attachment(db, s, author, fname, ctype, data)
    return s.id


async def run_once(db: AsyncSession) -> int:
    cfg = await load(db)
    if not cfg or not cfg.get("enabled") or not cfg.get("password"):
        return 0
    try:
        letters = await asyncio.to_thread(fetch_unseen, cfg)
    except Exception as e:  # noqa: BLE001 - wrong password, server down: report on the admin page
        cfg = {**cfg, "error": str(e)[:200], "checked_at": utcnow().isoformat()}
        await save(db, cfg)
        await db.commit()
        return 0
    done: list[bytes] = []
    for uid, raw in letters:
        try:
            await to_sticker(db, cfg, parse(raw))
            await db.commit()
            done.append(uid)
        except Exception:  # noqa: BLE001 - one bad letter must not block the rest
            await db.rollback()
            log.exception("could not turn letter %s into a sticker", uid)
            done.append(uid)  # do not retry a broken letter forever
    if done:
        await asyncio.to_thread(mark_seen, cfg, done)
    cfg = await load(db) or cfg
    await save(db, {**cfg, "error": None, "checked_at": utcnow().isoformat(), "count": int(cfg.get("count") or 0) + len(letters)})
    await db.commit()
    return len(letters)


async def loop(sm) -> None:
    while True:
        try:
            async with sm() as db:
                await run_once(db)
        except Exception:  # noqa: BLE001
            log.exception("mail pass failed")
        await asyncio.sleep(POLL_SECONDS)
