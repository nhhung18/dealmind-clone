"""Tài khoản test cho người dùng thử ở demo showcase (sale tập sự và lead) trong công ty demo, token AI giới hạn theo IP.

Chạy sau `demo_seed` (cần công ty demo, nhóm và dự án có sẵn để luyện):
    PYTHONPATH=src python -m backend.db.seed_showcase --count 20
    PYTHONPATH=src python -m backend.db.seed_showcase --count 10 --leads 5 --password 'Showcase@2026'
    PYTHONPATH=src python -m backend.db.seed_showcase --mark trainee@dealmind.vn lead@dealmind.vn

Không có `--password`: mỗi tài khoản mới có mật khẩu ngẫu nhiên, chỉ in ra một lần. Chạy lại: tài khoản đã có giữ
nguyên mật khẩu (thêm `--reset-passwords` để cấp lại). Mỗi lead test quản lý một «Nhóm dùng thử NN» có mọi dự án
demo; sale test chia đều vào các nhóm đó (không có lead thì vào `--team`). Hạn mức token mỗi IP lấy từ
SHOWCASE_IP_DAILY_TOKENS.
"""

import argparse
import secrets

from sqlalchemy import select

from backend.config import get_settings
from backend.db.base import get_sessionmaker
from backend.db.demo_seed import ADMIN_EMAIL
from backend.db.models import Project, Team, TeamProject, User
from backend.services import admin, users
from backend.services.auth import AuthError, hash_password

TEAM = "Nhóm Sunrise"


def _account(db, actor, email: str, name: str, role: str, *, reset: bool, password: str | None):
    """Tạo/giữ một tài khoản test; trả về (user, mật khẩu mới | None nếu giữ nguyên)."""
    user, new_password = db.scalar(select(User).where(User.email == email)), None
    if user is None:
        new_password = password or f"Test@{secrets.token_hex(3)}"
        try:
            user = users.create_user(db, actor, email=email, full_name=name, role=role, password=new_password)
        except AuthError as exc:
            raise SystemExit(f"Dừng ở {email}: {exc}") from exc
    elif reset:
        new_password = password or f"Test@{secrets.token_hex(3)}"
        user.password_hash = hash_password(new_password)
    user.is_test_account = True
    db.commit()
    return user, new_password


def _lead_team(db, actor, lead: User, name: str) -> Team:
    team = db.scalar(select(Team).where(Team.tenant_id == actor.tenant_id, Team.lead_id == lead.id))
    if team is None:
        team = admin.create_team(db, actor, name=name, lead_id=lead.id)
    if not db.scalar(select(TeamProject.project_id).where(TeamProject.tenant_id == actor.tenant_id,
                                                          TeamProject.team_id == team.id).limit(1)):
        admin.assign_team_projects(db, actor, team.id,
                                   list(db.scalars(select(Project.id).where(Project.tenant_id == actor.tenant_id))))
    return team


def seed_showcase(db, tenant_id: str, *, count: int, prefix: str, team_name: str, reset: bool,
                  mark: list[str], leads: int = 0, password: str | None = None) -> list[tuple[str, str, str | None]]:
    """Trả về (email, vai trò, mật khẩu mới | None nếu giữ nguyên)."""
    actor = db.scalar(select(User).where(User.email == ADMIN_EMAIL))
    if actor is None or actor.tenant_id != tenant_id or actor.role != "company_admin":
        raise SystemExit(f"Cần chạy demo_seed trước: thiếu quản trị công ty {ADMIN_EMAIL} trong tenant {tenant_id}")
    result, teams = [], []
    for n in range(1, leads + 1):
        lead, new_password = _account(db, actor, f"{prefix}lead{n:02d}@dealmind.vn", f"Trưởng nhóm thử {n:02d}",
                                      "lead", reset=reset, password=password)
        teams.append(_lead_team(db, actor, lead, f"Nhóm dùng thử {n:02d}"))
        result.append((lead.email, "lead", new_password))
    if not teams:
        team = db.scalar(select(Team).where(Team.tenant_id == tenant_id, Team.name == team_name))
        if team is None:
            raise SystemExit(f"Không có nhóm «{team_name}» trong tenant {tenant_id}")
        teams = [team]
    for n in range(1, count + 1):
        user, new_password = _account(db, actor, f"{prefix}{n:02d}@dealmind.vn", f"Người dùng thử {n:02d}",
                                      "trainee", reset=reset, password=password)
        if user.tenant_id == tenant_id and user.team_id is None:
            admin.add_member(db, actor, teams[(n - 1) % len(teams)].id, user.id)
        result.append((user.email, "trainee", new_password))
    for email in mark:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user is None:
            raise SystemExit(f"Không có tài khoản {email}")
        user.is_test_account = True
        db.commit()
        result.append((user.email, user.role, None))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--count", type=int, default=20, help="số tài khoản sale test (mặc định 20)")
    parser.add_argument("--leads", type=int, default=0, help="số tài khoản lead test, mỗi lead một nhóm (mặc định 0)")
    parser.add_argument("--prefix", default="test", help="email dạng <prefix>01@ / <prefix>lead01@dealmind.vn")
    parser.add_argument("--team", default=TEAM, help=f"nhóm của sale test khi không có lead (mặc định «{TEAM}»)")
    parser.add_argument("--password", help="mật khẩu chung cho tài khoản mới/cấp lại (mặc định: ngẫu nhiên)")
    parser.add_argument("--reset-passwords", action="store_true", help="cấp lại mật khẩu cho tài khoản đã có")
    parser.add_argument("--mark", nargs="*", default=[], help="đánh dấu thêm tài khoản có sẵn là tài khoản test")
    args = parser.parse_args()
    settings = get_settings()
    with get_sessionmaker()() as db:
        rows = seed_showcase(db, settings.auth_default_tenant, count=args.count, prefix=args.prefix,
                             team_name=args.team, reset=args.reset_passwords, mark=args.mark,
                             leads=args.leads, password=args.password)
    limit = settings.showcase_ip_daily_tokens
    print(f"Giới hạn mỗi IP: {limit:,} token / 24 giờ" if limit else "Giới hạn theo IP đang TẮT (SHOWCASE_IP_DAILY_TOKENS=0)")
    for email, role, password in rows:
        print(f"{role:<8} {email:<32} {password or '(giữ mật khẩu cũ)'}")


if __name__ == "__main__":
    main()
