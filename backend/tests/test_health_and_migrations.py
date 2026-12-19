from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.core.config import AppSettings, get_settings
from app.db.session import get_db
from app.main import create_app


def _alembic_config(db_url: str) -> Config:
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "app" / "db" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_upgrade_head_creates_all_section6_tables(tmp_path: Path) -> None:
    db_path = tmp_path / "test_schema.db"
    db_url = f"sqlite:///{db_path}"
    cfg = _alembic_config(db_url)

    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected_tables = {
        "companies",
        "jobs",
        "job_scores",
        "artifacts",
        "applications",
        "contacts",
        "emails",
        "email_events",
        "crawl_runs",
        "settings",
    }
    assert expected_tables.issubset(tables)

    for table_name in expected_tables:
        columns = {col["name"] for col in inspector.get_columns(table_name)}
        assert {"id", "created_at", "updated_at"}.issubset(columns), table_name

    job_uniques = {
        tuple(sorted(uc["column_names"])) for uc in inspector.get_unique_constraints("jobs")
    }
    assert ("company_id", "external_id") in job_uniques

    app_uniques = {
        tuple(sorted(uc["column_names"]))
        for uc in inspector.get_unique_constraints("applications")
    }
    assert ("job_id",) in app_uniques

    email_uniques = {
        tuple(sorted(uc["column_names"])) for uc in inspector.get_unique_constraints("emails")
    }
    assert ("job_id", "kind") in email_uniques

    command.downgrade(cfg, "base")
    inspector = inspect(engine)
    remaining = set(inspector.get_table_names()) - {"alembic_version"}
    assert remaining == set()


def test_health_endpoint_ok_with_migrated_db(tmp_path: Path) -> None:
    db_path = tmp_path / "test_health.db"
    db_url = f"sqlite:///{db_path}"
    command.upgrade(_alembic_config(db_url), "head")

    from sqlalchemy.orm import sessionmaker

    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = create_app()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: AppSettings(
        _env_file=None,
        database_url=db_url,
    )

    with TestClient(app) as client:
        resp = client.get("/health")

    assert resp.status_code == 200
    payload = resp.json()
    assert payload == {
        "status": "ok",
        "database": "ok",
        "dry_run": True,
        "kill_switch": False,
    }


def test_health_endpoint_returns_503_when_db_unavailable() -> None:
    app = create_app()

    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("db down")

    def override_get_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: AppSettings(_env_file=None)

    with TestClient(app) as client:
        resp = client.get("/health")

    assert resp.status_code == 503
    payload = resp.json()
    assert payload["status"] == "error"
    assert payload["database"] == "error"
