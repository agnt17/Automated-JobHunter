from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampUUIDMixin

JSONVariant = JSONB().with_variant(JSON(), "sqlite")
StringArrayVariant = ARRAY(Text()).with_variant(JSON(), "sqlite")


class ATSType(str, enum.Enum):
    """Supported ATS sources (Section 2 rule 1 & Section 7)."""

    greenhouse = "greenhouse"
    lever = "lever"
    ashby = "ashby"
    smartrecruiters = "smartrecruiters"
    workable = "workable"
    workday = "workday"
    custom = "custom"


class JobStatus(str, enum.Enum):
    """Job status lifecycle from Section 6."""

    discovered = "discovered"
    filtered_out = "filtered_out"
    shortlisted = "shortlisted"
    drafted = "drafted"
    approved = "approved"
    applying = "applying"
    applied = "applied"
    needs_input = "needs_input"
    apply_failed = "apply_failed"
    emailed = "emailed"
    replied = "replied"
    interview = "interview"
    offer = "offer"
    rejected = "rejected"
    archived = "archived"


class ApplicationStatus(str, enum.Enum):
    """Application submission state."""

    pending = "pending"
    applying = "applying"
    applied = "applied"
    needs_input = "needs_input"
    apply_failed = "apply_failed"


class ContactSource(str, enum.Enum):
    """Allowed contact discovery sources (Section 2 rule 5)."""

    job_post = "job_post"
    public_page = "public_page"
    provider = "provider"


class EmailKind(str, enum.Enum):
    """Outreach email kind."""

    initial = "initial"
    followup = "followup"


class EmailStatus(str, enum.Enum):
    """Outreach email lifecycle state."""

    drafted = "drafted"
    approved = "approved"
    sent = "sent"
    bounced = "bounced"


class EmailEventType(str, enum.Enum):
    """Incoming email thread event type."""

    reply = "reply"
    bounce = "bounce"
    auto_reply = "auto_reply"


class ReplyClassification(str, enum.Enum):
    """Reply classification categories from Section 6 and Phase 4."""

    interview_request = "interview_request"
    info_request = "info_request"
    rejection = "rejection"
    auto_reply = "auto_reply"
    other = "other"


class Company(TimestampUUIDMixin, Base):
    __tablename__ = "companies"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    ats: Mapped[ATSType] = mapped_column(Enum(ATSType, name="ats_type"), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(255), nullable=True)
    careers_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_crawled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    jobs: Mapped[list[Job]] = relationship(back_populates="company", cascade="all, delete-orphan")
    contacts: Mapped[list[Contact]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )
    crawl_runs: Mapped[list[CrawlRun]] = relationship(
        back_populates="company", cascade="all, delete-orphan"
    )


class Job(TimestampUUIDMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("company_id", "external_id", name="uq_jobs_company_external"),)

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remote: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    apply_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    description_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    min_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status"), default=JobStatus.discovered, nullable=False
    )
    filter_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    company: Mapped[Company] = relationship(back_populates="jobs")
    scores: Mapped[list[JobScore]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    artifact: Mapped[Artifact | None] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    application: Mapped[Application | None] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    emails: Mapped[list[Email]] = relationship(back_populates="job", cascade="all, delete-orphan")


class JobScore(TimestampUUIDMixin, Base):
    __tablename__ = "job_scores"
    __table_args__ = (
        CheckConstraint("fit_score >= 0 AND fit_score <= 100", name="ck_job_scores_fit_range"),
        UniqueConstraint("job_id", "content_hash", name="uq_job_scores_job_content_hash"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    fit_score: Mapped[int] = mapped_column(Integer, nullable=False)
    reasons: Mapped[str] = mapped_column(Text, nullable=False)
    missing_skills: Mapped[list[str]] = mapped_column(
        StringArrayVariant, default=list, nullable=False
    )
    red_flags: Mapped[list[str]] = mapped_column(StringArrayVariant, default=list, nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    job: Mapped[Job] = relationship(back_populates="scores")


class Artifact(TimestampUUIDMixin, Base):
    __tablename__ = "artifacts"

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    tailored_resume_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False)
    resume_pdf_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    cover_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_subject: Mapped[str | None] = mapped_column(String(500), nullable=True)
    email_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped[Job] = relationship(back_populates="artifact")


class Application(TimestampUUIDMixin, Base):
    __tablename__ = "applications"

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(ApplicationStatus, name="application_status"),
        default=ApplicationStatus.pending,
        nullable=False,
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    screenshot_paths: Mapped[list[str]] = mapped_column(
        StringArrayVariant, default=list, nullable=False
    )
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    dry_run: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    job: Mapped[Job] = relationship(back_populates="application")


class Contact(TimestampUUIDMixin, Base):
    __tablename__ = "contacts"

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    source: Mapped[ContactSource] = mapped_column(
        Enum(ContactSource, name="contact_source"), nullable=False
    )
    verification_status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)

    company: Mapped[Company] = relationship(back_populates="contacts")
    emails: Mapped[list[Email]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )


class Email(TimestampUUIDMixin, Base):
    __tablename__ = "emails"
    __table_args__ = (UniqueConstraint("job_id", "kind", name="uq_emails_job_kind"),)

    job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contacts.id", ondelete="CASCADE"), nullable=False
    )
    gmail_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gmail_thread_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    kind: Mapped[EmailKind] = mapped_column(
        Enum(EmailKind, name="email_kind"), default=EmailKind.initial, nullable=False
    )
    status: Mapped[EmailStatus] = mapped_column(
        Enum(EmailStatus, name="email_status"), default=EmailStatus.drafted, nullable=False
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped[Job] = relationship(back_populates="emails")
    contact: Mapped[Contact] = relationship(back_populates="emails")
    events: Mapped[list[EmailEvent]] = relationship(
        back_populates="email", cascade="all, delete-orphan"
    )


class EmailEvent(TimestampUUIDMixin, Base):
    __tablename__ = "email_events"

    email_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[EmailEventType] = mapped_column(
        Enum(EmailEventType, name="email_event_type"), nullable=False
    )
    classification: Mapped[ReplyClassification] = mapped_column(
        Enum(ReplyClassification, name="reply_classification"), nullable=False
    )
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    email: Mapped[Email] = relationship(back_populates="events")


class CrawlRun(TimestampUUIDMixin, Base):
    __tablename__ = "crawl_runs"

    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    jobs_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_new: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    company: Mapped[Company] = relationship(back_populates="crawl_runs")


class Settings(TimestampUUIDMixin, Base):
    __tablename__ = "settings"

    singleton_key: Mapped[str] = mapped_column(
        String(32), unique=True, default="default", nullable=False
    )
    kill_switch: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auto_submit: Mapped[dict[str, bool]] = mapped_column(
        JSONVariant,
        default=lambda: {"greenhouse": False, "lever": False, "ashby": False},
        nullable=False,
    )
    caps: Mapped[dict[str, int]] = mapped_column(
        JSONVariant,
        default=lambda: {
            "applications_per_day": 15,
            "emails_per_day": 20,
            "email_domain_cooldown_days": 14,
        },
        nullable=False,
    )
