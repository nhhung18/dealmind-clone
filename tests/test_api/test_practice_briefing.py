"""API tờ phao trước cuộc gọi — POST /api/v1/trainee/practice-chat/briefing trên PostgreSQL thật.

Đọc đúng phiên bản kịch bản phiên sắp mở sẽ ghim (artifact có claim), chân dung khách của tenant,
không mở phiên, không lộ câu chuẩn hay hidden_goal; bản kịch bản cũ không có claim thì báo rõ.
"""

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from backend.db import models as m
from backend.db.base import get_db
from backend.db.seed_persona_matrix import seed_persona_matrix
from backend.main import app
from src.scenario import briefing
from src.scenario.seed import build_tree
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import make_org

URL = "/api/v1/trainee/practice-chat/briefing"
TREE = build_tree()
WRITTEN = {"radar": {"tinh_cach": "Nói nhanh, ghét vòng vo", "diem_dau": "Sợ tổng tiền quá sức",
                     "meo_ung_xu": "Trả lời thẳng, có số ngay"}, "core_tactic": "Ghi nhận rồi đưa số ngay",
           "labels": {"C004": "Vay tối đa"}}


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls += 1
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(self.reply, ensure_ascii=False)))])


@pytest.fixture
def org(db):
    briefing.clear_cache()
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    actor, _ = _user(db, data.tenant, "company_admin", "brief_admin")
    seed_persona_matrix(db, actor)
    # Kịch bản xuất bản từ xưởng: artifact là ScenarioTree đầy đủ, kèm claim (scenario_publication.py)
    studio = m.Scenario(tenant_id=data.tenant, project_id=data.project_id, name=TREE.title, created_by=data.lead.id)
    db.add(studio)
    db.flush()
    version = m.ScenarioVersion(tenant_id=data.tenant, scenario_id=studio.id, version=1, built_by=data.lead.id,
                                artifact={**TREE.model_dump(mode="json"), "status": "approved"})
    db.add(version)
    db.flush()
    version.root_node_key, version.status, version.gate_passed = TREE.root, "approved", True
    version.approved_by, version.approved_at = data.lead.id, datetime.now(UTC)
    studio.live_version_id = version.id
    data.studio = studio
    data.price = db.scalar(select(m.CustomerPersona).where(
        m.CustomerPersona.tenant_id == data.tenant, m.CustomerPersona.name == "Nóng tính · Đang so sánh · Quan tâm giá"))
    data.price.hidden_goal = "Bí mật: chỉ mua nếu được giảm thêm"
    data.custom = m.CustomerPersona(tenant_id=data.tenant, name="Cô Lan", description="Khách tạo tay", difficulty=2,
                                    traits={"primary_objection": "Sợ chậm bàn giao, chưa thấy pháp lý",
                                            "xung_ho": "cô – cháu", "secret_note": "không được lộ"})
    db.add(data.custom)
    db.commit()
    yield data
    app.dependency_overrides.clear()
    briefing.clear_cache()


def body(org, persona, **extra):
    return {"project_id": org.project_id, "persona_id": str(persona.id), "scenario_id": str(org.studio.id),
            "session_date": "2026-10-15", **extra}


@pytest.mark.asyncio
async def test_trainee_gets_a_battlecard_of_the_pinned_tree_without_opening_a_session(client, org):
    fake = FakeLLM(WRITTEN)
    with patch("src.scenario.briefing.chat_client", return_value=fake):
        response = await client.post(URL, headers=org.minh_headers, json=body(org, org.price))
        again = await client.post(URL, headers=org.minh_headers, json=body(org, org.price))
    assert response.status_code == 200, response.text
    out = response.json()
    assert (out["status"], out["decided_by"]) == ("available", "project")  # nhóm Minh có dòng dự án, mặc định bật
    card = out["card"]
    assert card["generated_by"] == "llm" and card["persona_key"] == "gia:nong_tinh" and fake.calls == 1
    assert again.json() == out
    allowed = {cid for n in TREE.nodes for cid in n.allowed_claims}
    assert {n["claim_id"] for n in card["must_remember_numbers"]} <= allowed
    assert [c["edge_id"] for c in card["objection_cheatsheet"][:2]] == ["E010", "E011"]
    labels = {n["claim_id"]: n["label"] for n in card["must_remember_numbers"]}
    assert labels["C004"] == "Vay tối đa"
    radar = card["customer_radar"]
    assert radar["name"] == org.price.name and radar["buy_readiness"] == 0.5
    text = response.text
    assert "utterance_template" not in text and "Bí mật" not in text
    assert org.db.scalar(select(func.count()).select_from(m.PracticeSession).where(
        m.PracticeSession.tenant_id == org.tenant)) == 0


@pytest.mark.asyncio
async def test_custom_persona_uses_only_visible_traits_and_works_without_llm(client, org):
    with patch("src.scenario.briefing.chat_client", side_effect=RuntimeError("no key")):
        response = await client.post(URL, headers=org.minh_headers, json=body(org, org.custom))
    assert response.status_code == 200, response.text
    card = response.json()["card"]
    assert card["generated_by"] == "code" and card["persona_key"].startswith(f"persona:{org.custom.id}:")
    assert card["customer_radar"]["xung_ho"] == "chị" and card["customer_radar"]["buy_readiness"] is None
    assert [c["edge_id"] for c in card["objection_cheatsheet"]] == ["E020", "E021"]  # đoán ra «pháp lý»
    assert "không được lộ" not in response.text
    assert any("Chưa viết lời bằng AI" in w for w in card["warnings"])


