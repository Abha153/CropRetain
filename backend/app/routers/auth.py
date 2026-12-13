import hmac

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app import models, schemas
from app.auth_utils import hash_password, verify_password, get_current_user
from app.services.login_tracking import record_login_event
from app.services import security_audit as audit
from app.errors import AppError
from app.demo_policy import is_demo_email, is_production

router = APIRouter(prefix="/auth", tags=["auth"])


def _farmer_dict(f: models.Farmer) -> dict:
    return {
        "id": f.id, "name": f.name, "email": f.email, "location": f.location,
        "crops": f.crops, "rating": f.rating, "phone": f.phone,
        "preferred_language": f.preferred_language, "fpo_group": f.fpo_group,
        "is_demo": is_demo_email(f.email),
    }


def _buyer_dict(b: models.Buyer) -> dict:
    return {
        "id": b.id, "company_name": b.company_name, "email": b.email,
        "location": b.location, "buyer_type": b.buyer_type,
        "verification_status": b.verification_status,
        "reliability_score": b.reliability_score,
        "preferred_language": b.preferred_language,
        "is_demo": is_demo_email(b.email),
    }


def _transporter_dict(t: models.Transporter) -> dict:
    return {
        "id": t.id, "name": t.name, "email": t.email, "phone": t.phone,
        "business_name": t.business_name, "service_area": t.service_area,
        "vehicle_types": t.vehicle_types, "preferred_language": t.preferred_language,
        "rating": t.rating, "rating_count": t.rating_count,
    }


@router.post("/register/farmer", response_model=schemas.Token)
def register_farmer(payload: schemas.FarmerRegister, request: Request, db: Session = Depends(get_db)):
    audit.check_register_limit(db, request)
    if db.query(models.Farmer).filter(models.Farmer.email == payload.email).first():
        raise AppError(status_code=400, code="ACCOUNT_EMAIL_EXISTS", detail="An account with this email already exists")
    farmer = models.Farmer(
        name=payload.name, email=payload.email,
        password_hash=hash_password(payload.password),
        phone=payload.phone, location=payload.location,
        latitude=payload.latitude, longitude=payload.longitude,
        crops=payload.crops, preferred_language=payload.preferred_language,
    )
    db.add(farmer)
    db.commit()
    db.refresh(farmer)
    token = audit.start_session(db, request, farmer.email, "farmer", farmer, event="register")
    return {"access_token": token, "role": "farmer", "user": _farmer_dict(farmer)}


@router.post("/register/buyer", response_model=schemas.Token)
def register_buyer(payload: schemas.BuyerRegister, request: Request, db: Session = Depends(get_db)):
    audit.check_register_limit(db, request)
    if db.query(models.Buyer).filter(models.Buyer.email == payload.email).first():
        raise AppError(status_code=400, code="ACCOUNT_EMAIL_EXISTS", detail="An account with this email already exists")
    buyer = models.Buyer(
        company_name=payload.company_name, email=payload.email,
        password_hash=hash_password(payload.password),
        phone=payload.phone, location=payload.location,
        latitude=payload.latitude, longitude=payload.longitude,
        buyer_type=payload.buyer_type, crops_of_interest=payload.crops_of_interest,
        verification_status="pending", reliability_score=60.0, payment_history_score=60.0,
        preferred_language=payload.preferred_language,
    )
    db.add(buyer)
    db.commit()
    db.refresh(buyer)
    token = audit.start_session(db, request, buyer.email, "buyer", buyer, event="register")
    return {"access_token": token, "role": "buyer", "user": _buyer_dict(buyer)}


@router.post("/register/transporter", response_model=schemas.Token)
def register_transporter(payload: schemas.TransporterRegister, request: Request, db: Session = Depends(get_db)):
    """Reuses the existing Farmer/Buyer registration pattern exactly --
    bcrypt hash + JWT with role='transporter'. No new auth mechanism."""
    audit.check_register_limit(db, request)
    if db.query(models.Transporter).filter(models.Transporter.email == payload.email).first():
        raise AppError(status_code=400, code="ACCOUNT_EMAIL_EXISTS", detail="An account with this email already exists")
    transporter = models.Transporter(
        name=payload.name, email=payload.email,
        password_hash=hash_password(payload.password),
        phone=payload.phone, business_name=payload.business_name,
        service_area=payload.service_area, vehicle_types=payload.vehicle_types,
        preferred_language=payload.preferred_language,
    )
    db.add(transporter)
    db.commit()
    db.refresh(transporter)
    token = audit.start_session(db, request, transporter.email, "transporter", transporter, event="register")
    return {"access_token": token, "role": "transporter", "user": _transporter_dict(transporter)}


