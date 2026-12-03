from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.models.schemas import AdminSettings
from tests.test_api.test_admin_users import _user

API = "/api/v1/admin"

AXES = [
    {"axis_key": "need", "label": "Khai thác nhu cầu", "weight": 30, "description": "Tìm ra khách cần gì.",
     "bands": [{"range": "81–100", "label": "Tốt", "desc": "Hỏi mở, tóm lại nhu cầu."}]},
    {"axis_key": "objection", "label": "Xử lý phản đối", "weight": 30, "description": "Trả lời có căn cứ."},
    {"axis_key": "close", "label": "Chốt / next step", "weight": 25, "description": "Đề xuất bước tiếp theo."},
    {"axis_key": "attitude", "label": "Thái độ tư vấn", "weight": 15, "description": "Không gây áp lực."},
]
for axis in AXES:
    axis["bands"] = [{"range": "81–100", "label": "Tốt", "desc": "Thể hiện đầy đủ và phù hợp tình huống"},
                     {"range": "61–80", "label": "Đạt", "desc": "Đáp ứng nhu cầu chính"},
                     {"range": "41–60", "label": "Chưa đạt", "desc": "Có thực hiện nhưng còn thiếu"},
                     {"range": "0–40", "label": "Yếu", "desc": "Bỏ lỡ cơ hội thể hiện kỹ năng"}]


@pytest.fixture
def org(db):
    """Tenant chính có quản trị công ty, lead, trainee; tenant khác có quản trị công ty và một nhóm riêng."""
    tenant, other = f"t_{uuid4().hex[:10]}", f"o_{uuid4().hex[:10]}"
    db.add_all([m.Tenant(id=tenant, name=tenant), m.Tenant(id=other, name=other)])
    db.flush()
    admin, admin_headers = _user(db, tenant, "company_admin", "admin")
    lead, _ = _user(db, tenant, "lead", "lan")
    trainee, trainee_headers = _user(db, tenant, "trainee", "minh")
    outsider_admin, outsider_headers = _user(db, other, "company_admin", "ngoai")
    foreign_team = m.Team(tenant_id=other, name="Nhóm ngoài")
    db.add(foreign_team)
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    yield SimpleNamespace(
        db=db, tenant=tenant, admin=admin, headers=admin_headers, lead=lead, trainee=trainee,
        trainee_headers=trainee_headers, outsider_headers=outsider_headers, foreign_team=foreign_team,
    )
    app.dependency_overrides.clear()


def _document(db, tenant, project_id, doc_id, kind="other", chunks=0, status="ready"):
    db.add(m.Document(
        tenant_id=tenant, project_id=project_id, id=doc_id, title=doc_id.title(), version="v1",
        effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31), source_path=f"{doc_id}.md", kind=kind,
        index_status=status,
    ))
    db.flush()
    for i in range(chunks):
        db.execute(text(
            "INSERT INTO doc_chunks (tenant_id, project_id, document_id, chunk_index, source_line, content,"
            " embedding_model, embedding) VALUES (:t, :p, :d, :i, 1, 'nội dung', 'test', CAST(:e AS vector))"
        ), {"t": tenant, "p": project_id, "d": doc_id, "i": i, "e": str([0.0] * m.knowledge.EMBEDDING_DIMENSIONS)})


def _audit_count(db, tenant, target_type):
    return db.scalar(select(func.count()).where(m.AuditEntry.tenant_id == tenant, m.AuditEntry.target_type == target_type))


@pytest.mark.asyncio
async def test_only_admin_can_use_catalog_api(client, org):
    for path in ("/teams", "/projects", "/documents", "/personas", "/rubric", "/settings", "/audit"):
        assert (await client.get(API + path)).status_code == 401
        assert (await client.get(API + path, headers=org.trainee_headers)).status_code == 403


