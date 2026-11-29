"""
Demo-seeded verification is never shown as PLATFORM_VERIFIED, and the repair
of older seeded rows never overwrites a real review.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

@pytest.fixture()
def db():
    from app.database import Base
    from app import models  # noqa: F401
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    yield session
    session.close()


def _buyer(db, email):
    from app import models
    b = models.Buyer(company_name=f"Co {email}", email=email, password_hash="x",
                     location="Raipur", verification_status="verified")
    db.add(b)
    db.commit()
    return b


def _verification(db, buyer, **kw):
    from app import models
    v = models.BuyerVerification(buyer_id=buyer.id, verification_status="VERIFIED",
                                 verification_method="PLATFORM_VERIFIED", **kw)
    db.add(v)
    db.commit()
    return v


def test_legacy_seeded_verification_is_marked_demo_not_platform_verified(db):
    from app.routers.buyer_verification import display_info
    from app.seed_data import ensure_demo_buyer_verification_records

    buyer = _buyer(db, "legacy@cropretain.demo")
    rec = _verification(db, buyer, document_urls=["demo://legacy_gst.pdf"])
    assert display_info(rec)["status"] == "PLATFORM_VERIFIED"      # the old, misleading state

    ensure_demo_buyer_verification_records(db, demo_emails={"legacy@cropretain.demo"})
    db.expire_all()
    rec = db.query(type(rec)).filter_by(buyer_id=buyer.id).one()
    assert rec.reviewed_by == "demo-seed"
    assert display_info(rec)["status"] == "DEMO_SEED"
    # Only the marker changed.
    assert (rec.verification_status, rec.verification_method) == ("VERIFIED", "PLATFORM_VERIFIED")


def test_backfill_never_overwrites_a_real_review(db):
    from app.routers.buyer_verification import display_info
    from app.seed_data import ensure_demo_buyer_verification_records

    reviewed = _buyer(db, "reviewed@cropretain.demo")       # real admin reviewed it
    rec_reviewed = _verification(db, reviewed, document_urls=["demo://x.pdf"],
                                 reviewed_by="admin@cropretain.test")
    real_docs = _buyer(db, "realdocs@cropretain.demo")      # real (non-demo://) evidence
    rec_real = _verification(db, real_docs, document_urls=["https://files.example.test/gst.pdf"])
    no_docs = _buyer(db, "nodocs@cropretain.demo")          # nothing proves it is seed data
    rec_none = _verification(db, no_docs)

    ensure_demo_buyer_verification_records(db, demo_emails={
        "reviewed@cropretain.demo", "realdocs@cropretain.demo", "nodocs@cropretain.demo"})
    db.expire_all()
    for rec, expected_by in ((rec_reviewed, "admin@cropretain.test"), (rec_real, None), (rec_none, None)):
        fresh = db.query(type(rec)).filter_by(id=rec.id).one()
        assert fresh.reviewed_by == expected_by
        assert display_info(fresh)["status"] == "PLATFORM_VERIFIED"


def test_non_demo_buyer_is_never_touched(db):
    from app.seed_data import ensure_demo_buyer_verification_records

    real = _buyer(db, "real.buyer@example.test")
    rec = _verification(db, real, document_urls=["demo://odd.pdf"])
    ensure_demo_buyer_verification_records(db, demo_emails={"someone.else@cropretain.demo"})
    db.expire_all()
    assert db.query(type(rec)).filter_by(id=rec.id).one().reviewed_by is None
