"""API agent kịch bản với kho tạm và client giả: cổng chặn cây lỗi, duyệt, mã phiên, luồng luyện tập."""

import asyncio
import json
from threading import Event
from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.api import scenario as api
from src.main import app
from src.scenario import coach, store
from src.scenario.metrics import evaluate
from src.scenario.seed import OBJECTION_TAXONOMY, build_tree
from tests.scenario_fakes import ScriptedClient

PID = "t"


@pytest.mark.asyncio
async def test_build_job_persists_complete_scoped_tree_and_reevaluates_without_extra_user_steps(tmp_store, http, monkeypatch):
    from src.scenario import tree_builder
    from tests.scenario_fakes import FakeCompletion, ReplayClient

    def reply(kw):
        rows = json.loads(kw["messages"][1]["content"])
        return FakeCompletion(json.dumps({"dialogues": [
            {"intent": r["intent"], "question": f"Về {r['subject']}, anh/chị còn muốn làm rõ điều gì?",
             "examples": [f"Tôi cần hiểu thêm {r['subject']}.", f"Phần {r['subject']} vẫn chưa rõ."]} for r in rows
        ]}, ensure_ascii=False))

    monkeypatch.setattr(tree_builder, "chat_client", lambda: ReplayClient([reply]))
    claims = [c.model_copy(update={"project_id": PID}) for c in build_tree().claims[:3]]
    response = await http.post("/api/scenario/build/jobs", json={
        "project_id": PID, "title": "Short complete tree", "claims": [c.model_dump(mode="json") for c in claims]})
    assert response.status_code == 202
    job = await _finished_build(http, PID)
    assert job["status"] == "succeeded" and job["result"]["passed"]
    version = job["result"]["version"]
    saved = (await http.get(f"/api/scenario/store/projects/{PID}/trees/{version}")).json()
    assert saved["tree"]["taxonomy"] and saved["report"]["passed"]
    checked = await http.post("/api/scenario/evaluate", json={"tree": saved["tree"]})
    assert checked.status_code == 200 and checked.json()["passed"]


