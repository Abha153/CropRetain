import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models
from app.auth_utils import create_access_token
from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.services import mailer

PASSWORD = "correct-horse-1"


@pytest.fixture()
def env(monkeypatch):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(bind=engine)

    def db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = db
    sent = []
    monkeypatch.setattr(mailer, "send_alert", lambda to, subject, body: sent.append((to, subject, body)))
    monkeypatch.setattr(settings, "admin_username", "ops")
    monkeypatch.setattr(settings, "admin_password", "ops-password-1")
    client = TestClient(app)
    r = client.post("/auth/register/farmer", json={
        "name": "Asha", "email": "asha@example.com", "password": PASSWORD, "location": "Pune"})
    assert r.status_code == 200
    yield client, sent, Session, _h(r.json()["access_token"])
    app.dependency_overrides.pop(get_db, None)


def _h(token):
    return {"Authorization": f"Bearer {token}"}


def _login(client, password=PASSWORD, agent="Firefox Windows", email="asha@example.com"):
    return client.post("/auth/login", data={"username": email, "password": password},
                       headers={"User-Agent": agent})


def _admin(client):
    r = client.post("/auth/admin/login", data={"username": "ops", "password": "ops-password-1"})
    return _h(r.json()["access_token"])


def test_logout_revokes_the_token(env):
    client, _, _, _ = env
    headers = _h(_login(client).json()["access_token"])
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert client.post("/auth/logout", headers=headers).status_code == 200
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_own_sessions_can_be_listed_and_revoked_but_not_others(env):
    client, _, _, first = env
    second = _h(_login(client).json()["access_token"])
    rows = client.get("/auth/sessions", headers=second).json()
    assert len(rows) == 2 and sum(r["current"] for r in rows) == 1
    other = client.post("/auth/register/farmer", json={
        "name": "B", "email": "b@example.com", "password": PASSWORD, "location": "x"})
    other = _h(other.json()["access_token"])
    mine = next(r["id"] for r in rows if r["current"])
    assert client.delete(f"/auth/sessions/{mine}", headers=other).status_code == 404
    assert client.post("/auth/sessions/revoke-others", headers=second).json() == {"revoked": 1}
    assert client.get("/auth/me", headers=first).status_code == 401
    assert client.get("/auth/me", headers=second).status_code == 200


def test_production_rejects_tokens_without_a_session(env, monkeypatch):
    client = env[0]
    headers = _h(create_access_token("asha@example.com", "farmer"))
    monkeypatch.setattr(settings, "app_env", "production")
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_repeated_failures_are_blocked_and_alerted_once(env):
    client, sent, _, _ = env
    for _ in range(settings.login_max_failures):
        assert _login(client, "wrong-password").status_code == 401
    r = _login(client)  # even the right password waits out the window
    assert r.status_code == 429 and "Retry-After" in r.headers
    assert len([s for s in sent if "failed" in s[1]]) == 1
    assert "asha@example.com" in sent[-1][0]


def test_new_device_alert_and_history_hold_no_secrets(env):
    client, sent, Session, _ = env
    token = _login(client, agent="Chrome Android").json()["access_token"]
    assert "new device" in sent[-1][1]
    history = client.get("/auth/login-history", headers=_h(token)).json()
    assert history["items"][0]["new_device"] is True
    db = Session()
    stored = " ".join(str(getattr(row, c.name)) for model in (models.LoginAudit, models.UserSession)
                      for row in db.query(model) for c in model.__table__.columns)
    assert PASSWORD not in stored and token not in stored
    assert all(PASSWORD not in body and token not in body for _, _, body in sent)


def test_admin_monitoring_filters_and_is_admin_only(env):
    client, _, _, farmer = env
    _login(client, "wrong-password")
    for path in ("/admin/login-events", "/admin/login-stats", "/admin/sessions"):
        assert client.get(path, headers=farmer).status_code == 403
        assert client.get(path).status_code == 401
    admin = _admin(client)
    page = client.get("/admin/login-events?success=false&search=asha&page_size=1", headers=admin).json()
    assert page["total"] == 1 and page["items"][0]["email"] == "asha@example.com"
    stats = client.get("/admin/login-stats", headers=admin).json()
    assert stats["failed_logins"] == 1 and stats["active_sessions"] == 2
    target = next(s for s in client.get("/admin/sessions", headers=admin).json()["items"] if s["role"] == "farmer")
    assert client.delete(f"/admin/sessions/{target['id']}", headers=admin).status_code == 200
    assert client.get("/auth/me", headers=farmer).status_code == 401


def test_forwarded_for_is_ignored_unless_proxy_is_trusted(env, monkeypatch):
    client, _, Session, _ = env

    def last_ip():
        client.post("/auth/login", data={"username": "x@example.com", "password": "nope-nope"},
                    headers={"X-Forwarded-For": "1.1.1.1, 9.9.9.9"})
        return Session().query(models.LoginAudit).order_by(models.LoginAudit.id.desc()).first().ip

    assert last_ip() == "testclient"
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    assert last_ip() == "9.9.9.9"