@pytest.mark.asyncio
async def test_team_crud_and_membership(client, org):
    created = await client.post(f"{API}/teams", json={"name": "Nhóm Lan", "lead_id": str(org.lead.id)},
                                headers=org.headers)
    assert created.status_code == 201
    team = created.json()
    assert team["lead_name"] == org.lead.full_name and team["member_count"] == 0

    assert (await client.post(f"{API}/teams", json={"name": "Nhóm Lan"}, headers=org.headers)).status_code == 409
    not_lead = await client.post(f"{API}/teams", json={"name": "Nhóm B", "lead_id": str(org.trainee.id)},
                                 headers=org.headers)
    assert not_lead.status_code == 422

    members = f"{API}/teams/{team['id']}/members"
    assert (await client.post(members, json={"user_id": str(org.trainee.id)}, headers=org.headers)).status_code == 204
    assert (await client.post(members, json={"user_id": str(org.admin.id)}, headers=org.headers)).status_code == 422
    listed = (await client.get(f"{API}/teams", headers=org.headers)).json()
    assert [(t["name"], t["member_count"]) for t in listed] == [("Nhóm Lan", 1)]

    renamed = await client.patch(f"{API}/teams/{team['id']}", json={"name": "Nhóm Sunrise", "lead_id": None},
                                 headers=org.headers)
    assert renamed.status_code == 200 and renamed.json()["lead_id"] is None

    assert (await client.delete(f"{members}/{org.trainee.id}", headers=org.headers)).status_code == 204
    assert (await client.delete(f"{members}/{org.trainee.id}", headers=org.headers)).status_code == 404

    await client.post(members, json={"user_id": str(org.trainee.id)}, headers=org.headers)
    assert (await client.delete(f"{API}/teams/{team['id']}", headers=org.headers)).status_code == 204
    org.db.refresh(org.trainee)
    assert org.trainee.team_id is None  # xoá nhóm → thành viên về «chưa gán nhóm»
    assert _audit_count(org.db, org.tenant, "team") == 3


@pytest.mark.asyncio
async def test_team_of_other_tenant_is_invisible(client, org):
    url = f"{API}/teams/{org.foreign_team.id}"
    assert (await client.patch(url, json={"name": "Chiếm"}, headers=org.headers)).status_code == 404
    assert (await client.delete(url, headers=org.headers)).status_code == 404
    assert (await client.post(f"{url}/members", json={"user_id": str(org.trainee.id)},
                              headers=org.headers)).status_code == 404
    assert (await client.get(f"{API}/teams", headers=org.headers)).json() == []


@pytest.mark.asyncio
async def test_project_crud_and_doc_coverage(client, org):
    body = {"id": "SUNRISE", "name": "Sunrise Residence", "status": "selling"}
    created = await client.post(f"{API}/projects", json=body, headers=org.headers)
    assert created.status_code == 201 and created.json()["doc_kinds"] == []
    assert (await client.post(f"{API}/projects", json=body, headers=org.headers)).status_code == 409
    bad_code = await client.post(f"{API}/projects", json={**body, "id": "có dấu cách"}, headers=org.headers)
    assert bad_code.status_code == 422
    forged = await client.post(f"{API}/projects", json={**body, "id": "X1", "tenant_id": "khac"}, headers=org.headers)
    assert forged.status_code == 422

    _document(org.db, org.tenant, "SUNRISE", "bang-hang", kind="price_list")
    _document(org.db, org.tenant, "SUNRISE", "phap-ly", kind="legal")
    _document(org.db, org.tenant, "SUNRISE", "vay-scan", kind="loan_policy", status="error")
    listed = (await client.get(f"{API}/projects", headers=org.headers)).json()
    # Tài liệu lỗi vẫn đếm vào số tài liệu nhưng không tính độ phủ: fact-check chưa dùng được nó.
    assert listed[0]["doc_kinds"] == ["legal", "price_list"] and listed[0]["doc_count"] == 3
    # Chưa có nội dung nhận ra loại sản phẩm → «sản phẩm khác», loại bắt buộc theo đó (không mặc định bất động sản)
    assert listed[0]["product_type"] == "general" and listed[0]["product_source"] == "auto"
    assert listed[0]["required_kinds"] == ["price_list", "sales_policy"]

    closed = await client.patch(f"{API}/projects/SUNRISE", json={"status": "closed"}, headers=org.headers)
    assert closed.status_code == 200 and closed.json()["status"] == "closed"

    assert (await client.delete(f"{API}/projects/SUNRISE", headers=org.headers)).status_code == 409
    await client.post(f"{API}/projects", json={"id": "EMPTY", "name": "Dự án trống"}, headers=org.headers)
    assert (await client.delete(f"{API}/projects/EMPTY", headers=org.headers)).status_code == 204
    # Cùng mã dự án ở tenant khác không đụng tới dự án của tenant này.
    assert (await client.patch(f"{API}/projects/SUNRISE", json={"name": "Chiếm quyền"},
                               headers=org.outsider_headers)).status_code == 404


