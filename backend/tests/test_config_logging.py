from __future__ import annotations

import json
import logging
from pathlib import Path

from app.core.config import AppSettings


def test_settings_loads_profile_yaml_and_safe_defaults(tmp_path: Path, monkeypatch) -> None:
    profile_file = tmp_path / "profile.yaml"
    profile_file.write_text(
        """
full_name: Test Candidate
email: test@example.com
experience_years: 2
max_required_years: 3
min_fit_score: 75
auto_submit:
  greenhouse: false
  lever: false
  ashby: false
caps:
  applications_per_day: 15
  emails_per_day: 20
  email_domain_cooldown_days: 14
""".strip(),
        encoding="utf-8",
    )

    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("KILL_SWITCH", raising=False)
    settings = AppSettings(_env_file=None, profile_path=profile_file)

    assert settings.dry_run is True
    assert settings.kill_switch is False
    assert settings.profile.full_name == "Test Candidate"
    assert settings.profile.min_fit_score == 75
    assert settings.profile.auto_submit.greenhouse is False
    assert settings.profile.auto_submit.lever is False
    assert settings.profile.auto_submit.ashby is False
    assert settings.profile.caps.applications_per_day == 15
    assert settings.profile.caps.emails_per_day == 20
    assert settings.profile.caps.email_domain_cooldown_days == 14


def test_json_logging_outputs_valid_json(capsys) -> None:
    from app.core.logging import configure_logging

    configure_logging("INFO")
    logger = logging.getLogger("test.json")
    logger.info("hello world", extra={"dry_run": True})

    captured = capsys.readouterr()
    record = json.loads(captured.out.strip().splitlines()[-1])
    assert record["level"] == "INFO"
    assert record["logger"] == "test.json"
    assert record["message"] == "hello world"
    assert record["dry_run"] is True
    assert "timestamp" in record
