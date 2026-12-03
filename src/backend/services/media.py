"""Camera của phòng gọi: nhận khung hình của một lượt sale (đã đồng ý hình ảnh) để phân tích SAU cuộc gọi,
và lưu kết quả tóm tắt vào lượt. Khung hình chỉ nằm trên MinIO tới khi hậu kiểm phân tích xong rồi bị xoá."""
import io
import json
import math
import zipfile
from datetime import UTC, datetime

from sqlalchemy import select

from backend.db.models import PracticeSession, SessionTurn
from backend.services import storage
from backend.services.admin import InvalidInputError, NotFoundError, UnavailableError
from backend.services.trainee import _own_session


def vision_turn(db, actor, session_id, turn_no):
    if actor.role != "trainee":
        raise NotFoundError("Chức năng dành cho sale trong phiên của mình")
    session = _own_session(db, actor, session_id)
    if session.channel != "voice" or not (session.settings or {}).get("media_consent", {}).get("image"):
        raise InvalidInputError("Phiên chưa có đồng ý phân tích hình ảnh")
    if turn_no <= 0:
        raise InvalidInputError("Lượt nói không hợp lệ")
    turn = db.get(SessionTurn, (session_id, turn_no))
    if turn is None or turn.tenant_id != actor.tenant_id or turn.speaker != "sale":
        raise NotFoundError("Không tìm thấy lượt nói của sale trong phiên")
    return (session_id, turn_no)


ALLOWED = ("status", "summary", "reason", "source", "provider", "processing_ms", "model", "face_presence_ratio",
               "friendly_ratio", "frown_ratio", "valence_mean", "arousal_mean", "au_means",
           "emotion_distribution", "dominant_emotion", "blendshape_means", "measurement_origin", "negative_moments",
           "quality", "looking_away_ratio")


def _clean(value, depth=0):
    if depth > 4:
        return None
    if isinstance(value, str):
        return value[:2000]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if value is None or isinstance(value, (bool, int)):
        return value
    if isinstance(value, list):
        return [_clean(v, depth + 1) for v in value[:100]]
    if isinstance(value, dict):
        return {str(k)[:80]: _clean(v, depth + 1) for k, v in list(value.items())[:100]}
    return None


def analyzed(result: dict, **extra) -> dict:
    """Kết quả phân tích đã làm sạch để lưu vào `session_turns.vision` — luôn không tính điểm."""
    return {**{key: _clean(result[key]) for key in ALLOWED if key in result}, **extra,
            "analyzed_at": datetime.now(UTC).isoformat(), "affects_score": False}


def _locked_turn(db, actor, target):
    session_id, turn_no = target
    vision_turn(db, actor, session_id, turn_no)
    db.scalar(select(PracticeSession.id).where(PracticeSession.id == session_id,
        PracticeSession.tenant_id == actor.tenant_id).with_for_update())
    turn = db.get(SessionTurn, (session_id, turn_no))
    if turn is None or turn.tenant_id != actor.tenant_id or turn.speaker != "sale":
        raise NotFoundError("Lượt nói chưa được lưu; thử lại sau khi gửi lời sale")
    return turn


def save_vision(db, actor, target, result):
    turn = _locked_turn(db, actor, target)
    turn.vision = analyzed(result)
    db.commit()
    return turn.vision


def frames_key(tenant_id: str, session_id: int, turn_no: int) -> str:
    return storage.key_for("vision", tenant_id, f"{session_id}/{turn_no}.zip")


def save_frames(db, actor, target, duration_ms: int, frames: list[tuple[int, bytes]]) -> dict:
    """Đóng gói khung JPEG của một lượt thành một object; hậu kiểm phân tích sau khi kết thúc cuộc gọi rồi xoá.
    Gửi lại cùng lượt thì ghi đè. Không có khung nào (camera tắt giữa chừng) thì chỉ ghi nhận bỏ qua."""
    turn = _locked_turn(db, actor, target)
    if not frames:
        turn.vision = analyzed({"status": "vision_skipped", "reason": "no_samples", "source": "mediapipe",
                                "summary": "Không có khung hình nào ở lượt này."})
        db.commit()
        return turn.vision
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as bundle:  # JPEG đã nén, không nén thêm
        bundle.writestr("meta.json", json.dumps({"duration_ms": duration_ms, "timestamps": [t for t, _ in frames]}))
        for index, (_, jpeg) in enumerate(frames):
            bundle.writestr(f"{index:03d}.jpg", jpeg)
    key = frames_key(actor.tenant_id, target[0], target[1])
    try:
        storage.get_storage().put(key, buffer.getvalue(), "application/zip")
    except storage.StorageUnavailableError as exc:
        raise UnavailableError("Kho lưu trữ chưa sẵn sàng; khung hình lượt này bị bỏ qua") from exc
    turn.vision = {"status": "queued", "frames": len(frames), "duration_ms": duration_ms, "frames_key": key,
                   "summary": f"Đã gửi {len(frames)} khung hình; khuôn mặt được phân tích sau khi kết thúc cuộc gọi.",
                   "source": "mediapipe", "provider": "server_cpu", "uploaded_at": datetime.now(UTC).isoformat(),
                   "affects_score": False}
    db.commit()
    return {k: v for k, v in turn.vision.items() if k != "frames_key"}


def read_frames(data: bytes) -> tuple[int, list[tuple[int, bytes]]]:
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        meta = json.loads(bundle.read("meta.json"))
        frames = [(int(t), bundle.read(f"{i:03d}.jpg")) for i, t in enumerate(meta["timestamps"])]
    return int(meta["duration_ms"]), frames