@pytest.mark.asyncio
async def test_document_metadata_update_and_delete(client, org):
    await client.post(f"{API}/projects", json={"id": "MIRA", "name": "The Mira"}, headers=org.headers)
    _document(org.db, org.tenant, "MIRA", "chinh-sach", chunks=3)

    listed = (await client.get(f"{API}/documents", headers=org.headers)).json()
    assert [(d["id"], d["chunk_count"], d["project_name"]) for d in listed] == [("chinh-sach", 3, "The Mira")]
    assert (await client.get(f"{API}/documents", headers=org.outsider_headers)).json() == []

    url = f"{API}/documents/MIRA/chinh-sach"
    updated = await client.patch(url, json={"kind": "sales_policy", "must_read": True, "read_minutes": 12},
                                 headers=org.headers)
    assert updated.status_code == 200
    assert (updated.json()["kind"], updated.json()["must_read"], updated.json()["read_minutes"]) == ("sales_policy", True, 12)
    # Tiêu đề lấy từ file nguồn khi ingest, không sửa qua API.
    assert (await client.patch(url, json={"title": "Khác"}, headers=org.headers)).status_code == 422

    assert (await client.delete(url, headers=org.headers)).status_code == 204
    assert org.db.scalar(select(func.count()).where(m.DocChunk.tenant_id == org.tenant)) == 0
    assert (await client.delete(url, headers=org.headers)).status_code == 404


@pytest.mark.asyncio
async def test_persona_crud(client, org):
    await client.post(f"{API}/projects", json={"id": "SUNRISE", "name": "Sunrise"}, headers=org.headers)
    body = {
        "project_id": "SUNRISE", "name": "Khách đầu tư khó tính", "description": "Hỏi tỷ suất cho thuê.",
        "difficulty": 3, "traits": {"primary_objection": "Tỷ suất cho thuê thấp", "xung_ho": ""},
        "hidden_goal": "Muốn được giảm giá",
    }
    created = await client.post(f"{API}/personas", json=body, headers=org.headers)
    assert created.status_code == 201
    persona = created.json()
    assert persona["project_name"] == "Sunrise" and persona["traits"] == {"primary_objection": "Tỷ suất cho thuê thấp"}

    missing = await client.post(f"{API}/personas", json={**body, "project_id": "KHONG_CO"}, headers=org.headers)
    assert missing.status_code == 422
    assert (await client.post(f"{API}/personas", json={**body, "difficulty": 4}, headers=org.headers)).status_code == 422

    url = f"{API}/personas/{persona['id']}"
    updated = await client.patch(url, json={"project_id": None, "is_active": False, "difficulty": 2}, headers=org.headers)
    assert updated.status_code == 200
    assert (updated.json()["project_id"], updated.json()["is_active"], updated.json()["difficulty"]) == (None, False, 2)
    assert updated.json()["hidden_goal"] == "Muốn được giảm giá"

    assert (await client.patch(url, json={"name": "X Y"}, headers=org.outsider_headers)).status_code == 404
    assert (await client.delete(url, headers=org.headers)).status_code == 204
    assert (await client.get(f"{API}/personas", headers=org.headers)).json() == []


@pytest.mark.asyncio
async def test_rubric_versions(client, org):
    empty = (await client.get(f"{API}/rubric", headers=org.headers)).json()
    assert empty == {"active": None, "versions": []}

    wrong_total = [{**a, "weight": 25} for a in AXES[:3]] + [{**AXES[3], "weight": 30}]
    rejected = await client.post(f"{API}/rubric", json={"pass_mark": 65, "axes": wrong_total}, headers=org.headers)
    assert rejected.status_code == 422 and "105%" in rejected.json()["detail"]
    duplicated = await client.post(f"{API}/rubric", json={"pass_mark": 65, "axes": [AXES[0]] * 4}, headers=org.headers)
    assert duplicated.status_code == 422

    penalties = [{"rule": "Nói sai thông tin dự án", "effect": "−15 điểm tổng"}]
    first = await client.post(f"{API}/rubric", json={"pass_mark": 65, "axes": AXES, "penalties": penalties},
                              headers=org.headers)
    assert first.status_code == 201
    state = first.json()
    assert state["active"] is None and state["versions"][0]["published_at"] is None
    v1 = state["versions"][0]["id"]
    detail = await client.get(f"{API}/rubric/{v1}", headers=org.headers)
    assert detail.status_code == 200 and detail.json()["pass_mark"] == 65
    state = (await client.post(f"{API}/rubric/{v1}/activate", headers=org.headers)).json()
    assert state["active"]["version"] == 1 and state["active"]["pass_mark"] == 65
    assert [a["axis_key"] for a in state["active"]["axes"]] == ["need", "objection", "close", "attitude"]
    assert state["active"]["penalties"][0]["rule"] == "Nói sai thông tin dự án"

    second = (await client.post(f"{API}/rubric", json={"pass_mark": 70, "axes": AXES}, headers=org.headers)).json()
    assert second["active"]["version"] == 1
    assert second["versions"][0]["published_at"] is None
    v2 = second["versions"][0]["id"]
    second = (await client.post(f"{API}/rubric/{v2}/activate", headers=org.headers)).json()
    assert second["active"]["version"] == 2
    assert [(v["version"], v["is_active"]) for v in second["versions"]] == [(2, True), (1, False)]

    v1 = second["versions"][1]["id"]
    back = await client.post(f"{API}/rubric/{v1}/activate", headers=org.headers)
    assert back.status_code == 200 and back.json()["active"]["version"] == 1 and back.json()["active"]["pass_mark"] == 65
    assert (await client.post(f"{API}/rubric/{v1}/activate", headers=org.outsider_headers)).status_code == 404


