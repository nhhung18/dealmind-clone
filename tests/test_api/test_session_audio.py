"""Ghi âm lượt sale trong phòng gọi: sale tải lên vào MinIO, trưởng nhóm nghe lại."""

import pytest

from backend.db import models as m
from backend.db.base import get_db
from backend.main import app
from backend.services import storage
from tests.test_api.test_admin_users import _user
from tests.test_api.test_lead import _session, make_org

WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 60


@pytest.fixture
def org(db, memory_storage):
    data = make_org(db)
    app.dependency_overrides[get_db] = lambda: db
    data.store = memory_storage
    data.call = _session(db, data, data.minh, {"need": 70, "objection": 60, "close": 50, "attitude": 80})
    data.call.channel = "voice"
    data.call.settings = {**(data.call.settings or {}), "media_consent": {"audio": True, "image": True}}
    db.commit()
    yield data
    app.dependency_overrides.clear()


def upload(client, org, turn_no=2, data=WEBM, content_type="audio/webm;codecs=opus", headers=None):
    return client.post(f"/api/v1/trainee/practice-chat/{org.call.id}/turns/{turn_no}/audio",
                       headers=headers or org.minh_headers, files={"audio": ("turn.webm", data, content_type)})


@pytest.mark.asyncio
async def test_sale_uploads_turn_audio_and_lead_plays_it_back(client, org):
    assert (await upload(client, org)).status_code == 204
    turn = org.db.get(m.SessionTurn, (org.call.id, 2))
    assert turn.audio_path == storage.key_for("audio", org.tenant, f"{org.call.id}/2.webm")
    assert org.store.objects[turn.audio_path] == (WEBM, "audio/webm")

    lead_url = f"/api/v1/lead/sessions/{org.call.id}/turns/2/audio"
    res = await client.get(lead_url, headers=org.headers)
    assert res.status_code == 200 and res.content == WEBM
    assert res.headers["content-type"] == "audio/webm"
    detail = (await client.get(f"/api/v1/lead/sessions/{org.call.id}", headers=org.headers)).json()
    assert [t["has_audio"] for t in detail["turns"]] == [False, True]
    # Lead nhóm khác, tenant khác và chính sale đều không nghe qua route của lead.
    assert (await client.get(lead_url, headers=org.lead2_headers)).status_code == 404
    assert (await client.get(lead_url, headers=org.outsider_headers)).status_code in (403, 404)
    assert (await client.get(lead_url, headers=org.minh_headers)).status_code == 403
    assert (await client.get(f"/api/v1/lead/sessions/{org.call.id}/turns/1/audio",
                             headers=org.headers)).status_code == 404

    # Thu lại bằng định dạng khác thay bản cũ, không để object mồ côi.
    wav = b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 40
    assert (await upload(client, org, data=wav, content_type="audio/wav")).status_code == 204
    assert list(org.store.objects) == [storage.key_for("audio", org.tenant, f"{org.call.id}/2.wav")]


@pytest.mark.asyncio
async def test_sale_plays_back_own_turn_audio(client, org):
    assert (await upload(client, org)).status_code == 204
    own_url = f"/api/v1/trainee/sessions/{org.call.id}/turns/2/audio"
    res = await client.get(own_url, headers=org.minh_headers)
    assert res.status_code == 200 and res.content == WEBM
    assert res.headers["content-type"] == "audio/webm"
    detail = (await client.get(f"/api/v1/trainee/sessions/{org.call.id}", headers=org.minh_headers)).json()
    assert [t["has_audio"] for t in detail["turns"]] == [False, True]
    # Sale khác, lead và lượt không có ghi âm đều không nghe qua route của sale.
    _, other_headers = _user(org.db, org.tenant, "trainee", "khac")
    assert (await client.get(own_url, headers=other_headers)).status_code == 404
    assert (await client.get(own_url, headers=org.headers)).status_code == 403  # lead: chặn ở cổng vai trò
    assert (await client.get(f"/api/v1/trainee/sessions/{org.call.id}/turns/1/audio",
                             headers=org.minh_headers)).status_code == 404


