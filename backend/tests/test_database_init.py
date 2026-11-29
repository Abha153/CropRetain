"""
Database-initialization safety.

* Importing app.main must not touch a database (no import-time create_all).
* init_database() registers every model, only ADDS tables, never touches rows.
* Production refuses to start without DATABASE_URL; development falls back to
  SQLite; production never auto-seeds demo data.
* Transient connection errors are retried a bounded number of times; anything
  else (or a persistent failure) is raised, never swallowed.
* /health reports a database failure as 503.
"""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _run_python(code, tmp_path, **env_overrides):
    """Run `code` in a fresh interpreter whose cwd has no .env file, so the
    result depends only on the environment variables given here."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("DATABASE_URL", "APP_ENV")}
    env["PYTHONPATH"] = str(BACKEND_DIR)
    env.update(env_overrides)
    return subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env,
                          capture_output=True, text=True, timeout=120)


def _tables(db_file):
    con = sqlite3.connect(db_file)
    try:
        return {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        con.close()


# --------------------------------------------------------------- init ------

def test_importing_main_does_not_initialize_the_database(tmp_path):
    db_file = tmp_path / "import_only.db"
    result = _run_python("import app.main", tmp_path,
                         DATABASE_URL=f"sqlite:///{db_file}", APP_ENV="development")
    assert result.returncode == 0, result.stderr[-800:]
    assert not db_file.exists() or _tables(db_file) == set()


def test_init_database_registers_models_adds_tables_and_keeps_rows(tmp_path):
    db_file = tmp_path / "init.db"
    con = sqlite3.connect(db_file)
    con.execute("CREATE TABLE keepme (id INTEGER PRIMARY KEY, note TEXT)")
    con.execute("INSERT INTO keepme (note) VALUES ('existing record')")
    con.commit()
    con.close()

    code = "from app.database import init_database; init_database(); init_database()"
    result = _run_python(code, tmp_path, DATABASE_URL=f"sqlite:///{db_file}",
                         APP_ENV="development")
    assert result.returncode == 0, result.stderr[-800:]

    tables = _tables(db_file)
    # Only importable if models were registered inside init_database().
    assert {"farmers", "buyers", "buyer_verifications", "payments", "transactions"} <= tables
    con = sqlite3.connect(db_file)
    try:
        assert con.execute("SELECT note FROM keepme").fetchall() == [("existing record",)]
    finally:
        con.close()


def test_python_dash_m_init_db_creates_tables(tmp_path):
    db_file = tmp_path / "cli.db"
    result = subprocess.run(
        [sys.executable, "-m", "app.init_db"], cwd=tmp_path, capture_output=True, text=True,
        timeout=120,
        env={**{k: v for k, v in os.environ.items() if k != "APP_ENV"},
             "PYTHONPATH": str(BACKEND_DIR), "DATABASE_URL": f"sqlite:///{db_file}"})
    assert result.returncode == 0, result.stderr[-800:]
    assert "buyer_verifications" in _tables(db_file)


# ----------------------------------------------------- database selection ---

def test_production_without_database_url_fails_safely(tmp_path):
    result = _run_python("import app.database", tmp_path, APP_ENV="production")
    assert result.returncode != 0
    assert "DATABASE_URL is required" in result.stderr
    assert not (tmp_path / "cropretain.db").exists()  # no silent SQLite fallback


def test_development_without_database_url_uses_sqlite(tmp_path):
    result = _run_python("from app.database import engine; print(engine.dialect.name)",
                         tmp_path, APP_ENV="development")
    assert result.returncode == 0, result.stderr[-800:]
    assert result.stdout.strip().endswith("sqlite")


# ------------------------------------------------------------- retries -----

@pytest.fixture()
def database_module(monkeypatch):
    from app import database
    monkeypatch.setattr(database, "_is_sqlite", False)        # exercise the Postgres path
    monkeypatch.setattr(database, "run_lightweight_migrations", lambda: None)
    monkeypatch.setattr(database, "engine", SimpleNamespace(dispose=lambda *a, **k: None))
    return database


def _flaky_create_all(monkeypatch, database, failures, error):
    calls = {"n": 0}

    def create_all(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] <= failures:
            raise error
        return None

    monkeypatch.setattr(database.Base.metadata, "create_all", create_all)
    return calls


def test_transient_connection_error_is_retried_with_backoff(monkeypatch, database_module):
    err = OperationalError("SELECT 1", {}, Exception("SSL connection has been closed unexpectedly"))
    calls = _flaky_create_all(monkeypatch, database_module, failures=2, error=err)
    delays = []
    database_module.init_database(sleep=delays.append)
    assert calls["n"] == 3
    assert delays == [1.0, 2.0]


def test_persistent_failure_is_raised_after_bounded_attempts(monkeypatch, database_module):
    err = OperationalError("SELECT 1", {}, Exception("connection refused"))
    calls = _flaky_create_all(monkeypatch, database_module, failures=99, error=err)
    with pytest.raises(OperationalError):
        database_module.init_database(sleep=lambda s: None)
    assert calls["n"] == database_module.INIT_MAX_ATTEMPTS


def test_non_transient_error_is_not_retried(monkeypatch, database_module):
    err = ProgrammingError("CREATE TABLE", {}, Exception("syntax error"))
    calls = _flaky_create_all(monkeypatch, database_module, failures=99, error=err)
    with pytest.raises(ProgrammingError):
        database_module.init_database(sleep=lambda s: None)
    assert calls["n"] == 1


# ------------------------------------------------------- startup / health ---

def test_production_startup_does_not_seed_demo_data(monkeypatch):
    import app.main as main
    calls = []
    monkeypatch.setattr(main.settings, "app_env", "production")
    monkeypatch.setattr(main, "init_database", lambda: calls.append("init"))
    monkeypatch.setattr(main, "seed", lambda: calls.append("seed"))
    monkeypatch.setattr(main, "ensure_demo_buyer_verification_records",
                        lambda *a, **k: calls.append("demo-backfill"))
    monkeypatch.setattr(main, "_backfill_offer_rounds", lambda: calls.append("offer-rounds"))
    main.on_startup()
    assert calls == ["init", "offer-rounds"]


def test_development_startup_seeds_after_schema(monkeypatch):
    import app.main as main
    calls = []
    monkeypatch.setattr(main.settings, "app_env", "development")
    monkeypatch.setattr(main, "init_database", lambda: calls.append("init"))
    monkeypatch.setattr(main, "seed", lambda: calls.append("seed"))
    monkeypatch.setattr(main, "ensure_demo_buyer_verification_records",
                        lambda *a, **k: calls.append("demo-backfill"))
    monkeypatch.setattr(main, "_backfill_offer_rounds", lambda: calls.append("offer-rounds"))
    main.on_startup()
    assert calls == ["init", "seed", "demo-backfill", "offer-rounds"]


def test_health_reports_database_failure_as_503(monkeypatch):
    import app.main as main
    from fastapi.testclient import TestClient

    class DeadEngine:
        def connect(self):
            raise OperationalError("SELECT 1", {}, Exception("SSL connection has been closed unexpectedly"))

    monkeypatch.setattr(main, "engine", DeadEngine())
    response = TestClient(main.app).get("/health")
    assert response.status_code == 503
    assert '"db_ok":false' in response.text.replace(" ", "")


def test_health_ok_when_database_reachable(monkeypatch):
    import app.main as main
    from fastapi.testclient import TestClient

    live = create_engine("sqlite://", connect_args={"check_same_thread": False},
                         poolclass=StaticPool)
    monkeypatch.setattr(main, "engine", live)
    response = TestClient(main.app).get("/health")
    assert response.status_code == 200
    assert response.json()["db_ok"] is True
