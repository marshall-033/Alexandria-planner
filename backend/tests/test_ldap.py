from ldap3 import MOCK_SYNC, OFFLINE_AD_2012_R2, Connection, Server

from app import ldapauth

from .conftest import new_client

DIR = {}


def mock_connect(cfg, user, password):
    srv = Server("mock", get_info=OFFLINE_AD_2012_R2)
    c = Connection(srv, user=user, password=password, client_strategy=MOCK_SYNC, raise_exceptions=True)
    for dn, attrs in DIR.items():
        c.strategy.add_entry(dn, attrs)
    c.bind()
    return c


def setup_dir():
    DIR.clear()
    DIR["cn=svc,ou=svc,dc=corp,dc=local"] = {"userPassword": "svc-pass", "sAMAccountName": "svc", "objectClass": "user"}
    DIR["cn=Ivan Petrov,ou=people,dc=corp,dc=local"] = {
        "userPassword": "Ivan-ad-pass", "sAMAccountName": "ivan.petrov", "objectClass": "user",
        "givenName": "Ivan", "sn": "Petrov", "mail": "ivan@corp.local", "userAccountControl": "512"}
    DIR["cn=Old Guy,ou=people,dc=corp,dc=local"] = {
        "userPassword": "Old-pass", "sAMAccountName": "old.guy", "objectClass": "user",
        "givenName": "Old", "sn": "Guy", "userAccountControl": "514"}


async def test_directory_sign_in(app, client, admin, monkeypatch):
    setup_dir()
    monkeypatch.setattr(ldapauth, "connect", mock_connect)
    cfg = {"url": "ldap://dc.corp.local", "bind_dn": "cn=svc,ou=svc,dc=corp,dc=local", "bind_password": "svc-pass",
           "base_dn": "ou=people,dc=corp,dc=local", "department_id": 1, "test_login": "ivan.petrov"}
    r = await client.put("/api/admin/ldap", json={**cfg, "bind_password": "wrong"})
    assert r.status_code == 422 and r.json()["detail"].startswith("ldap.failed")
    r = await client.put("/api/admin/ldap", json=cfg)
    assert r.status_code == 200, r.text
    assert r.json()["test"] == {"bind": True, "found": True, "name": "Ivan Petrov", "disabled": False}
    assert "bind_password" not in r.json()

    c = await new_client(app)
    assert (await c.post("/api/auth/login", json={"login": "ivan.petrov", "password": "nope"})).status_code == 401
    assert (await c.post("/api/auth/login", json={"login": "ivan.petrov", "password": ""})).status_code in (401, 422)
    r = await c.post("/api/auth/login", json={"login": "Ivan.Petrov", "password": "Ivan-ad-pass"})
    assert r.status_code == 200, r.text
    u = r.json()["user"]
    assert u["display_name"] == "Ivan Petrov" and u["email"] == "ivan@corp.local" and u["auth_source"] == "ldap"
    assert u["login"] == "ivan.petrov" and u["department_id"] == 1
    # second sign-in: the same account, not a new one
    c2 = await new_client(app)
    assert (await c2.post("/api/auth/login", json={"login": "ivan.petrov", "password": "Ivan-ad-pass"})).json()["user"]["id"] == u["id"]
    # the password lives in the directory
    assert (await c.post("/api/auth/password", json={"old_password": "Ivan-ad-pass", "new_password": "Something-new-1"})).json()["detail"] == "auth.ldap_password"
    # disabled in AD: refused
    assert (await new_client(app)).post is not None
    c3 = await new_client(app)
    assert (await c3.post("/api/auth/login", json={"login": "old.guy", "password": "Old-pass"})).status_code == 401
    # a directory entry whose login matches a local account in another case never becomes a second account
    me = (await client.get("/api/auth/me")).json()["user"]["login"]
    DIR["cn=Twin,ou=people,dc=corp,dc=local"] = {
        "userPassword": "Twin-pass", "sAMAccountName": me, "objectClass": "user", "givenName": "Twin", "userAccountControl": "512"}
    c5 = await new_client(app)
    r = await c5.post("/api/auth/login", json={"login": me.upper(), "password": "Twin-pass"})
    assert r.status_code == 401, r.text
    # local accounts are untouched by the directory
    assert (await client.delete("/api/admin/ldap")).status_code == 204
    c4 = await new_client(app)
    assert (await c4.post("/api/auth/login", json={"login": "ivan.petrov", "password": "Ivan-ad-pass"})).status_code == 401
