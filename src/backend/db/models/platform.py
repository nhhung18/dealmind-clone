"""Platform metadata and operations; no customer documents or conversations."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base, uuid_pk


class ServicePlan(Base):
    __tablename__ = "service_plans"
    __table_args__ = (CheckConstraint("price_minor >= 0", name="price"),)

    code: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    currency: Mapped[str] = mapped_column(server_default="VND")
    price_minor: Mapped[int] = mapped_column(BigInteger, server_default="0")
    limits: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class CompanyProfile(Base):
    __tablename__ = "company_profiles"
    __table_args__ = (
        CheckConstraint("status IN ('trial', 'active', 'suspended', 'terminated')", name="status"),
        CheckConstraint("ends_on IS NULL OR starts_on IS NULL OR ends_on >= starts_on", name="dates"),
        CheckConstraint("audio_retention_days IS NULL OR audio_retention_days >= 1", name="audio_retention"),
        CheckConstraint("data_retention_days IS NULL OR data_retention_days >= 1", name="data_retention"),
        CheckConstraint("deletion_due_at IS NULL OR deletion_requested_at IS NOT NULL", name="deletion"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    status: Mapped[str] = mapped_column(server_default="active")
    contact_name: Mapped[str | None]
    contact_email: Mapped[str | None]
    contact_phone: Mapped[str | None]
    notes: Mapped[str | None]
    status_reason: Mapped[str | None]
    starts_on: Mapped[date | None]
    ends_on: Mapped[date | None]
    plan_code: Mapped[str | None] = mapped_column(ForeignKey("service_plans.code"))
    limits: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    extra_limits: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    extra_until: Mapped[datetime | None]
    audio_retention_days: Mapped[int | None] = mapped_column(Integer().evaluates_none(), server_default="30")
    data_retention_days: Mapped[int | None] = mapped_column(Integer().evaluates_none(), server_default="365")
    deletion_requested_at: Mapped[datetime | None]
    deletion_due_at: Mapped[datetime | None]
    deleted_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class TenantSubscription(Base):
    __tablename__ = "tenant_subscriptions"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "created_by"], ["users.tenant_id", "users.id"]),
        CheckConstraint("price_minor > 0", name="price"),
    )

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), primary_key=True)
    customer_id: Mapped[str] = mapped_column(unique=True)
    subscription_id: Mapped[str | None] = mapped_column(unique=True)
    plan_code: Mapped[str | None] = mapped_column(ForeignKey("service_plans.code"))
    status: Mapped[str] = mapped_column(server_default="pending")
    price_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str]
    paid_until: Mapped[datetime | None]
    cancel_at_period_end: Mapped[bool] = mapped_column(server_default=text("false"))
    checkout_id: Mapped[str | None] = mapped_column(unique=True)
    checkout_url: Mapped[str | None]
    checkout_expires_at: Mapped[datetime | None]
    checkout_plan_code: Mapped[str | None] = mapped_column(ForeignKey("service_plans.code"))
    upgrade: Mapped[dict | None] = mapped_column(JSONB)
    created_by: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PlatformAudit(Base):
    __tablename__ = "platform_audit"
    __table_args__ = (Index("platform_audit_recent_idx", "created_at"),)

    id: Mapped[UUID] = uuid_pk()
    operator_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("tenants.id"))
    action: Mapped[str]
    target_id: Mapped[str]
    reason: Mapped[str | None]
    changes: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class UsageEvent(Base):
    __tablename__ = "usage_events"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'success', 'error')", name="status"),
        CheckConstraint("cost_usd IS NULL OR cost_usd >= 0", name="cost"),
        CheckConstraint("reserved_usd IS NULL OR reserved_usd >= 0", name="reserved"),
        Index("usage_events_tenant_date_idx", "tenant_id", "created_at"),
        Index("usage_events_request_idx", "request_id"),
        Index("usage_events_client_ip_idx", "client_ip", "created_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    request_id: Mapped[UUID | None]
    actor_id: Mapped[UUID | None]
    session_id: Mapped[int | None] = mapped_column(BigInteger)
    job_id: Mapped[UUID | None]
    client_ip: Mapped[str | None]
    service: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    units: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    rates: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    status: Mapped[str] = mapped_column(server_default="running")
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    reserved_usd: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    latency_ms: Mapped[int | None]
    error_code: Mapped[str | None]
    expires_at: Mapped[datetime]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class ServiceRate(Base):
    __tablename__ = "service_rates"
    __table_args__ = (CheckConstraint("usd_per_unit >= 0", name="price"),)

    id: Mapped[UUID] = uuid_pk()
    service: Mapped[str]
    provider: Mapped[str]
    model: Mapped[str]
    unit: Mapped[str]
    usd_per_unit: Mapped[Decimal] = mapped_column(Numeric(20, 12))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PlatformNotice(Base):
    __tablename__ = "platform_notices"
    __table_args__ = (
        CheckConstraint("level IN ('info', 'warning', 'critical')", name="level"),
        CheckConstraint("expires_at > starts_at", name="dates"),
    )

    id: Mapped[UUID] = uuid_pk()
    tenant_id: Mapped[str | None] = mapped_column(ForeignKey("tenants.id"))
    title: Mapped[str]
    body: Mapped[str]
    level: Mapped[str] = mapped_column(server_default="info")
    starts_at: Mapped[datetime]
    expires_at: Mapped[datetime]
    cancelled_at: Mapped[datetime | None]
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PlatformPayment(Base):
    __tablename__ = "platform_payments"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="amount"),
        CheckConstraint("source IN ('manual', 'stripe_live', 'stripe_test', 'stripe_unknown')", name="source"),
        CheckConstraint("period_end >= period_start", name="period"),
        CheckConstraint("refunded_minor >= 0 AND refunded_minor <= amount_minor", name="refund_amount"),
        Index("platform_payments_reference_idx", "tenant_id", "reference", unique=True),
        Index("platform_payments_paid_on_idx", "paid_on", "created_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    reference: Mapped[str]
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    refunded_minor: Mapped[int] = mapped_column(BigInteger, server_default="0")
    provider_details: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    adjustments: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    currency: Mapped[str]
    paid_on: Mapped[date]
    period_start: Mapped[date]
    period_end: Mapped[date]
    note: Mapped[str | None]
    source: Mapped[str] = mapped_column(server_default="stripe_unknown")
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class UserSecurity(Base):
    __tablename__ = "user_security"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
        CheckConstraint("platform_access IN ('owner', 'support', 'billing', 'viewer')", name="platform_access"),
    )

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[str]
    platform_access: Mapped[str] = mapped_column(server_default="owner")
    mfa_secret: Mapped[str | None]
    pending_secret: Mapped[str | None]
    pending_expires_at: Mapped[datetime | None]
    last_counter: Mapped[int | None] = mapped_column(BigInteger)
    recovery_hashes: Mapped[list] = mapped_column(JSONB, server_default=text("'[]'"))
    must_change_password: Mapped[bool] = mapped_column(server_default=text("false"))


class LoginThrottle(Base):
    __tablename__ = "login_throttles"

    key: Mapped[str] = mapped_column(primary_key=True)
    failures: Mapped[int] = mapped_column(server_default="0")
    window_started_at: Mapped[datetime]
    locked_until: Mapped[datetime | None]


class ActivationToken(Base):
    __tablename__ = "activation_tokens"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),
    )

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    tenant_id: Mapped[str]
    user_id: Mapped[UUID]
    expires_at: Mapped[datetime]
    consumed_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class NoticeRead(Base):
    __tablename__ = "notice_reads"
    __table_args__ = (ForeignKeyConstraint(["tenant_id", "user_id"], ["users.tenant_id", "users.id"], ondelete="CASCADE"),)
    notice_id: Mapped[UUID] = mapped_column(ForeignKey("platform_notices.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    tenant_id: Mapped[str]
    read_at: Mapped[datetime] = mapped_column(server_default=func.now())


class PlatformJob(Base):
    __tablename__ = "platform_jobs"
    __table_args__ = (
        CheckConstraint("kind IN ('scoring', 'index', 'scenario')", name="kind"),
        CheckConstraint("status IN ('queued', 'running', 'succeeded', 'failed')", name="status"),
        Index("platform_jobs_active_idx", "tenant_id", "kind", "target_id", unique=True,
              postgresql_where=text("status IN ('queued', 'running')")),
    )
    id: Mapped[UUID] = uuid_pk()
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    kind: Mapped[str]
    target_id: Mapped[str]
    project_id: Mapped[str | None]
    actor_id: Mapped[UUID | None]
    request_id: Mapped[UUID | None]
    status: Mapped[str] = mapped_column(server_default="queued")
    attempt: Mapped[int] = mapped_column(server_default="1")
    payload: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'"))
    result: Mapped[dict | None] = mapped_column(JSONB)
    error_code: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    lease_until: Mapped[datetime | None]


class ServiceHealth(Base):
    __tablename__ = "service_health"
    id: Mapped[UUID] = uuid_pk()
    service: Mapped[str]
    status: Mapped[str]
    latency_ms: Mapped[int | None]
    error_code: Mapped[str | None]
    checked_at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)


class AvatarSession(Base):
    __tablename__ = "avatar_sessions"
    __table_args__ = (
        ForeignKeyConstraint(["tenant_id", "session_id"], ["practice_sessions.tenant_id", "practice_sessions.id"], ondelete="CASCADE"),
        CheckConstraint("status IN ('issued', 'connected', 'ended')", name="status"),
        CheckConstraint("observed_seconds >= 0", name="duration"),
    )
    id: Mapped[UUID] = uuid_pk()
    tenant_id: Mapped[str]
    session_id: Mapped[int] = mapped_column(BigInteger)
    user_id: Mapped[UUID]
    provider: Mapped[str] = mapped_column(server_default="dh_live")
    usage_event_id: Mapped[UUID | None] = mapped_column(ForeignKey("usage_events.id"))
    status: Mapped[str] = mapped_column(server_default="issued")
    provider_session_id: Mapped[str | None]
    observed_seconds: Mapped[int] = mapped_column(server_default="0")
    started_at: Mapped[datetime | None]
    last_seen_at: Mapped[datetime | None]
    ended_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
