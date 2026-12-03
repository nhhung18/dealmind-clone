"""Platform company provisioning and project scope contracts."""


from pydantic import BaseModel, ConfigDict, Field

from backend.models.schemas import Email, FullName, Name, Password, ProjectCode


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TenantCreate(Input):
    """Tạo công ty kèm tài khoản quản trị công ty đầu tiên."""

    id: ProjectCode
    name: Name
    admin_email: Email
    admin_name: FullName
    admin_password: Password


class CompanyAdminCreate(Input):
    email: Email
    full_name: FullName
    password: Password


class CompanyAdminUpdate(Input):
    """Quản trị hệ thống chỉ sửa thông tin và khoá/mở; không đổi vai trò."""

    email: Email | None = None
    full_name: FullName | None = None
    is_active: bool | None = None


class TenantUpdate(Input):
    name: Name | None = None
    is_active: bool | None = None


class PlatformTenant(BaseModel):
    id: str
    name: str
    is_active: bool
    admin_email: str | None  # quản trị công ty đang hoạt động, tạo sớm nhất
    admin_name: str | None
    admin_count: int
    user_count: int
    project_count: int
    document_count: int
    session_count: int


class TeamProjectsInput(Input):
    project_ids: list[ProjectCode] = Field(max_length=1000)