@pytest.mark.asyncio
async def test_turn_audio_upload_is_validated(client, org):
    assert (await upload(client, org, turn_no=1)).status_code == 404  # lượt của khách
    assert (await upload(client, org, turn_no=9)).status_code == 404
    assert (await upload(client, org, data=b"not audio")).status_code == 422
    assert (await upload(client, org, content_type="text/plain")).status_code == 422
    assert (await upload(client, org, data=b"")).status_code == 422
    _, other = _user(org.db, org.tenant, "trainee", "khac")
    assert (await upload(client, org, headers=other)).status_code == 404  # phiên của người khác
    assert (await upload(client, org, headers=org.headers)).status_code == 403  # lead
    org.call.channel = "chat"
    org.db.commit()
    assert (await upload(client, org)).status_code == 422
    assert not org.store.objects


@pytest.mark.asyncio
async def test_storage_outage_does_not_mark_turn_as_recorded(client, org, monkeypatch):
    class Down:
        def put(self, *args):
            raise storage.StorageUnavailableError("down")

    monkeypatch.setattr(storage, "get_storage", lambda: Down())
    assert (await upload(client, org)).status_code == 503
    assert org.db.get(m.SessionTurn, (org.call.id, 2)).audio_path is None


def _wav(seconds=0.3, rate=16_000):
    import io
    import wave
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x10\x00" * int(seconds * rate))
    return buf.getvalue()


@pytest.mark.asyncio
async def test_call_recording_mp3_joins_sale_and_customer_voice(client, org, monkeypatch):
    from src.services import tts

    spoken = []
    monkeypatch.setattr(tts, "synthesize",
                        lambda text, voice, expression="neutral", tone="": spoken.append((text, expression)) or _wav(rate=24_000))
    # Bản ghi âm cả cuộc gọi đọc lượt khách bằng đúng cảm xúc đã lưu của lượt đó
    org.call.settings = {**(org.call.settings or {}), "customer_expressions": {"1": "skeptical"}}
    org.db.commit()
    assert (await upload(client, org, data=_wav(), content_type="audio/wav")).status_code == 204
    own = f"/api/v1/trainee/sessions/{org.call.id}/recording"
    res = await client.get(own, headers=org.minh_headers)
    assert res.status_code == 200 and res.headers["content-type"] == "audio/mpeg"
    assert res.content[:3] == b"ID3" or res.content[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")
    assert res.headers["x-recording-missing-turns"] == "0" and spoken == [("Giá bao nhiêu em?", "skeptical")]
    # Giọng khách lưu theo lượt (retention ghi âm hiện có xoá cùng), lần sau không gọi TTS lại.
    customer = org.db.get(m.SessionTurn, (org.call.id, 1))
    assert customer.audio_path == storage.key_for("audio", org.tenant, f"{org.call.id}/1.wav")
    lead_url = f"/api/v1/lead/sessions/{org.call.id}/recording"
    assert (await client.get(lead_url, headers=org.headers)).status_code == 200 and len(spoken) == 1
    assert (await client.get(lead_url, headers=org.lead2_headers)).status_code == 404
    assert (await client.get(lead_url, headers=org.outsider_headers)).status_code in (403, 404)
    _, other = _user(org.db, org.tenant, "trainee", "khac")
    assert (await client.get(own, headers=other)).status_code == 404


@pytest.mark.asyncio
async def test_call_recording_requires_ended_consented_voice_session(client, org, monkeypatch):
    from src.services import tts

    def down(text, voice, expression="neutral", tone=""):
        raise tts.TTSUnavailableError("down")

    monkeypatch.setattr(tts, "synthesize", down)
    url = f"/api/v1/trainee/sessions/{org.call.id}/recording"
    assert (await client.get(url, headers=org.minh_headers)).status_code == 404  # chưa có ghi âm sale
    assert (await upload(client, org, data=_wav(), content_type="audio/wav")).status_code == 204
    res = await client.get(url, headers=org.minh_headers)
    assert res.status_code == 200 and res.headers["x-recording-missing-turns"] == "1"  # TTS lỗi: thiếu lượt khách
    assert org.db.get(m.SessionTurn, (org.call.id, 1)).audio_path is None
    org.call.status, org.call.ended_at = "in_progress", None
    org.db.commit()
    assert (await client.get(url, headers=org.minh_headers)).status_code == 409
    org.call.status, org.call.ended_at = "completed", org.call.started_at
    org.call.settings = {**org.call.settings, "media_consent": {"audio": False}}
    org.db.commit()
    assert (await client.get(url, headers=org.minh_headers)).status_code == 404
