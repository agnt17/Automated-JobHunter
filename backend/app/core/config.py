from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AutoSubmitConfig(BaseModel):
    """Per-ATS auto-submit flags (off by default per Section 2 rule 2)."""

    greenhouse: bool = False
    lever: bool = False
    ashby: bool = False


class CapsConfig(BaseModel):
    """Daily rate limits and domain cooldowns (Section 2 rule 6)."""

    applications_per_day: int = 15
    emails_per_day: int = 20
    email_domain_cooldown_days: int = 14


class ProfileConfig(BaseModel):
    """Applicant profile and filtering preferences loaded from profile.yaml."""

    full_name: str = "Your Name"
    email: str = "you@example.com"
    phone: str = ""
    links: dict[str, str] = Field(default_factory=dict)
    target_titles: list[str] = Field(default_factory=list)
    exclude_title_words: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    experience_years: int = 0
    max_required_years: int = 3
    min_fit_score: int = 70
    work_authorization: str = ""
    notice_period: str = ""
    expected_ctc: str | int | None = None
    auto_submit: AutoSubmitConfig = Field(default_factory=AutoSubmitConfig)
    caps: CapsConfig = Field(default_factory=CapsConfig)


class AppSettings(BaseSettings):
    """Environment-backed application settings combined with profile.yaml."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+psycopg://jobpilot:jobpilot@db:5432/jobpilot"
    anthropic_api_key: str = ""
    model_scorer: str = "claude-haiku-5-5"
    model_writer: str = "claude-sonnet-5-5"
    dry_run: bool = True
    kill_switch: bool = False
    gmail_client_id: str = ""
    gmail_client_secret: str = ""
    encryption_key: str = ""
    contact_provider: str = "hunter"
    contact_provider_key: str = ""
    log_level: str = "INFO"
    profile_path: Path = Path("config/profile.yaml")
    profile: ProfileConfig = Field(default_factory=ProfileConfig)

    @model_validator(mode="after")
    def load_profile_yaml(self) -> AppSettings:
        """Load profile.yaml from profile_path when it exists."""
        resolved = self._resolve_profile_path(self.profile_path)
        if resolved is not None and resolved.exists():
            raw: dict[str, Any] = yaml.safe_load(resolved.read_text(encoding="utf-8")) or {}
            self.profile = ProfileConfig.model_validate(raw)
        return self

    @staticmethod
    def _resolve_profile_path(path: Path) -> Path | None:
        if path.exists():
            return path
        # Support running from backend/ when profile_path defaults to config/profile.yaml
        repo_root_candidate = Path(__file__).resolve().parents[3] / path
        if repo_root_candidate.exists():
            return repo_root_candidate
        return path


@lru_cache
def get_settings() -> AppSettings:
    """Return cached application settings instance."""
    return AppSettings()