@pytest.fixture
def tmp_store(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    monkeypatch.setattr(store, "PROJECTS", tmp_path / "projects")
    return tmp_path


@pytest.fixture
def fake_llm(monkeypatch):
    client = ScriptedClient(grades=["dat"])
    monkeypatch.setattr(coach, "chat_client", lambda: client)
    return client


@pytest_asyncio.fixture
async def http():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def _save_seed_tree(passed: bool) -> str:
    tree = build_tree()
    report = api.report_payload(evaluate(tree, OBJECTION_TAXONOMY))
    report["passed"] = passed  # cây mẫu cố ý có lỗi; ép kết luận để kiểm luật chọn cây
    store.save_project(PID, "Test")
    return store.save_tree(PID, tree.model_dump(mode="json"), report=report)


def test_ma_phien_khong_trung_trong_cung_mot_giay():
    ids = [store.new_session_id() for _ in range(300)]
    assert len({i[:16] for i in ids}) <= 2  # cùng (tối đa hai) giây
    assert len(set(ids)) == 300


@pytest.mark.asyncio
async def test_khong_mo_phien_tren_cay_con_loi_chan(tmp_store, fake_llm, http):
    _save_seed_tree(passed=False)
    r = await http.post("/api/scenario/coach/start", json={"project_id": PID})
    assert r.status_code == 409
    assert "chưa có phiên bản cây nào qua cổng đo" in r.json()["detail"]
    assert fake_llm.calls == []  # bị chặn trước khi gọi model


def test_hai_lan_luu_cay_cung_mot_giay_khong_ghi_de(tmp_store):
    assert _save_seed_tree(passed=True) != _save_seed_tree(passed=True)


@pytest.mark.asyncio
async def test_khong_lay_mac_dinh_ban_moi_nhat_neu_ban_do_loi(tmp_store, fake_llm, http):
    good = _save_seed_tree(passed=True)
    newer = _save_seed_tree(passed=False)
    # cùng một giây thì hậu tố ngẫu nhiên quyết thứ tự; ép bản lỗi thành bản mới nhất cho chắc
    d = store.project_dir(PID)
    for sub in ("trees", "reports"):
        (d / sub / f"{newer}.json").rename(d / sub / "29990101-000000-ffff.json")
    newer = "29990101-000000-ffff"
    r = await http.post("/api/scenario/coach/start", json={"project_id": PID, "profile": "nong_tinh"})
    assert r.status_code == 200, r.text
    assert r.json()["tree_version"] == good
    r = await http.post("/api/scenario/coach/start", json={"project_id": PID, "version": newer})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_lead_duyet_thi_cay_duoc_luyen(tmp_store, fake_llm, http):
    version = _save_seed_tree(passed=False)
    r = await http.post(f"/api/scenario/store/projects/{PID}/trees/{version}/approve",
                        json={"approved_by": "lead:hung", "note": "chấp nhận cảnh báo"})
    assert r.status_code == 200 and r.json()["approval"]["gate_passed"] is False
    r = await http.post("/api/scenario/coach/start", json={"project_id": PID})
    assert r.status_code == 200 and r.json()["tree_version"] == version
    assert "lead đã duyệt" in r.json()["tree_runnable_because"]


@pytest.mark.asyncio
async def test_luong_luyen_tap_qua_api(tmp_store, fake_llm, http):
    _save_seed_tree(passed=True)
    start = (await http.post("/api/scenario/coach/start", json={"project_id": PID, "profile": "nong_tinh"})).json()
    assert start["customer_text"] and start["topic"] == "chinh_sach_gia"  # khách nói trước
    assert start["session_id"].count("-") == 2  # S<ngày>-<giờ>-<hậu tố ngẫu nhiên>
    turn = await http.post("/api/scenario/coach/turn",
                           json={"project_id": PID, "session_id": start["session_id"], "sale_text": "Dạ giá 52 triệu/m2 ạ"})
    assert turn.status_code == 200, turn.text
    body = turn.json()
    assert body["trace"]["graded_node"] == start["expected_node"]
    assert {"grade", "routing", "decision", "customer"} <= set(body["trace"])
    assert body["stats"]["turns"] == 1
    saved = store.load_session(PID, start["session_id"])
    assert saved["engine"] == "topic_graph" and saved["state"]["turn_no"] == 1


@pytest.mark.asyncio
async def test_chon_khach_theo_ma_tran_hoac_ngau_nhien_qua_api(tmp_store, fake_llm, http):
    _save_seed_tree(passed=True)
    chosen = {"behavior_style": "nong_tinh", "buying_intent": "san_sang_chot", "primary_objection": "gia"}
    r = await http.post("/api/scenario/coach/start", json={"project_id": PID, **chosen, "seed": 3})
    assert r.status_code == 200, r.text
    assert {k: r.json()["matrix"][k] for k in chosen} == chosen and r.json()["topic"] == "chinh_sach_gia"
    # cùng seed, cùng tham số → cùng một khách
    again = await http.post("/api/scenario/coach/start", json={"project_id": PID, **chosen, "seed": 3})
    assert again.json()["matrix"] == r.json()["matrix"]
    rnd = await http.post("/api/scenario/coach/start", json={"project_id": PID, "profile": "random"})
    assert rnd.status_code == 200 and set(rnd.json()["matrix"]) >= set(chosen)
    bad = await http.post("/api/scenario/coach/start", json={"project_id": PID, "behavior_style": "hung_hang"})
    assert bad.status_code == 400 and "behavior_style" in bad.json()["detail"]


@pytest.mark.asyncio
async def test_admin_xem_truoc_khach_sinh_tu_ma_tran(http):
    profiles = (await http.get("/api/scenario/coach/profiles")).json()
    assert [p["id"] for p in profiles["profiles"]] == ["de_dat", "nong_tinh", "phan_tich", "ca_tin", "random"]
    assert profiles["matrix"]["combinations"] == 36
    sample = (await http.get("/api/scenario/coach/personas", params={"n": 36, "seed": 5})).json()["personas"]
    assert len({p["id"] for p in sample}) == 36  # phủ đủ 36 tổ hợp


@pytest.mark.asyncio
async def test_evaluate_cham_cay_trong_kho_khong_tin_cay_client_gui(tmp_store, http):
    version = _save_seed_tree(passed=False)
    stored = store.load_tree(PID, version)
    fake = {**stored, "nodes": stored["nodes"][:1], "edges": []}  # cây khác hẳn, gửi kèm version thật
    r = await http.post("/api/scenario/evaluate", json={"tree": fake, "project_id": PID, "version": version})
    saved = store.load_report(PID, version)
    assert r.json() == saved and saved["passed"] is False
    expected = api.report_payload(evaluate(build_tree(), OBJECTION_TAXONOMY))["counts"]["blocker"]
    assert saved["counts"]["blocker"] == expected  # đúng số lỗi của cây trong kho, không phải cây gửi lên


@pytest.mark.asyncio
async def test_xem_truoc_khach_trung_voi_khach_se_gap(tmp_store, fake_llm, http):
    """Giao diện xem trước khách rồi mới bấm luyện — hai bên phải ra đúng một người."""
    _save_seed_tree(passed=True)
    choice = {"behavior_style": "random", "buying_intent": "dang_so_sanh", "primary_objection": "random", "seed": 42}
    preview = (await http.post("/api/scenario/coach/persona", json=choice)).json()
    assert preview["luat"] and preview["objection_labels"] and preview["opening_topic_label"]
    start = (await http.post("/api/scenario/coach/start", json={"project_id": PID, **choice})).json()
    assert start["matrix"] == preview["matrix"] and start["profile_ten"] == preview["ten"]
    assert fake_llm.calls == ["customer"]  # xem trước không gọi model


@pytest.mark.asyncio
async def test_luyen_bang_giong_noi_qua_dich_vu_stt(tmp_store, fake_llm, http, monkeypatch):
    _save_seed_tree(passed=True)
    start = (await http.post("/api/scenario/coach/start", json={"project_id": PID, "profile": "nong_tinh"})).json()
    sent = {}

    def fake_stt(data, settings, **kw):
        sent.update(data=data, **kw)
        return {"text": "Dạ đơn giá từ 52 triệu một mét vuông ạ", "model": "scribe_v2", "roundtrip_ms": 180,
                "provider": "elevenlabs"}

    monkeypatch.setattr(api, "transcribe_speech", fake_stt)
    r = await http.post("/api/scenario/coach/turn_audio", data={"project_id": PID, "session_id": start["session_id"]},
                        files={"turn_audio": ("turn.webm", b"webm-bytes", "audio/webm")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert sent["data"] == b"webm-bytes" and sent["content_type"] == "audio/webm"
    assert sent["word_timestamps"] is False
    assert body["transcript"]["text"].startswith("Dạ đơn giá")
    assert body["trace"]["sale_text"] == body["transcript"]["text"] and body["trace"]["sale_text_source"] == "elevenlabs"
    assert body["transcript"]["provider"] == "elevenlabs"


@pytest.mark.asyncio
async def test_stt_unavailable_thi_bao_503_va_goi_y_go_chu(tmp_store, fake_llm, http, monkeypatch):
    from src.services.elevenlabs_stt import STTUnavailableError

    _save_seed_tree(passed=True)
    start = (await http.post("/api/scenario/coach/start", json={"project_id": PID})).json()

    def down(*a, **k):
        raise STTUnavailableError("Dịch vụ nhận giọng nói chưa dùng được")

    monkeypatch.setattr(api, "transcribe_speech", down)
    r = await http.post("/api/scenario/coach/turn_audio", data={"project_id": PID, "session_id": start["session_id"]},
                        files={"turn_audio": ("turn.webm", b"x", "audio/webm")})
    assert r.status_code == 503 and "gõ câu trả lời" in r.json()["detail"]
    assert store.load_session(PID, start["session_id"])["turns"] == []  # lượt không bị ghi khi chưa nghe được


async def _finished_build(http, project_id):
    for _ in range(300):
        job = (await http.get(f"/api/scenario/build/jobs/{project_id}")).json()["job"]
        if job and job["status"] in ("succeeded", "failed"):
            return job
        await asyncio.sleep(0.01)
    pytest.fail("Build worker did not finish")


def _build_result(tree):
    return SimpleNamespace(tree=tree, results=evaluate(tree, OBJECTION_TAXONOMY),
                           attempts=[], errors=[], latency_ms=50, usage={})


@pytest.mark.asyncio
async def test_build_job_survives_client_leaving_and_keeps_snapshot(tmp_store, http, monkeypatch):
    entered, release = Event(), Event()
    tree = build_tree()
    calls = []

    def generate(*args, **kwargs):
        calls.append(kwargs["project_id"])
        entered.set()
        assert release.wait(10), "Test did not release worker"
        return _build_result(tree)

    monkeypatch.setattr(api, "build_tree_from_claims", generate)
    req = api.BuildRequest(claims=tree.claims, project_id=PID, documents={"input.txt": "Original"})
    first = api.api_start_build_job(req, SimpleNamespace(state=SimpleNamespace()))["job"]
    try:
        assert await asyncio.to_thread(entered.wait, 2)
        req.documents["input.txt"] = "Changed after acceptance"
        assert (await http.get(f"/api/scenario/build/jobs/{PID}")).json()["job"]["status"] == "running"
        body = {"claims": [c.model_dump(mode="json") for c in tree.claims], "project_id": PID}
        assert (await http.post("/api/scenario/build/jobs", json=body)).status_code == 409
        body["project_id"] = "other"
        queued = await http.post("/api/scenario/build/jobs", json=body)
        assert queued.status_code == 202  # Response arrives while first worker is still blocked.
        assert queued.json()["job"]["status"] == "queued"
        assert calls == [PID]
        assert (await http.get("/api/scenario/build/jobs/missing")).json() == {"job": None}
    finally:
        release.set()
    # Poll from a fresh connection; neither request owns the worker lifetime.
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as returning:
        done = await _finished_build(returning, PID)
        assert done["status"] == "succeeded" and done["id"] == first["id"]
        assert store.load_project(PID)["documents"] == {"input.txt": "Original"}
        result = done["result"]
        assert store.load_tree(PID, result["version"]) == result["tree"]
        assert store.load_report(PID, result["version"]) == result["report"]
        assert (await _finished_build(returning, "other"))["status"] == "succeeded"
    assert calls == [PID, "other"]


@pytest.mark.asyncio
async def test_build_job_failure_is_visible_and_can_retry(tmp_store, http, monkeypatch):
    tree = build_tree()
    body = {"claims": [c.model_dump(mode="json") for c in tree.claims], "project_id": PID}
    empty = await http.post("/api/scenario/build/jobs", json={"claims": [], "project_id": PID})
    assert empty.status_code == 400
    assert (await http.get(f"/api/scenario/build/jobs/{PID}")).json()["job"] is None

    def fail(*args, **kwargs):
        raise api.LLMNotConfiguredError("No test model configured")

    monkeypatch.setattr(api, "build_tree_from_claims", fail)
    started = await http.post("/api/scenario/build/jobs", json=body)
    assert started.status_code == 202
    failed = await _finished_build(http, PID)
    assert failed["status"] == "failed" and failed["result"] is None
    assert "No test model configured" in failed["error"]
    assert store.load_project(PID) is None
    monkeypatch.setattr(api, "build_tree_from_claims", lambda *a, **kw: _build_result(tree))
    retried = await http.post("/api/scenario/build/jobs", json=body)
    assert retried.status_code == 202 and retried.json()["job"]["id"] != failed["id"]
    assert (await _finished_build(http, PID))["status"] == "succeeded"