@pytest.mark.asyncio
async def test_briefing_guards_roles_tenant_inputs_and_legacy_trees(client, org):
    ok = body(org, org.price)
    assert (await client.post(URL, headers=org.headers, json=ok)).status_code == 403
    assert (await client.post(URL, headers=org.outsider_headers, json=ok)).status_code == 403
    assert (await client.post(URL, headers=org.minh_headers, json={**ok, "tree": {}})).status_code == 422
    both = await client.post(URL, headers=org.minh_headers, json={**ok, "assignment_id": str(org.studio.id)})
    assert both.status_code == 422
    other = org.db.scalar(select(m.Tenant.id).where(m.Tenant.id != org.tenant, m.Tenant.id.like("o_%")))
    foreign = m.CustomerPersona(tenant_id=other, name="Ngoài", description="x", difficulty=1)
    org.db.add(foreign)
    org.db.commit()
    wrong = await client.post(URL, headers=org.minh_headers, json=body(org, foreign))
    assert wrong.status_code == 422 and "Chân dung khách" in wrong.json()["detail"]
    # Kịch bản cũ chỉ có bảng nút/nhánh, không kèm claim: báo rõ cho sale, không phải lỗi
    legacy = await client.post(URL, headers=org.minh_headers, json={**ok, "scenario_id": str(org.scenario.id)})
    assert legacy.status_code == 200
    assert legacy.json()["status"] == "no_data" and legacy.json()["card"] is None
    assert "chưa kèm dữ kiện" in legacy.json()["message"]


def other_team_trainee(org):
    """Sale của nhóm Dũng — cùng dự án Sunrise với nhóm Lan nhưng khác nhóm."""
    team2 = org.db.scalar(select(m.Team).where(m.Team.lead_id == org.lead2.id))
    user, headers = _user(org.db, org.tenant, "trainee", "khoa")
    user.team_id = team2.id
    org.db.commit()
    return headers


@pytest.mark.asyncio
async def test_lead_switches_decide_per_team_project_and_scenario_overrides(client, org):
    khoa = other_team_trainee(org)
    ok = body(org, org.price)
    switch = {"team_id": str(org.team.id), "project_id": org.project_id, "enabled": False}
    with patch("src.scenario.briefing.chat_client", side_effect=RuntimeError("no key")) as llm:
        assert (await client.patch("/api/v1/lead/project-briefing", headers=org.headers, json=switch)).status_code == 204
        off = (await client.post(URL, headers=org.minh_headers, json=ok)).json()
        assert (off["status"], off["decided_by"], off["card"]) == ("disabled", "project", None)
        assert "dự án này" in off["message"]
        assert llm.call_count == 0  # tắt thì không dựng tờ phao, không gọi model
        # Nhóm khác cùng dự án không bị ảnh hưởng
        assert (await client.post(URL, headers=khoa, json=ok)).json()["status"] == "available"

        scenario_url = f"/api/v1/lead/scenarios/{org.studio.id}"
        assert (await client.patch(scenario_url, headers=org.headers, json={"briefing_mode": "on"})).status_code == 204
        on = (await client.post(URL, headers=org.minh_headers, json=ok)).json()
        assert (on["status"], on["decided_by"]) == ("available", "scenario") and on["card"]
        assert (await client.patch(scenario_url, headers=org.headers, json={"briefing_mode": "off"})).status_code == 204
        for headers in (org.minh_headers, khoa):
            assert (await client.post(URL, headers=headers, json=ok)).json()["decided_by"] == "scenario"

    lead_view = (await client.get("/api/v1/lead/scenarios", headers=org.headers)).json()
    rows = {s["id"]: s for s in lead_view["scenarios"]}
    studio, legacy = rows[str(org.studio.id)], rows[str(org.scenario.id)]
    assert (studio["briefing_mode"], studio["briefing_on"], studio["has_claims"]) == ("off", False, True)
    assert (legacy["briefing_mode"], legacy["briefing_on"], legacy["has_claims"]) == ("inherit", False, False)
    assert {(b["project_id"], b["enabled"]) for b in lead_view["project_briefing"]} == {(org.project_id, False)}

    catalog = (await client.get("/api/v1/trainee/catalog", headers=org.minh_headers)).json()
    support = {s["id"]: s["support"] for p in catalog["projects"] for s in p["scenarios"]}
    assert support == {str(org.studio.id): "off", str(org.scenario.id): "off"}
    other = (await client.get("/api/v1/trainee/catalog", headers=khoa)).json()
    assert {s["id"]: s["support"] for p in other["projects"] for s in p["scenarios"]} == {
        str(org.studio.id): "off", str(org.scenario.id): "no_data"}

    audits = org.db.scalars(select(m.AuditEntry.detail).where(
        m.AuditEntry.tenant_id == org.tenant, m.AuditEntry.detail.like("%ài liệu hỗ trợ%"))).all()
    assert len(audits) == 3


@pytest.mark.asyncio
async def test_only_the_team_lead_or_scenario_owner_can_flip_switches(client, org):
    switch = {"team_id": str(org.team.id), "project_id": org.project_id, "enabled": False}
    assert (await client.patch("/api/v1/lead/project-briefing", headers=org.lead2_headers, json=switch)).status_code == 404
    assert (await client.patch("/api/v1/lead/project-briefing", headers=org.minh_headers, json=switch)).status_code == 403
    assert (await client.patch("/api/v1/lead/project-briefing", headers=org.headers,
                             json={**switch, "enabled": "no"})).status_code == 422
    # Kịch bản dùng chung do Lan tạo: Dũng không sửa được công tắc của cây
    shared = f"/api/v1/lead/scenarios/{org.studio.id}"
    assert (await client.patch(shared, headers=org.lead2_headers, json={"briefing_mode": "off"})).status_code == 403
    assert (await client.patch(shared, headers=org.headers, json={"briefing_mode": "maybe"})).status_code == 422
    assert org.db.get(m.Scenario, org.studio.id).briefing_mode == "inherit"
