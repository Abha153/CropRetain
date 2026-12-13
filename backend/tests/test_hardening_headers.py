import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient

from app import schemas
from app.config import Settings
from app.main import app


@pytest.mark.parametrize("password", ["short7!", "x" * 73])
def test_registration_password_policy(password):
    with pytest.raises(ValidationError):
        schemas.FarmerRegister(name="a", email="a@example.com", password=password, location="x")


def test_security_headers():
    r = TestClient(app).get("/auth/me")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cache-Control"] == "no-store"


def test_wildcard_cors_origin_is_ignored():
    assert Settings(cors_origins="*,https://a.example").cors_origin_list == ["https://a.example"]
