"""Ghi âm từng lượt nói của sale trong phòng gọi, lưu trong MinIO (`session_turns.audio_path`),
và bản MP3 cả cuộc gọi (sale + giọng khách AI) ghép lại sau khi phiên kết thúc."""

import io
import subprocess
import tempfile
import wave
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.db.models import PracticeSession, SessionTurn, User
from backend.services import lead, storage, trainee
from backend.services.admin import ConflictError, InvalidInputError, NotFoundError, UnavailableError
from backend.services.auth import AuthError

# content-type MediaRecorder/trình duyệt gửi → (đuôi file, cách nhận ra từ vài byte đầu)
AUDIO_TYPES = {
    "audio/webm": (".webm", lambda b: b.startswith(b"\x1a\x45\xdf\xa3")),
    "audio/ogg": (".ogg", lambda b: b.startswith(b"OggS")),
    "audio/mp4": (".m4a", lambda b: b[4:8] == b"ftyp"),
    "audio/mpeg": (".mp3", lambda b: b.startswith(b"ID3") or b[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")),
    "audio/wav": (".wav", lambda b: b.startswith(b"RIFF") and b[8:12] == b"WAVE"),
}
CONTENT_TYPES = {ext: content_type for content_type, (ext, _) in AUDIO_TYPES.items()}


def save_turn_audio(db: Session, me: User, session_id: int, turn_no: int, data: bytes, content_type: str) -> None:
    session = trainee._own_session(db, me, session_id)
    if session.channel != "voice":
        raise InvalidInputError("Chỉ phiên gọi điện mới lưu ghi âm")
    if not (session.settings or {}).get("media_consent", {}).get("audio"):
        raise InvalidInputError("Phiên chưa có đồng ý lưu ghi âm")
    turn = db.get(SessionTurn, (session_id, turn_no))
    if turn is None or turn.tenant_id != me.tenant_id or turn.speaker != "sale":
        raise NotFoundError("Không tìm thấy lượt nói của bạn trong phiên này")
    if not data or len(data) > get_settings().max_audio_mb * 1024 * 1024:
        raise InvalidInputError(f"Ghi âm rỗng hoặc vượt {get_settings().max_audio_mb:.0f} MB")
    base = content_type.split(";")[0].strip().lower().replace("audio/x-wav", "audio/wav")
    if base not in AUDIO_TYPES or not AUDIO_TYPES[base][1](data[:16]):
        raise InvalidInputError("Ghi âm phải là WebM, Ogg, MP4, MP3 hoặc WAV")
    key = storage.key_for("audio", me.tenant_id, f"{session_id}/{turn_no}{AUDIO_TYPES[base][0]}")
    old = turn.audio_path
    try:
        storage.get_storage().put(key, data, base)
    except storage.StorageUnavailableError as exc:
        raise UnavailableError("Kho lưu trữ file chưa sẵn sàng; ghi âm lượt này chưa được lưu") from exc
    turn.audio_path = key
    db.commit()
    if old and old != key:  # thu lại bằng định dạng khác: bỏ bản cũ
        storage.delete_quietly(old)


def _turn_audio(db: Session, session: PracticeSession, turn_no: int) -> tuple[bytes, str]:
    turn = db.get(SessionTurn, (session.id, turn_no))
    key = storage.managed_key(turn.audio_path if turn and turn.tenant_id == session.tenant_id else None)
    if not key:
        raise NotFoundError("Lượt này không có ghi âm")
    try:
        data = storage.get_storage().get(key)
    except storage.ObjectNotFoundError as exc:
        raise NotFoundError("Không còn ghi âm trong kho lưu trữ") from exc
    except storage.StorageUnavailableError as exc:
        raise UnavailableError("Kho lưu trữ file chưa sẵn sàng; thử lại sau") from exc
    return data, CONTENT_TYPES.get(key[key.rfind("."):], "application/octet-stream")


def lead_turn_audio(db: Session, me: User, session_id: int, turn_no: int) -> tuple[bytes, str]:
    return _turn_audio(db, lead._team_session(db, me, session_id), turn_no)


def trainee_turn_audio(db: Session, me: User, session_id: int, turn_no: int) -> tuple[bytes, str]:
    """Sale nghe lại ghi âm của chính lượt nói mình trong phiên của mình."""
    return _turn_audio(db, trainee._own_session(db, me, session_id), turn_no)


RATE = 24_000  # PCM 16-bit mono khi ghép, bằng tần số TTS trả về
GAP = b"\x00\x00" * (RATE * 2 // 5)  # 0,4 giây lặng giữa hai lượt


def _speech_chunks(text: str) -> list[str]:
    """Chia câu khách như `speechChunks` ở frontend (≤ 800 ký tự) để dùng lại cache TTS đã phát."""
    chunks, rest = [], text.strip()
    while rest:
        end = min(800, len(rest))
        if end < len(rest):
            space = rest.rfind(" ", 0, end + 1)
            if space > 0:
                end = space
        chunks.append(rest[:end])
        rest = rest[end:].lstrip()
    return chunks


def _join_wav(parts: list[bytes]) -> bytes:
    if len(parts) == 1:
        return parts[0]
    out = io.BytesIO()
    with wave.open(out, "wb") as joined:
        for i, part in enumerate(parts):
            with wave.open(io.BytesIO(part), "rb") as chunk:
                if i == 0:
                    joined.setparams(chunk.getparams())
                elif chunk.getparams()[:3] != joined.getparams()[:3]:
                    raise wave.Error("TTS trả về định dạng khác nhau")
                joined.writeframes(chunk.readframes(chunk.getnframes()))
    return out.getvalue()


def _save_customer_audio(db: Session, session: PracticeSession, turn: SessionTurn) -> None:
    """Lưu giọng khách AI của lượt vào MinIO; TTS có cache nên câu vừa phát trong cuộc gọi không gọi lại model.
    Lỗi TTS/hạn mức chỉ bỏ lượt này khỏi bản ghi âm."""
    from backend.services.platform_usage import tenant_scope
    from src.services.tts import TTSUnavailableError, synthesize, voice_profile

    voice, tone = voice_profile(session.persona)  # cùng giọng theo tính cách đã phát trong cuộc gọi
    # Cùng sắc thái đã phát trong cuộc gọi (cảm xúc khách lưu theo lượt) — trúng cache TTS, không gọi lại model
    expression = str((session.settings or {}).get("customer_expressions", {}).get(str(turn.turn_no), "neutral"))
    try:
        with tenant_scope(session.tenant_id):
            data = _join_wav([synthesize(chunk.strip(), voice, expression, tone) for chunk in _speech_chunks(turn.text)])
    except (TTSUnavailableError, AuthError, wave.Error, EOFError):
        return
    key = storage.key_for("audio", session.tenant_id, f"{session.id}/{turn.turn_no}.wav")
    try:
        storage.get_storage().put(key, data, "audio/wav")
    except storage.StorageUnavailableError as exc:
        raise UnavailableError("Kho lưu trữ file chưa sẵn sàng; thử lại sau") from exc
    turn.audio_path = key
    db.commit()


def _ffmpeg(args: list[str], data: bytes | None = None) -> bytes:
    from src.config import get_settings as voice_settings
    from src.services.audio_processor import AudioProcessingError, resolve_ffmpeg

    settings = voice_settings()
    try:
        binary = resolve_ffmpeg(settings.ffmpeg_binary)
        return subprocess.run([binary, "-hide_banner", "-loglevel", "error", *args], input=data,
                              capture_output=True, timeout=settings.ffmpeg_timeout_s, check=True).stdout
    except (AudioProcessingError, OSError) as exc:
        raise UnavailableError("Chưa có ffmpeg để ghép ghi âm cuộc gọi") from exc


def _recording(db: Session, session: PracticeSession) -> tuple[bytes, int]:
    """MP3 cả cuộc gọi theo thứ tự lượt; trả kèm số lượt không có tiếng (lưu lỗi, TTS lỗi, file hỏng)."""
    if session.channel != "voice":
        raise NotFoundError("Phiên nhắn tin không có ghi âm cuộc gọi")
    if session.status == "in_progress":
        raise ConflictError("Ghi âm cuộc gọi có sau khi phiên kết thúc")
    if not (session.settings or {}).get("media_consent", {}).get("audio"):
        raise NotFoundError("Phiên không có đồng ý lưu ghi âm")
    turns = list(db.scalars(select(SessionTurn).where(
        SessionTurn.tenant_id == session.tenant_id, SessionTurn.session_id == session.id).order_by(SessionTurn.turn_no)))
    if not any(t.speaker == "sale" and t.audio_path for t in turns):
        raise NotFoundError("Phiên chưa có ghi âm lượt nói nào")
    pcm, missing = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for turn in turns:
            if not turn.text.strip():
                continue
            if turn.speaker == "customer" and not turn.audio_path:
                _save_customer_audio(db, session, turn)
            key = storage.managed_key(turn.audio_path)
            try:
                if not key:
                    raise storage.ObjectNotFoundError(turn.turn_no)
                path = Path(tmp, f"{turn.turn_no}{key[key.rfind('.'):]}")
                path.write_bytes(storage.get_storage().get(key))
                decoded = _ffmpeg(["-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"])
            except (storage.ObjectNotFoundError, subprocess.SubprocessError):
                decoded = b""
            except storage.StorageUnavailableError as exc:
                raise UnavailableError("Kho lưu trữ file chưa sẵn sàng; thử lại sau") from exc
            if decoded:
                pcm.append(decoded + GAP)
            else:
                missing += 1
    if not pcm:
        raise NotFoundError("Không đọc được ghi âm nào của phiên này")
    try:
        mp3 = _ffmpeg(["-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
                       "-c:a", "libmp3lame", "-b:a", "64k", "-f", "mp3", "pipe:1"], b"".join(pcm))
    except subprocess.SubprocessError as exc:
        raise UnavailableError("Chưa ghép được ghi âm cuộc gọi; thử lại sau") from exc
    return mp3, missing


def lead_recording(db: Session, me: User, session_id: int) -> tuple[bytes, int]:
    return _recording(db, lead._team_session(db, me, session_id))


def trainee_recording(db: Session, me: User, session_id: int) -> tuple[bytes, int]:
    """Sale nghe/tải lại cả cuộc gọi của chính mình."""
    return _recording(db, trainee._own_session(db, me, session_id))
