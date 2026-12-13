"""Sign-in with the company directory (LDAP / Active Directory).

Set up in Admin → Sign-in (AppSetting "ldap"). A person types their usual work login and password:
1. the Planner binds with the service account and looks the login up (user_filter, e.g. sAMAccountName for AD);
2. it binds as the found entry with the typed password: that is the password check;
3. a disabled AD account (userAccountControl bit 2) is refused and the Planner account is switched off too.
People who are not in the Planner yet are created on their first sign-in (if allowed), with the name and
e-mail from the directory, as employees of the chosen team. Accounts created by the admin by hand stay local.
The password itself is never stored here.
"""

from __future__ import annotations

import asyncio
import logging
import ssl as _ssl

from ldap3 import NONE, SIMPLE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPException
from ldap3.utils.conv import escape_filter_chars
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AppSetting

log = logging.getLogger("planner.ldap")
KEY = "ldap"
AD_DISABLED = 0x2

DEFAULTS = {
    "enabled": False, "url": "", "starttls": False, "verify_cert": True, "bind_dn": "", "bind_password": "",
    "base_dn": "", "user_filter": "(&(objectClass=user)(sAMAccountName={login}))",
    "attr_first": "givenName", "attr_last": "sn", "attr_mail": "mail", "auto_create": True, "department_id": None,
}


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
    return {**{k: v for k, v in cfg.items() if k != "bind_password"}, "has_password": bool(cfg.get("bind_password"))}


def server(cfg: dict) -> Server:
    tls = Tls(validate=_ssl.CERT_REQUIRED if cfg.get("verify_cert", True) else _ssl.CERT_NONE)
    url = cfg["url"].strip()
    return Server(url, use_ssl=url.lower().startswith("ldaps://"), tls=tls, get_info=NONE, connect_timeout=8)


def connect(cfg: dict, user: str | None, password: str | None) -> Connection:
    """Bound connection or an LDAPException. Kept separate so tests can swap in ldap3's mock strategy."""
    c = Connection(server(cfg), user=user, password=password, authentication=SIMPLE, receive_timeout=10, raise_exceptions=True)
    if cfg.get("starttls") and not cfg["url"].lower().startswith("ldaps://"):
        c.open()
        c.start_tls()
    c.bind()
    return c


def _first(entry, attr: str) -> str:
    if not attr or attr not in entry:
        return ""
    v = entry[attr].value
    if isinstance(v, list):
        v = v[0] if v else ""
    return str(v or "")


def find(cfg: dict, login: str) -> dict | None:
    """Directory entry for a login, via the service account: {dn, first, last, mail, disabled}."""
    c = connect(cfg, cfg.get("bind_dn") or None, cfg.get("bind_password") or None)
    try:
        flt = cfg["user_filter"].replace("{login}", escape_filter_chars(login))
        attrs = [a for a in (cfg.get("attr_first"), cfg.get("attr_last"), cfg.get("attr_mail"), "userAccountControl") if a]
        c.search(cfg["base_dn"], flt, attributes=attrs, size_limit=2)
        entries = [e for e in c.entries]
        if len(entries) != 1:  # unknown, or ambiguous: never guess
            return None
        e = entries[0]
        uac = _first(e, "userAccountControl")
        return {"dn": e.entry_dn, "first": _first(e, cfg.get("attr_first")), "last": _first(e, cfg.get("attr_last")),
                "mail": _first(e, cfg.get("attr_mail")), "disabled": bool(uac.isdigit() and int(uac) & AD_DISABLED)}
    finally:
        c.unbind()


def check_password(cfg: dict, dn: str, password: str) -> bool:
    if not password:  # an empty password is an anonymous bind in LDAP: it always "succeeds"
        return False
    try:
        connect(cfg, dn, password).unbind()
        return True
    except LDAPException:
        return False


def authenticate_sync(cfg: dict, login: str, password: str) -> dict | None:
    """The entry if login + password are right and the account is not disabled; None otherwise."""
    try:
        entry = find(cfg, login)
    except LDAPException as e:
        log.warning("directory lookup failed: %s", e)
        raise
    if entry is None or entry["disabled"]:
        return entry if entry and entry["disabled"] else None
    return entry if check_password(cfg, entry["dn"], password) else None


async def authenticate(cfg: dict, login: str, password: str) -> dict | None:
    return await asyncio.to_thread(authenticate_sync, cfg, login, password)


def test_sync(cfg: dict, login: str | None) -> dict:
    """Admin's "check": the service account binds; optionally a login is found."""
    c = connect(cfg, cfg.get("bind_dn") or None, cfg.get("bind_password") or None)
    c.unbind()
    out = {"bind": True}
    if login:
        e = find(cfg, login)
        out["found"] = e is not None
        if e:
            out["name"] = f"{e['first']} {e['last']}".strip()
            out["disabled"] = e["disabled"]
    return out