@router.post("/login", response_model=schemas.Token)
def login(request: Request, username: str = Form(""), password: str = Form(""), db: Session = Depends(get_db)):
    """
    Existing auth decision logic below is UNCHANGED. The only additions are
    calls to record_login_event() for activity tracking (see
    app/services/login_tracking.py) -- each call is best-effort and cannot
    raise, alter the response, or affect who is allowed to log in. The
    success-path response (token + user dict) is fully built *before* the
    event is recorded, so even a database hiccup while logging the event
    can never change what a legitimate login returns.
    """
    email = username
    audit.check_login_limit(db, request, email)
    farmer = db.query(models.Farmer).filter(models.Farmer.email == email).first()
    if farmer and verify_password(password, farmer.password_hash):
        token = audit.start_session(db, request, farmer.email, "farmer", farmer)
        response = {"access_token": token, "role": "farmer", "user": _farmer_dict(farmer)}
        record_login_event(db, user_id=farmer.id, role="farmer", success=True, touch_last_login_on=farmer)
        return response

    buyer = db.query(models.Buyer).filter(models.Buyer.email == email).first()
    if buyer and verify_password(password, buyer.password_hash):
        token = audit.start_session(db, request, buyer.email, "buyer", buyer)
        response = {"access_token": token, "role": "buyer", "user": _buyer_dict(buyer)}
        record_login_event(db, user_id=buyer.id, role="buyer", success=True, touch_last_login_on=buyer)
        return response

    transporter = db.query(models.Transporter).filter(models.Transporter.email == email).first()
    if transporter and verify_password(password, transporter.password_hash):
        token = audit.start_session(db, request, transporter.email, "transporter", transporter)
        response = {"access_token": token, "role": "transporter", "user": _transporter_dict(transporter)}
        record_login_event(db, user_id=transporter.id, role="transporter", success=True, touch_last_login_on=transporter)
        return response

    # Failed login. Identify the targeted account when possible (by numeric
    # id + role only -- never by storing the email/username that was typed
    # or the password) so the admin dashboard can distinguish "wrong
    # password against a real account" from "attempt against an email that
    # doesn't exist at all".
    if farmer:
        record_login_event(db, user_id=farmer.id, role="farmer", success=False)
    elif buyer:
        record_login_event(db, user_id=buyer.id, role="buyer", success=False)
    elif transporter:
        record_login_event(db, user_id=transporter.id, role="transporter", success=False)
    else:
        record_login_event(db, user_id=None, role="unknown", success=False)

    account, role = next(((a, r) for a, r in ((farmer, "farmer"), (buyer, "buyer"), (transporter, "transporter")) if a),
                         (None, "unknown"))
    audit.record_failure(db, request, email, role, account)

    raise AppError(status_code=401, code="INVALID_LOGIN_CREDENTIALS", detail="Incorrect email or password")


@router.post("/admin/login", response_model=schemas.Token)
def admin_login(request: Request, username: str = Form(""), password: str = Form(""),
                db: Session = Depends(get_db)):
    """
    Single-operator admin login. Credentials come from environment
    configuration (see app/config.py) -- never hard-coded, never a normal
    user account, and never reachable via the farmer/buyer registration
    flow.
    """
    # Production never accepts the publicly documented default credentials
    # (or an empty password): the operator must set real ones first.
    if is_production(settings.app_env) and settings.admin_credentials_are_default:
        raise AppError(status_code=503, code="ADMIN_NOT_CONFIGURED",
                       detail="Admin login is disabled until ADMIN_USERNAME and ADMIN_PASSWORD are set")
    audit.check_login_limit(db, request, "admin:" + username)
    if not settings.admin_password:
        raise AppError(status_code=401, code="INVALID_ADMIN_CREDENTIALS", detail="Incorrect admin credentials")
    user_ok = hmac.compare_digest(username.encode(), settings.admin_username.encode())
    pass_ok = hmac.compare_digest(password.encode(), settings.admin_password.encode())
    if not (user_ok and pass_ok):
        audit.record_failure(db, request, "admin:" + username, "admin", None)
        raise AppError(status_code=401, code="INVALID_ADMIN_CREDENTIALS", detail="Incorrect admin credentials")
    token = audit.start_session(db, request, settings.admin_username, "admin", None,
                                identifier="admin:" + username)
    return {"access_token": token, "role": "admin", "user": {"username": settings.admin_username}}


@router.get("/me")
def me(current=Depends(get_current_user)):
    user, role = current["user"], current["role"]
    if role == "farmer":
        return {"role": role, "user": _farmer_dict(user)}
    if role == "transporter":
        return {"role": role, "user": _transporter_dict(user)}
    if role == "admin":
        return {"role": role, "user": user}
    return {"role": role, "user": _buyer_dict(user)}


# ---------------------------------------------------------------------------
# Logout, own sessions and own login history
# ---------------------------------------------------------------------------

def _owner(current) -> tuple:
    return current["role"], None if current["role"] == "admin" else current["user"].id


@router.post("/logout")
def logout(request: Request, current=Depends(get_current_user), db: Session = Depends(get_db)):
    if current["sid"]:
        audit.revoke(db, request, current["sid"], *_owner(current), event="logout")
    return {"logged_out": True}


@router.get("/sessions")
def my_sessions(current=Depends(get_current_user), db: Session = Depends(get_db)):
    role, user_id = _owner(current)
    rows = audit.live_sessions(db).filter_by(role=role, user_id=user_id)
    return [audit.session_out(s, current["sid"])
            for s in rows.order_by(models.UserSession.last_seen_at.desc()).limit(50)]


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, request: Request, current=Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if not audit.revoke(db, request, session_id, *_owner(current)):
        raise HTTPException(status_code=404, detail="Session not found")
    return {"revoked": True}


@router.post("/sessions/revoke-others")
def revoke_other_sessions(request: Request, current=Depends(get_current_user), db: Session = Depends(get_db)):
    role, user_id = _owner(current)
    others = [s.id for s in audit.live_sessions(db).filter_by(role=role, user_id=user_id)
              if s.id != current["sid"]]
    for sid in others:
        audit.revoke(db, request, sid, role, user_id)
    return {"revoked": len(others)}


@router.get("/login-history")
def my_login_history(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                     current=Depends(get_current_user), db: Session = Depends(get_db)):
    role, user_id = _owner(current)
    q = db.query(models.LoginAudit).filter_by(role=role, user_id=user_id)
    rows = (q.order_by(models.LoginAudit.id.desc())
            .offset((page - 1) * page_size).limit(page_size))
    return {"total": q.count(), "page": page, "page_size": page_size,
            "items": [audit.event_out(e) for e in rows]}
