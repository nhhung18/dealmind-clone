"""Validated inputs for platform operations; money never passes through float."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from backend.models.platform_schemas import Input
from backend.models.schemas import Email, FullName, Name, Password, ProjectCode

Access = Literal["owner", "support", "billing", "viewer"]


class Limits(Input):
    active_users: int | None = Field(default=None, ge=0, le=1000000)
    storage_bytes: int | None = Field(default=None, ge=0, le=10**15)
    sessions_month: int | None = Field(default=None, ge=0, le=10000000)
    voice_seconds_month: int | None = Field(default=None, ge=0, le=10**10)
    tts_characters_month: int | None = Field(default=None, ge=0, le=10**10)
    scenario_runs_month: int | None = Field(default=None, ge=0, le=10000000)
    ingestion_tokens_month: int | None = Field(default=None, ge=0, le=10**12)
    concurrent_jobs: int | None = Field(default=None, ge=0, le=10000)
    budget_usd: Decimal | None = Field(default=None, ge=0, le=1000000, decimal_places=8)


class ProfileUpdate(Input):
    status: Literal["trial", "active", "suspended", "terminated"] | None = None
    contact_name: FullName | None = None
    contact_email: Email | None = None
    contact_phone: str | None = Field(default=None, max_length=40)
    notes: str | None = Field(default=None, max_length=4000)
    starts_on: date | None = None
    ends_on: date | None = None
    plan_code: ProjectCode | None = None
    limits: Limits | None = None
    extra_limits: Limits | None = None
    extra_until: AwareDatetime | None = None
    audio_retention_days: int | None = Field(default=None, ge=1, le=3650)
    data_retention_days: int | None = Field(default=None, ge=1, le=3650)
    reason: str = Field(min_length=3, max_length=1000)


class PlanInput(Input):
    code: ProjectCode
    name: Name
    currency: Literal["VND", "USD"] = "VND"
    price_minor: int = Field(default=0, ge=0, le=10**15)
    limits: Limits = Field(default_factory=Limits)
    is_active: bool = True


class PaymentInput(Input):
    reference: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9._/-]+$")
    amount_minor: int = Field(gt=0, le=10**15)
    currency: Literal["VND", "USD"]
    paid_on: date
    period_start: date
    period_end: date
    note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def dates(self):
        if self.period_end < self.period_start:
            raise ValueError("Kỳ dịch vụ không hợp lệ")
        return self


class RateInput(Input):
    service: Literal["customer", "grader", "fact_check", "embedding", "scenario", "stt", "tts", "avatar"]
    provider: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    model: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9._/:-]+$")
    unit: Literal["input_tokens", "cached_tokens", "cache_write_tokens", "output_tokens", "seconds", "characters", "requests"]
    usd_per_unit: Decimal = Field(ge=0, le=1000000, decimal_places=12)

    @model_validator(mode="after")
    def compatible_unit(self):
        tokens = {"input_tokens", "cached_tokens", "output_tokens"}
        if self.provider == "openai":
            tokens.add("cache_write_tokens")
        units = {
            "customer": tokens, "grader": tokens, "fact_check": tokens, "scenario": tokens,
            "embedding": {"input_tokens"}, "stt": {"seconds"},
            "tts": {"characters", "input_tokens", "output_tokens"}, "avatar": {"seconds", "requests"},
        }[self.service]
        if self.service == "tts" and self.provider in ("openai", "gemini"):
            units = {"characters"} if self.provider == "openai" else {"input_tokens", "output_tokens"}
        if self.unit not in units:
            raise ValueError("Đơn vị giá không khớp dịch vụ và nhà cung cấp")
        return self


class NoticeInput(Input):
    tenant_id: ProjectCode | None = None
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=3, max_length=4000)
    level: Literal["info", "warning", "critical"] = "info"
    starts_at: AwareDatetime
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def dates(self):
        if self.expires_at <= self.starts_at:
            raise ValueError("Hạn thông báo phải sau ngày bắt đầu")
        return self


class OperatorCreate(Input):
    email: Email
    full_name: FullName
    password: Password
    access: Access


class OperatorUpdate(Input):
    is_active: bool | None = None
    access: Access | None = None
    reason: str = Field(min_length=3, max_length=1000)


class Reason(Input):
    reason: str = Field(min_length=3, max_length=1000)


class DeletionRequest(Reason):
    confirmation: str = Field(min_length=1, max_length=120)
    grace_days: int = Field(default=7, ge=7, le=90)


class BackupReport(Input):
    backup_at: AwareDatetime
    status: Literal["success", "error"]
    restore_checked_at: AwareDatetime | None = None
    note: str = Field(min_length=3, max_length=1000)
