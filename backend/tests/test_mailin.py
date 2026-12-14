from email.message import EmailMessage

from app import mailin
from app import db as dbmod

from .test_stickers import team  # noqa: F401 - fixture


def letter(frm: str, subject: str, body: str, attach: bool = False) -> bytes:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = frm, "planner@example.com", subject
    m.set_content(body)
    if attach:
        m.add_attachment(b"hello", maintype="text", subtype="plain", filename="note.txt")
    return m.as_bytes()


class FakeIMAP:
    box: dict[bytes, tuple[bytes, bool]] = {}

    def __init__(self, *a, **k): pass
    def login(self, u, p):
        if p != "secret":
            raise mailin.imaplib.IMAP4.error("AUTHENTICATIONFAILED")
    def select(self, folder): return "OK", [b"1"]
    def logout(self): pass
    def starttls(self): pass

    def uid(self, cmd, *args):
        if cmd == "SEARCH":
            return "OK", [b" ".join(k for k, (_, seen) in self.box.items() if not seen)]
        if cmd == "FETCH":
            return "OK", [(b"1", self.box[args[0]][0])]
        if cmd == "STORE":
            for u in args[0].split(b","):
                self.box[u] = (self.box[u][0], True)
            return "OK", []


async def test_mail_to_sticker(app, client, team, monkeypatch):
    monkeypatch.setattr(mailin.imaplib, "IMAP4_SSL", FakeIMAP)
    ivan_id, ivan = team["ivan"]
    FakeIMAP.box = {
        b"1": (letter("Client <client@shop.example>", "Fwd: Invoice question", "Hello, where is my invoice?\n\nOn Mon, X wrote:\n> old", True), False),
    }
    cfg = {"host": "imap.example.com", "user": "planner", "password": "wrong", "user_id": ivan_id}
    r = await client.put("/api/admin/mail", json=cfg)
    assert r.status_code == 422 and r.json()["detail"].startswith("mail.failed")
    r = await client.put("/api/admin/mail", json={**cfg, "password": "secret"})
    assert r.status_code == 200 and r.json()["waiting"] == 1 and "password" not in r.json()

    async with dbmod.sessionmaker()() as db:
        assert await mailin.run_once(db) == 1
        assert await mailin.run_once(db) == 0  # marked as read
    board = (await ivan.get("/api/board")).json()
    s = next(x for x in board if x["title"] == "Invoice question")
    assert s["author"]["display_name"] == "Client" and s["source"] == "mail" and s["attachments"] == 1
    detail = (await ivan.get(f"/api/stickers/{s['id']}")).json()
    assert detail["body"] == "Hello, where is my invoice?"


def test_from_line_is_trusted_only_when_the_server_vouches():
    def msg(ar: str | None, frm: str = "boss@corp.example") -> bytes:
        m = EmailMessage()
        if ar is not None:
            m["Authentication-Results"] = ar
        m["From"], m["Subject"] = frm, "Pay this now"
        m.set_content("x")
        return m.as_bytes()

    assert mailin.parse(msg(None))["verified"] is False  # anyone can type any From:
    assert mailin.parse(msg("mx.corp.example; spf=pass; dmarc=fail header.from=corp.example"))["verified"] is False
    assert mailin.parse(msg("mx.corp.example; dkim=pass header.d=evil.example"))["verified"] is False
    assert mailin.parse(msg("mx.corp.example; dkim=pass header.d=corp.example"))["verified"] is True
    assert mailin.parse(msg("mx.corp.example; dkim=pass header.i=@mail.corp.example"))["verified"] is True
    assert mailin.parse(msg("mx.corp.example; dmarc=pass (p=reject) header.from=corp.example"))["verified"] is True


async def test_spoofed_colleague_becomes_a_separate_sender(app, client, team, monkeypatch):
    from sqlalchemy import update

    from app.models import User

    monkeypatch.setattr(mailin.imaplib, "IMAP4_SSL", FakeIMAP)
    ivan_id, ivan = team["ivan"]
    async with dbmod.sessionmaker()() as db:
        await db.execute(update(User).where(User.id != ivan_id, User.is_bot.is_(False)).values(email=None))
        boss = await db.scalar(select_first_other(ivan_id))
        boss.email = "boss@corp.example"
        boss_name = boss.display_name
        await db.commit()
    FakeIMAP.box = {
        b"1": (letter("Boss <boss@corp.example>", "Fake order", "send money"), False),
        b"2": (b"Authentication-Results: mx.corp.example; dkim=pass header.d=corp.example\r\n"
               + letter("Boss <boss@corp.example>", "Real order", "ok"), False),
    }
    r = await client.put("/api/admin/mail", json={"host": "imap.example.com", "user": "planner", "password": "secret", "user_id": ivan_id})
    assert r.status_code == 200
    async with dbmod.sessionmaker()() as db:
        assert await mailin.run_once(db) == 2
    board = (await ivan.get("/api/board")).json()
    fake = next(x for x in board if x["title"] == "Fake order")
    real = next(x for x in board if x["title"] == "Real order")
    assert real["author"]["display_name"] == boss_name
    assert fake["author"]["display_name"] != boss_name and fake["author"]["id"] != real["author"]["id"]


def select_first_other(uid: int):
    from sqlalchemy import select

    from app.models import User

    return select(User).where(User.id != uid, User.is_bot.is_(False)).order_by(User.id).limit(1)
