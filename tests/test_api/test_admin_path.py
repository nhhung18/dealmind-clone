"""Quản trị lộ trình huấn luyện: chặng và bài học của công ty, sale thấy ngay ở /trainee/path."""

from datetime import date

import pytest
from sqlalchemy import select

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import make_org

API = "/api/v1/admin/path"


@pytest.fixture
def org(db):
    data = make_org(db)
    data.admin, data.admin_headers = _user(db, data.tenant, "company_admin", "admin")
    db.add(m.Document(tenant_id=data.tenant, project_id=data.project_id, id="bang-hang", title="Bảng hàng",
                      version="1", effective_from=date(2026, 1, 1), effective_to=date(2026, 12, 31),
                      source_path="bh.md"))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    yield data
    app.dependency_overrides.clear()


def stage_body(code, **extra):
    return {"code": code, "name": f"Chặng {code}", "goal": "Nắm sản phẩm", "required_sessions": 2,
            "min_score": 65, **extra}


@pytest.mark.asyncio
async def test_admin_builds_reorders_and_trims_the_path(client, org):
    h = org.admin_headers
    assert (await client.get(API, headers=h)).json()["stages"] == []
    for code in ("C1", "C2", "C3"):
        assert (await client.post(f"{API}/stages", headers=h, json=stage_body(code))).status_code == 201
    body = (await client.post(f"{API}/stages", headers=h,
                              json=stage_body("C4", practice_scenario_id=str(org.scenario.id)))).json()
    assert [(s["code"], s["position"]) for s in body["stages"]] == [("C1", 1), ("C2", 2), ("C3", 3), ("C4", 4)]
    assert body["stages"][3]["practice_scenario_name"] == org.scenario.name
    assert [s["name"] for s in body["scenarios"]] == [org.scenario.name]
    assert [d["id"] for d in body["documents"]] == ["bang-hang"]
    ids = {s["code"]: s["id"] for s in body["stages"]}

    # Mã trùng → 409; kịch bản/tài liệu lạ → 422.
    assert (await client.post(f"{API}/stages", headers=h, json=stage_body("C1"))).status_code == 409
    assert (await client.post(f"{API}/stages", headers=h, json=stage_body(
        "C9", practice_scenario_id="00000000-0000-0000-0000-000000000000"))).status_code == 422

    # Đổi thứ tự: C3 lên trên C2; C1 đã ở đầu thì giữ nguyên.
    body = (await client.post(f"{API}/stages/{ids['C3']}/move", headers=h, json={"direction": "up"})).json()
    assert [s["code"] for s in body["stages"]] == ["C1", "C3", "C2", "C4"]
    body = (await client.post(f"{API}/stages/{ids['C1']}/move", headers=h, json={"direction": "up"})).json()
    assert [s["code"] for s in body["stages"]] == ["C1", "C3", "C2", "C4"]

    # Sửa chặng, gỡ kịch bản luyện bằng null.
    body = (await client.patch(f"{API}/stages/{ids['C4']}", headers=h,
                               json={"name": "Chốt giao dịch", "practice_scenario_id": None, "min_score": 70})).json()
    c4 = body["stages"][3]
    assert (c4["name"], c4["practice_scenario_id"], c4["min_score"], c4["goal"]) == ("Chốt giao dịch", None, 70,
                                                                                       "Nắm sản phẩm")

    # Bài học: tự do và gắn tài liệu; đổi thứ tự, sửa, xoá.
    url = f"{API}/stages/{ids['C1']}/lessons"
    await client.post(url, headers=h, json={"title": "Giới thiệu dự án"})
    body = (await client.post(url, headers=h, json={"title": "Đọc bảng hàng", "project_id": org.project_id,
                                                    "document_id": "bang-hang"})).json()
    lessons = body["stages"][0]["lessons"]
    assert [(le["title"], le["position"], le["document_title"]) for le in lessons] == [
        ("Giới thiệu dự án", 1, None), ("Đọc bảng hàng", 2, "Bảng hàng")]
    assert (await client.post(url, headers=h, json={"title": "Thiếu dự án", "document_id": "bang-hang"})).status_code == 422
    assert (await client.post(url, headers=h, json={"title": "Sai tài liệu", "project_id": org.project_id,
                                                    "document_id": "khong-co"})).status_code == 422
    body = (await client.post(f"{API}/lessons/{lessons[1]['id']}/move", headers=h, json={"direction": "up"})).json()
    assert [le["title"] for le in body["stages"][0]["lessons"]] == ["Đọc bảng hàng", "Giới thiệu dự án"]
    body = (await client.patch(f"{API}/lessons/{lessons[0]['id']}", headers=h, json={"title": "Tổng quan dự án"})).json()
    assert body["stages"][0]["lessons"][1]["title"] == "Tổng quan dự án"

    # Sale thấy lộ trình mới ngay; xoá bài đã hoàn thành thì dấu hoàn thành mất theo.
    path = (await client.get("/api/v1/trainee/path", headers=org.minh_headers)).json()
    assert [s["code"] for s in path["stages"]] == ["C1", "C3", "C2", "C4"]
    assert (await client.post(f"/api/v1/trainee/lessons/{lessons[0]['id']}/complete",
                              headers=org.minh_headers)).status_code == 204
    assert (await client.delete(f"{API}/lessons/{lessons[0]['id']}", headers=h)).status_code == 204
    assert org.db.scalars(select(m.LessonCompletion).where(m.LessonCompletion.user_id == org.minh.id)).all() == []

    # Xoá chặng giữa: thứ tự đánh lại liền mạch, bài của chặng xoá theo.
    assert (await client.delete(f"{API}/stages/{ids['C1']}", headers=h)).status_code == 204
    body = (await client.get(API, headers=h)).json()
    assert [(s["code"], s["position"]) for s in body["stages"]] == [("C3", 1), ("C2", 2), ("C4", 3)]
    assert org.db.scalars(select(m.StageLesson).where(m.StageLesson.tenant_id == org.tenant)).all() == []

    audit = org.db.scalars(select(m.AuditEntry).where(m.AuditEntry.tenant_id == org.tenant,
                                                      m.AuditEntry.target_type.in_(["training_stage", "stage_lesson"])))
    assert {a.kind for a in audit} == {"config"}


