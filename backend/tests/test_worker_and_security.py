from __future__ import annotations

from cryptography.fernet import Fernet

from app.core.security import decrypt_secret, encrypt_secret
from app.worker.main import create_scheduler, heartbeat


def test_secret_round_trip() -> None:
    key = Fernet.generate_key().decode("utf-8")
    encrypted = encrypt_secret("refresh-token-value", key)
    assert encrypted != b"refresh-token-value"
    assert decrypt_secret(encrypted, key) == "refresh-token-value"


def test_worker_scheduler_has_heartbeat_job(monkeypatch) -> None:
    monkeypatch.setattr("app.worker.main.check_db_connection", lambda: True)
    heartbeat()

    scheduler = create_scheduler()
    job_ids = {job.id for job in scheduler.get_jobs()}
    assert "worker_heartbeat" in job_ids
