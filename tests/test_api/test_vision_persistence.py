"""Camera phòng gọi: khung hình lưu tạm theo lượt, phân tích trên CPU server SAU cuộc gọi rồi xoá; Agent ghi chú."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from backend.db import models as m
from backend.services import vision_review
from tests.test_api.test_lead import _session
from tests.test_api.test_lead import org as org
from tests.test_services.test_vision_processor import needs_mediapipe

FACE = (Path(__file__).resolve().parents[1] / "fixtures" / "face_small.jpg").read_bytes()


def upload(call, turn_no="2", frames=(FACE, FACE, FACE), timestamps=None):
    stamps = list(range(0, 500 * len(frames), 500)) if timestamps is None else timestamps
    data = {"session_id": str(call.id), "turn_no": turn_no,
            "meta": json.dumps({"duration_ms": 1500, "timestamps": stamps})}
    return data, [("frames", (f"{i}.jpg", jpeg, "image/jpeg")) for i, jpeg in enumerate(frames)]


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content=json.dumps(self.reply, ensure_ascii=False)))])


def voice_call(org):
    call = _session(org.db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70))
    call.channel = "voice"
    org.db.flush()
    return call


@needs_mediapipe
@pytest.mark.asyncio
async def test_frames_wait_for_the_end_of_call_then_cpu_analysis_deletes_them_and_agent_notes(client, org, memory_storage):
    call = voice_call(org)
    data, files = upload(call)
    assert (await client.post("/api/voice/vision", headers=org.minh_headers, data=data, files=files)).status_code == 422
    call.settings = {"media_consent": {"audio": True, "image": True}}
    org.db.flush()
    for headers in (org.headers, org.outsider_headers):
        assert (await client.post("/api/voice/vision", headers=headers, data=data, files=files)).status_code == 404
    assert (await client.post("/api/voice/vision", headers=org.minh_headers,
                              data={**data, "turn_no": "1"}, files=files)).status_code == 404  # lượt của khách
    saved = await client.post("/api/voice/vision", headers=org.minh_headers, data=data, files=files)
    assert saved.status_code == 200, saved.text
    assert saved.json()["status"] == "queued" and saved.json()["frames"] == 3 and "frames_key" not in saved.json()
    [key] = memory_storage.objects
    assert key.startswith("vision/")
    # Trong lúc gọi chưa phân tích gì: báo cáo chỉ thấy «đang chờ», không lộ khoá lưu trữ
    queued = await client.get(f"/api/v1/lead/sessions/{call.id}", headers=org.headers)
    turn = next(t for t in queued.json()["turns"] if t["turn_no"] == 2)["vision"]
    assert turn["status"] == "queued" and "frames_key" not in turn

    fake = FakeLLM({"tong_quan": "Bạn giữ nét mặt cởi mở khi báo giá.",
                    "ghi_chu": [{"luot": 2, "nhan_xet": "Bạn cười ở 100% số khung hình khi khách hỏi giá.",
                                 "goi_y": "Giữ nét mặt này khi chốt."},
                                {"luot": 2, "nhan_xet": "Bạn nhìn ra ngoài 73% thời gian.", "goi_y": "Nhìn camera."},
                                {"luot": 9, "nhan_xet": "Lượt không tồn tại.", "goi_y": "x"}]})
    with patch("src.scenario.llm_client.chat_client", return_value=fake):
        vision_review.run(org.db, org.tenant, call.id)
    assert memory_storage.objects == {}  # ảnh đã xoá ngay sau khi phân tích
    analyzed = org.db.get(m.SessionTurn, (call.id, 2)).vision
    assert analyzed["status"] == "ok" and analyzed["provider"] == "server_cpu" and analyzed["frames"] == 3
    assert analyzed["friendly_ratio"] == 1 and analyzed["affects_score"] is False
    review = (await client.get(f"/api/v1/lead/sessions/{call.id}", headers=org.headers)).json()["vision_review"]
    assert fake.calls == 1 and review["generated_by"] == "llm" and review["turns_analyzed"] == 1
    # Chỉ nhận ghi chú gắn lượt có thật và con số có trong dữ liệu đo («73%» là số bịa)
    assert [n["note"] for n in review["notes"]] == ["Bạn cười ở 100% số khung hình khi khách hỏi giá."]
    assert review["notes"][0]["kind"] == "smile"
    assert org.db.get(m.SessionScore, call.id).total_machine == 70  # camera không đụng tới điểm
    vision_review.run(org.db, org.tenant, call.id)  # gọi lại: không còn gì chờ, không gọi model lần nữa
    assert fake.calls == 1


@needs_mediapipe
@pytest.mark.asyncio
async def test_bad_uploads_are_rejected_and_agent_failure_falls_back_to_code_notes(client, org, memory_storage):
    call = voice_call(org)
    call.settings = {"media_consent": {"audio": True, "image": True}}
    org.db.flush()
    for frames, stamps in (((b"not a jpeg",), [0]), ((FACE, FACE), [0]), ((FACE, FACE), [500, 0]),
                           ((FACE[:2] + b"\x00" * 90_000,), [0])):
        data, files = upload(call, frames=frames, timestamps=stamps)
        assert (await client.post("/api/voice/vision", headers=org.minh_headers, data=data, files=files)).status_code == 422
    assert memory_storage.objects == {}
    data, files = upload(call, frames=(FACE,))
    assert (await client.post("/api/voice/vision", headers=org.minh_headers, data=data, files=files)).status_code == 200
    with patch("src.scenario.llm_client.chat_client", return_value=FakeLLM(RuntimeError("401"))):
        vision_review.run(org.db, org.tenant, call.id)
    review = org.db.get(m.PracticeSession, call.id).settings["vision_review"]
    assert review["generated_by"] == "code" and review["notes"]
    assert review["notes"][0]["turn_no"] == 2 and "Lượt 2" in review["notes"][0]["note"]
    assert memory_storage.objects == {}
