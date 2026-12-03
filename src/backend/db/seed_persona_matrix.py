"""Đưa 36 tổ hợp của xưởng vào catalog DB, dùng chung cho hai phòng sale.

PYTHONPATH=src python -m backend.db.seed_persona_matrix --tenant DEMO
Chạy lại giữ nguyên persona đã chỉnh sửa/vô hiệu hóa và các persona có sẵn.
"""

import argparse
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.base import get_sessionmaker
from backend.db.models import CustomerPersona, User
from backend.models.schemas import PersonaCreate
from backend.services import admin
from scenario.personas import (
    BACKGROUNDS,
    BEHAVIOR_STYLES,
    BUYING_INTENTS,
    OBJECTIONS,
    PRIMARY_OBJECTIONS,
    generate_random_persona,
    matrix_combinations,
)


def seed_persona_matrix(db: Session, actor: User) -> int:
    if actor.role != "company_admin" or not actor.is_active:
        raise admin.InvalidInputError("Cần tài khoản quản trị công ty (company_admin) đang hoạt động để thêm ma trận khách")

    created = 0
    for style, intent, objection in matrix_combinations():
        key = f"dealmind/persona-matrix/v1/{actor.tenant_id}/{style}/{intent}/{objection}"
        persona_id = uuid5(NAMESPACE_URL, key)
        existing = db.get(CustomerPersona, persona_id)
        if existing is not None:
            if existing.tenant_id != actor.tenant_id:
                raise admin.InvalidInputError("Mã chân dung đã thuộc tenant khác")
            continue

        profile = generate_random_persona(
            seed=key, behavior_style=style, buying_intent=intent, primary_objection=objection,
        )
        behavior = BEHAVIOR_STYLES[style]
        buying = BUYING_INTENTS[intent]
        primary = PRIMARY_OBJECTIONS[objection]
        background = BACKGROUNDS[profile.background]
        fields = PersonaCreate(
            name=f"{behavior.ten} · {buying.ten} · {primary.ten}",
            description=f"{profile.ten}. {profile.mo_ta} {profile.cach_noi} {profile.canh_mo_dau}",
            difficulty={"easy": 1, "medium": 2, "hard": 3, "very_hard": 3}[profile.difficulty],
            traits={
                "behavior_style": f"{behavior.ten}: {behavior.cach_noi}",
                "buying_intent": f"{buying.ten}: {buying.bieu_hien}",
                "primary_objection": primary.ten,
                "background": background.mo_ta,
                "xung_ho": f"{profile.xung_ho} – em",
            },
            hidden_goal="Các băn khoăn cần làm rõ: " + "; ".join(OBJECTIONS[o] for o in profile.objections),
        )
        admin.create_persona(db, actor, id=persona_id, **fields.model_dump())
        created += 1
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description="Thêm 36 tổ hợp khách vào catalog sale của một tenant")
    parser.add_argument("--tenant", default=get_settings().auth_default_tenant)
    parser.add_argument("--admin-email", default="quantri@dealmind.vn")
    args = parser.parse_args()
    with get_sessionmaker()() as db:
        actor = db.scalar(select(User).where(User.tenant_id == args.tenant, User.email == args.admin_email))
        if actor is None:
            raise SystemExit("Không tìm thấy tài khoản quản trị công ty trong tenant đã chọn")
        print(f"Đã thêm {seed_persona_matrix(db, actor)} chân dung khách vào tenant {args.tenant}.")


if __name__ == "__main__":
    main()
