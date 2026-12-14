"""
Sessions, login audit and brute-force limits.

Limits are counted from the database, so they survive restarts and are shared
between instances. Nothing here receives a password, and tokens are never
stored or logged: a session row holds only the random id the token carries.
"""
import datetime as dt
import hashlib
import hmac
import secrets

from fastapi import Request
from sqlalchemy.orm import Session

from app import models
from app.config import settings, logger
from app.errors import AppError
from app.services import mailer


def _now() -> dt.datetime:
    return dt.datetime.utcnow()


def _iso(value):
    return value.isoformat() + "Z" if value else None


def _keyed_hash(value: str) -> str:
    return hmac.new(settings.secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()


def client_ip(request: Request) -> str:
    hops = settings.trusted_proxy_hops
    if hops > 0:
        chain = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
        if len(chain) >= hops:
            return chain[-hops][:45]  # entries further left are client-controlled
    return (request.client.host if request.client else "unknown")[:45]


def _agent(request: Request) -> str:
    return request.headers.get("user-agent", "")[:300]


def device_label(agent: str) -> str:
    browser = next((name for token, name in (("Edg", "Edge"), ("OPR", "Opera"), ("Firefox", "Firefox"),
                    ("Chrome", "Chrome"), ("Safari", "Safari")) if token in agent), "Unknown browser")
    system = next((name for token, name in (("Android", "Android"), ("iPhone", "iOS"), ("iPad", "iPadOS"),
                   ("Windows", "Windows"), ("Mac OS", "macOS"), ("Linux", "Linux")) if token in agent), "unknown OS")
    return f"{browser} on {system}"


def _add(db: Session, request: Request, *, event: str, success: bool, role: str, user_id,
         identifier: str = None, session_id: str = None, new_device=False, suspicious=False):
    """Best-effort write: auditing must never turn a valid request into a 500."""
    try:
        db.add(models.LoginAudit(
            event=event, success=success, role=role, user_id=user_id,
            identifier_hash=_keyed_hash(identifier.strip().lower()) if identifier else None,
            ip=client_ip(request), user_agent=_agent(request), session_id=session_id,
            new_device=new_device, suspicious=suspicious,
        ))
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("login audit write failed: %s", type(exc).__name__)


def _recent(db: Session, minutes: int, events: tuple):
    return db.query(models.LoginAudit).filter(
        models.LoginAudit.created_at >= _now() - dt.timedelta(minutes=minutes),
        models.LoginAudit.event.in_(events))


def _too_many(minutes: int) -> AppError:
    return AppError(status_code=429, code="TOO_MANY_ATTEMPTS",
                    detail="Too many attempts. Please try again later.",
                    headers={"Retry-After": str(minutes * 60)})


def check_login_limit(db: Session, request: Request, identifier: str) -> None:
    window = settings.login_window_minutes
    ip = client_ip(request)
    failures = _recent(db, window, ("login_failed",)).filter(models.LoginAudit.ip == ip)
    mine = failures.filter(models.LoginAudit.identifier_hash == _keyed_hash(identifier.strip().lower()))
    if mine.count() >= settings.login_max_failures or failures.count() >= settings.login_ip_max_failures:
        _add(db, request, event="login_blocked", success=False, role="unknown", user_id=None,
             identifier=identifier, suspicious=True)
        raise _too_many(window)


def check_register_limit(db: Session, request: Request) -> None:
    made = _recent(db, 60, ("register",)).filter(models.LoginAudit.ip == client_ip(request))
    if made.count() >= settings.register_max_per_hour:
        raise _too_many(60)


def record_failure(db: Session, request: Request, identifier: str, role: str, account) -> None:
    key = _keyed_hash(identifier.strip().lower())
    # Counted across all IPs so a distributed attack on one account is seen.
    count = _recent(db, settings.login_window_minutes, ("login_failed",)).filter(
        models.LoginAudit.identifier_hash == key).count() + 1
    suspicious = count >= settings.login_max_failures
    _add(db, request, event="login_failed", success=False, role=role,
         user_id=account.id if account else None, identifier=identifier, suspicious=suspicious)
    if count == settings.login_max_failures:  # one alert per burst, not one per attempt
        recipients = [account.email] if account else []
        mailer.send_alert(recipients + [settings.security_alert_email],
                          "CropRetain: repeated failed sign-in attempts",
                          f"{count} failed sign-in attempts were made on a {role} account.\n"
                          f"Latest: {_iso(_now())}, IP {client_ip(request)}, {device_label(_agent(request))}.")


def start_session(db: Session, request: Request, subject: str, role: str, account,
                  event: str = "login", identifier: str = None) -> str:
    """Create a session row, audit it, send alerts and return the access token."""
    from app.auth_utils import create_access_token  # auth_utils imports this module

    user_id = account.id if account else None
    agent = _agent(request)
    device = _keyed_hash(agent)
    known = db.query(models.UserSession).filter_by(role=role, user_id=user_id)
    new_device = known.first() is not None and known.filter_by(device_hash=device).first() is None
    sid = secrets.token_hex(16)
    db.add(models.UserSession(
        id=sid, role=role, user_id=user_id, ip=client_ip(request), user_agent=agent, device_hash=device,
        expires_at=_now() + dt.timedelta(minutes=settings.access_token_expire_minutes)))
    db.commit()
    token = create_access_token(subject=subject, role=role, sid=sid)
    if account is not None:
        db.refresh(account)  # commit expired it; callers serialise it next
    _add(db, request, event=event, success=True, role=role, user_id=user_id,
         identifier=identifier or subject, session_id=sid, new_device=new_device)
    wanted = settings.login_alerts == "all" or (settings.login_alerts == "new_device" and new_device)
    if event == "login" and wanted:
        recipient = account.email if account else settings.security_alert_email
        subject_line = "CropRetain: sign-in from a new device" if new_device else "CropRetain: successful sign-in"
        mailer.send_alert([recipient], subject_line,
                          f"Your {role} account signed in at {_iso(_now())}.\n"
                          f"IP {client_ip(request)}, {device_label(agent)}.\n\n"
                          "If this was not you, revoke the session in CropRetain and contact support.")
    return token


def live_sessions(db: Session):
    return db.query(models.UserSession).filter(
        models.UserSession.revoked_at.is_(None), models.UserSession.expires_at > _now())


def active_session(db: Session, sid: str, role: str):
    session = live_sessions(db).filter(models.UserSession.id == sid, models.UserSession.role == role).first()
    if session and _now() - session.last_seen_at > dt.timedelta(minutes=5):
        session.last_seen_at = _now()
        db.commit()
    return session


def revoke(db: Session, request: Request, sid: str, role: str, user_id, event="session_revoked") -> bool:
    """Revoke a live session, only if it belongs to (role, user_id)."""
    session = live_sessions(db).filter_by(id=sid, role=role, user_id=user_id).first()
    if not session:
        return False
    session.revoked_at = _now()
    db.commit()
    _add(db, request, event=event, success=True, role=role, user_id=user_id, session_id=sid)
    return True


def session_out(s, current_sid: str = None) -> dict:
    return {"id": s.id, "ip": s.ip, "device": device_label(s.user_agent or ""),
            "created_at": _iso(s.created_at), "last_seen_at": _iso(s.last_seen_at),
            "expires_at": _iso(s.expires_at), "current": s.id == current_sid}


def event_out(e) -> dict:
    return {"id": e.id, "event": e.event, "success": e.success, "role": e.role, "user_id": e.user_id,
            "ip": e.ip, "device": device_label(e.user_agent or ""), "new_device": e.new_device,
            "suspicious": e.suspicious, "timestamp": _iso(e.created_at)}


def prune(db: Session) -> None:
    """Retention: drop old audit rows and long-expired sessions."""
    cutoff = _now() - dt.timedelta(days=settings.login_audit_retention_days)
    db.query(models.LoginAudit).filter(models.LoginAudit.created_at < cutoff).delete()
    db.query(models.UserSession).filter(models.UserSession.expires_at < cutoff).delete()
    db.commit()