@pytest.mark.asyncio
async def test_settings_defaults_and_update(client, org):
    # Mặc định API trả phải trùng server_default của bảng.
    fresh = m.TenantSettings(tenant_id=org.tenant)
    org.db.add(fresh)
    org.db.flush()
    org.db.refresh(fresh)
    defaults = AdminSettings()
    for field in AdminSettings.model_fields:
        # Thời hạn lưu là trường chỉ đọc từ company_profiles, không phải cột của tenant_settings.
        if field not in ("updated_at", "updated_by_name", "audio_retention_days", "data_retention_days"):
            assert getattr(fresh, field) == getattr(defaults, field), field
    org.db.delete(fresh)
    org.db.flush()

    assert (await client.get(f"{API}/settings", headers=org.headers)).json()["updated_at"] is None
    saved = await client.patch(f"{API}/settings", json={"max_session_minutes": 25, "factcheck_sensitivity": "high"},
                               headers=org.headers)
    assert saved.status_code == 200
    body = saved.json()
    assert (body["max_session_minutes"], body["factcheck_sensitivity"], body["review_margin"]) == (25, "high", 7)
    assert body["updated_by_name"] == org.admin.full_name
    assert (await client.patch(f"{API}/settings", json={"review_margin": 80}, headers=org.headers)).status_code == 422
    assert (await client.get(f"{API}/settings", headers=org.outsider_headers)).json()["max_session_minutes"] == 20

    entry = org.db.scalar(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant,
                                                     m.AuditEntry.target_type == "settings"))
    assert entry.kind == "config" and entry.data["max_session_minutes"] == [20, 25]


@pytest.mark.asyncio
async def test_audit_log_is_tenant_scoped_and_filterable(client, org):
    await client.post(f"{API}/projects", json={"id": "P1", "name": "Dự án một"}, headers=org.headers)
    await client.patch(f"{API}/settings", json={"review_due_days": 5}, headers=org.headers)
    await client.post(f"{API}/projects", json={"id": "P9", "name": "Dự án ngoài"}, headers=org.outsider_headers)

    entries = (await client.get(f"{API}/audit", headers=org.headers)).json()
    assert [(e["kind"], e["actor_name"]) for e in entries] == [("config", "Admin"), ("doc", "Admin")]
    only_config = (await client.get(f"{API}/audit?kind=config", headers=org.headers)).json()
    assert [e["target_type"] for e in only_config] == ["settings"]
    assert (await client.get(f"{API}/audit?kind=khac", headers=org.headers)).status_code == 422


@pytest.mark.asyncio
async def test_settings_show_platform_retention_read_only(client, org):
    body = (await client.get("/api/v1/admin/settings", headers=org.headers)).json()
    assert (body["audio_retention_days"], body["data_retention_days"]) == (None, None)  # chưa có hồ sơ: không tự xóa
    org.db.add(m.CompanyProfile(tenant_id=org.tenant, audio_retention_days=30, data_retention_days=365))
    org.db.flush()
    body = (await client.get("/api/v1/admin/settings", headers=org.headers)).json()
    assert (body["audio_retention_days"], body["data_retention_days"]) == (30, 365)
    # Admin công ty không sửa được thời hạn lưu: trường lạ bị từ chối, giá trị giữ nguyên.
    res = await client.patch("/api/v1/admin/settings", headers=org.headers, json={"audio_retention_days": 1})
    assert res.status_code == 422
    assert org.db.get(m.CompanyProfile, org.tenant).audio_retention_days == 30
    res = await client.patch("/api/v1/admin/settings", headers=org.headers, json={"review_due_days": 5})
    assert res.status_code == 200 and res.json()["audio_retention_days"] == 30
