"""Tạo dữ liệu dev tối thiểu: tenant mặc định và 4 tài khoản dùng thử (mỗi vai trò một).

Chạy sau `alembic upgrade head`:  PYTHONPATH=src python -m backend.db.seed
Chạy lại nhiều lần không sao — tài khoản đã có thì giữ nguyên.
Mật khẩu ở đây công khai (hiện trên trang đăng nhập), chỉ dùng cho môi trường dev/demo.
"""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.base import get_sessionmaker
from backend.db.models import ServiceRate, Tenant, User
from backend.services.auth import hash_password

# Standard paid API rates, verified 2026-10-13. Historical usage keeps its own rates.
# Sources: developers.openai.com/api/docs/pricing, ai.google.dev/gemini-api/docs/pricing,
# elevenlabs.io/pricing/api. GPT-6 defaults assume short context and Standard processing.
DEFAULT_SERVICE_RATES = [
    (service, provider, model, unit, Decimal(price))
    for service in ("customer", "grader", "fact_check", "scenario")
    for provider, model, prices in (
        ("openai", "gpt-4.1-mini", ("0.00000040", "0.00000010", "0.00000160")),
        ("openai", "gpt-4.1", ("0.00000200", "0.00000050", "0.00000800")),
        ("openai", "gpt-5.6-terra", ("0.00000200", "0.00000020", "0.00001200")),
        ("openai", "gpt-6-luna", ("0.00000010", "0.00000001", "0.00000050")),
        ("gemini", "gemini-2.5-flash", ("0.00000030", "0.00000003", "0.00000250")),
        ("gemini", "gemini-3.5-flash-lite", ("0.00000030", "0.00000003", "0.00000250")),
    )
    for unit, price in zip(("input_tokens", "cached_tokens", "output_tokens"), prices)
] + [
    (service, "openai", model, "cache_write_tokens", Decimal(price))
    for service in ("customer", "grader", "fact_check", "scenario")
    for model, price in (("gpt-5.6-terra", "0.00000250"), ("gpt-6-luna", "0.000000125"))
] + [
    ("embedding", "openai", "text-embedding-3-small", "input_tokens", Decimal("0.00000002")),
    ("stt", "elevenlabs", "scribe_v2", "seconds", Decimal("0.000061111111")),
    ("tts", "openai", "tts-1", "characters", Decimal("0.000015")),
    ("tts", "gemini", "gemini-2.5-flash-preview-tts", "input_tokens", Decimal("0.00000050")),
    ("tts", "gemini", "gemini-2.5-flash-preview-tts", "output_tokens", Decimal("0.000010")),
]


def seed_service_rates(db: Session) -> int:
    inserted = 0
    for service, provider, model, unit, price in DEFAULT_SERVICE_RATES:
        exists = db.scalar(select(ServiceRate).where(
            ServiceRate.service == service,
            ServiceRate.provider == provider,
            ServiceRate.model == model,
            ServiceRate.unit == unit,
        ))
        if not exists:
            db.add(ServiceRate(
                id=uuid4(),
                service=service,
                provider=provider,
                model=model,
                unit=unit,
                usd_per_unit=price,
            ))
            inserted += 1
    if inserted:
        db.commit()
    return inserted

DEMO_USERS = [
    ("trainee@dealmind.vn", "Trainee@123", "trainee", "Nguyễn Văn Minh"),
    ("lead@dealmind.vn", "Lead@123", "lead", "Trần Thị Lan"),
    ("quantri@dealmind.vn", "Quantri@123", "company_admin", "Lê Hoàng Nam"),
    # Quản trị hệ thống: quản lý mọi công ty, không vào dữ liệu nội bộ. `tenant_id` chỉ để
    # thoả khoá ngoại; tài khoản này không được tính hay hiện trong công ty nào.
    ("admin@dealmind.vn", "Admin@123", "admin", "Phạm Quốc Tuấn"),
]


def seed_base(db: Session, tenant_id: str) -> None:
    if db.get(Tenant, tenant_id) is None:
        # `id` giữ mã kỹ thuật (vd. "DEMO") cho tương thích ngược; `name` là tên hiển thị
        # — tách riêng để sidebar không in thẳng mã kỹ thuật cho người dùng cuối.
        db.add(Tenant(id=tenant_id, name="Công ty minh họa DealMind"))
        print(f"tạo tenant {tenant_id}")
    for email, password, role, name in DEMO_USERS:
        if db.scalar(select(User).where(User.email == email)):
            print(f"giữ nguyên {email}")
            continue
        db.add(User(tenant_id=tenant_id, email=email, full_name=name, role=role,
                    password_hash=hash_password(password)))
        print(f"tạo {role:<13} {email}")
    rates_added = seed_service_rates(db)
    if rates_added:
        print(f"tạo {rates_added} đơn giá dịch vụ AI")
    db.commit()


def main() -> None:
    with get_sessionmaker()() as db:
        seed_base(db, get_settings().auth_default_tenant)


if __name__ == "__main__":
    main()