@pytest.mark.asyncio
async def test_path_admin_is_company_scoped(client, org):
    h = org.admin_headers
    stage_id = (await client.post(f"{API}/stages", headers=h, json=stage_body("C1"))).json()["stages"][0]["id"]
    # Lead/sale không dùng được API quản trị; quản trị công ty khác không thấy chặng này.
    assert (await client.get(API, headers=org.headers)).status_code == 403
    assert (await client.get(API, headers=org.minh_headers)).status_code == 403
    foreign = m.Tenant(id=org.tenant + "x", name="khác")
    org.db.add(foreign)
    org.db.flush()
    _, foreign_headers = _user(org.db, foreign.id, "company_admin", "ngoai")
    assert (await client.get(API, headers=foreign_headers)).json()["stages"] == []
    assert (await client.patch(f"{API}/stages/{stage_id}", headers=foreign_headers,
                               json={"name": "Chiếm quyền"})).status_code == 404
    assert (await client.delete(f"{API}/stages/{stage_id}", headers=foreign_headers)).status_code == 404


@pytest.mark.asyncio
async def test_stage_without_practice_scenario_completes_on_lessons_alone(client, org):
    h = org.admin_headers
    body = (await client.post(f"{API}/stages", headers=h, json=stage_body("C1"))).json()
    await client.post(f"{API}/stages", headers=h, json=stage_body("C2", practice_scenario_id=str(org.scenario.id)))
    c1 = body["stages"][0]["id"]
    lesson = (await client.post(f"{API}/stages/{c1}/lessons", headers=h, json={"title": "Văn hoá công ty"})).json()
    lesson_id = lesson["stages"][0]["lessons"][0]["id"]
    path = (await client.get("/api/v1/trainee/path", headers=org.minh_headers)).json()["stages"]
    assert [(s["code"], s["state"], s["sessions_required"]) for s in path] == [("C1", "current", 0), ("C2", "locked", 2)]
    assert (await client.post(f"/api/v1/trainee/lessons/{lesson_id}/complete",
                              headers=org.minh_headers)).status_code == 204
    path = (await client.get("/api/v1/trainee/path", headers=org.minh_headers)).json()["stages"]
    assert [s["state"] for s in path] == ["done", "current"]
