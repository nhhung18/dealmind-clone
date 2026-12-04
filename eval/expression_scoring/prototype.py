"""Prototype chấm thể hiện qua camera của Sale — CHỈ để nghiên cứu, không nối vào điểm phiên (affects_score=false).

Ba tiêu chí là hành vi quan sát được, không suy luận cảm xúc, mức tự tin hay tâm lý:
    huong_nhin   — tỷ lệ khung hướng đầu/mắt về phía màn hình (proxy, không phải đo giao tiếp mắt thật)
    mo_dau_ket   — có nụ cười ở lượt mở đầu và lượt chốt; mặt bình thường ở lượt khác không bị trừ
    on_dinh      — lượt đáp lời khách phản đối không có hạ chân mày kéo dài hay đầu dao động mạnh,
                   so với chính lượt bình thường của người đó
Mọi ngưỡng so với đường nền của chính người/camera trong phiên (mức A). Dữ liệu không đủ chất lượng thì trả
"khong_du_du_lieu" và không chấm — không bao giờ trừ điểm vì camera tắt, thiếu sáng hay không đồng ý.

Mức A: mẫu từng khung (blendshape MediaPipe + hướng đầu) — vision_processor có thể giữ thêm khi tóm tắt, không lưu ảnh.
Mức B: tóm tắt từng lượt đang lưu ở SessionTurn.vision — chạy được trên phiên thật ngay, nhưng ngưỡng tuyệt đối
(25°/20°, nụ cười ≥ 0,5) nên lệch theo vị trí camera; dùng để so với mức A.
"""

from __future__ import annotations

from statistics import mean, median

from pydantic import BaseModel, ConfigDict, Field

# Trọng số trong khối "Thể hiện qua video"; khối đề xuất tối đa 10% điểm phiên (xem docs/eval/expression-scoring.md).
WEIGHTS = {"huong_nhin": 0.4, "mo_dau_ket": 0.3, "on_dinh": 0.3}
BLOCK_SHARE = 0.10
MIN_SAMPLES, MIN_TURNS, MIN_PRESENCE = 40, 3, 0.7
YAW_BAND, PITCH_BAND, EYE_BAND = 12.0, 10.0, 0.35  # lệch khỏi đường nền vẫn tính là nhìn về phía màn hình
CALIBRATION_LIMIT = (20.0, 25.0)  # đường nền quá lệch: có thể người đó không nhìn màn hình phần lớn thời gian
LONG_AWAY_MS = 3000
PRESSURE_EXPRESSIONS = {"skeptical", "angry", "confused"}


class Sample(BaseModel):
    model_config = ConfigDict(extra="forbid")
    timestamp_ms: int = Field(ge=0)
    face: bool
    yaw: float | None = None
    pitch: float | None = None
    blendshapes: dict[str, float] = {}


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turn_no: int
    pressure: bool = False  # khách vừa phản đối/hoài nghi/khó chịu (customer_expressions của phiên)
    samples: list[Sample]


def _bs(sample: Sample, name: str) -> float:
    return mean((sample.blendshapes.get(name + "Left", 0.0), sample.blendshapes.get(name + "Right", 0.0)))


def eye_direction(sample: Sample) -> tuple[float, float]:
    """(ngang, dọc) từ eyeLook*: dương = nhìn sang trái người ngồi / lên trên."""
    b = sample.blendshapes
    horizontal = (b.get("eyeLookOutLeft", 0) - b.get("eyeLookInLeft", 0) + b.get("eyeLookInRight", 0)
                  - b.get("eyeLookOutRight", 0)) / 2
    return horizontal, _bs(sample, "eyeLookUp") - _bs(sample, "eyeLookDown")


def _band(ratio: float, low: float, high: float) -> int:
    return round(100 * min(1.0, max(0.0, (ratio - low) / (high - low))))


def _block(criteria: dict[str, int | None]) -> int | None:
    used = {k: WEIGHTS[k] for k, v in criteria.items() if v is not None}
    if not used:
        return None
    return round(sum(criteria[k] * w for k, w in used.items()) / sum(used.values()))


def _result(status: str, criteria: dict, notes: list[str], quality: dict) -> dict:
    block = _block(criteria) if status == "ok" else None
    return {"status": status, "criteria": criteria, "block_score": block, "block_share": BLOCK_SHARE,
            "rubric_points_of_100": None if block is None else round(block * BLOCK_SHARE, 1),
            "notes": notes, "quality": quality, "affects_score": False}


def score_samples(turns: list[Turn]) -> dict:
    """Mức A: hiệu chỉnh theo đường nền của chính phiên."""
    samples = [s for t in turns for s in t.samples]
    faces = [s for s in samples if s.face and s.yaw is not None and s.pitch is not None]
    presence = len(faces) / len(samples) if samples else 0.0
    quality = {"samples": len(samples), "turns": sum(1 for t in turns if t.samples), "face_presence": round(presence, 3)}
    empty = dict.fromkeys(WEIGHTS)
    if len(samples) < MIN_SAMPLES or quality["turns"] < MIN_TURNS or presence < MIN_PRESENCE:
        return _result("khong_du_du_lieu", empty, ["Không đủ khung hình rõ mặt để chấm; không trừ điểm."], quality)

    # Đường nền hướng nhìn: trung vị các khung trong vùng hợp lý quanh camera, để người cúi đọc ghi chú phần lớn
    # thời gian không biến tư thế đọc thành "nhìn màn hình". Production nên đo 2 giây nhìn khách ở bước kiểm tra camera.
    screen = [s for s in faces if abs(s.yaw) <= CALIBRATION_LIMIT[0] and abs(s.pitch) <= CALIBRATION_LIMIT[1]]
    calibrated = len(screen) >= 0.3 * len(faces)
    base = screen if calibrated else faces
    yaw0, pitch0 = median(s.yaw for s in base), median(s.pitch for s in base)
    eyes = [eye_direction(s) for s in base]
    h0, v0 = median(e[0] for e in eyes), median(e[1] for e in eyes)
    smile0, brow0 = median(_bs(s, "mouthSmile") for s in faces), median(_bs(s, "browDown") for s in faces)
    quality |= {"baseline_yaw": round(yaw0, 1), "baseline_pitch": round(pitch0, 1)}
    notes: list[str] = []

    def toward(s: Sample) -> bool:
        h, v = eye_direction(s)
        return (s.face and s.yaw is not None and abs(s.yaw - yaw0) <= YAW_BAND and abs(s.pitch - pitch0) <= PITCH_BAND
                and max(abs(h - h0), abs(v - v0)) <= EYE_BAND)

    criteria: dict[str, int | None] = dict(empty)
    if calibrated:
        ratio = mean(toward(s) for s in faces)
        criteria["huong_nhin"] = _band(ratio, 0.2, 0.6)
        long_away = 0
        for t in turns:
            start = None
            for s in t.samples + [None]:
                if s is not None and not toward(s):
                    start = s.timestamp_ms if start is None else start
                    end = s.timestamp_ms
                elif start is not None:
                    long_away += end - start >= LONG_AWAY_MS
                    start = None
        quality["toward_ratio"] = round(ratio, 3)
        if long_away:
            notes.append(f"{long_away} đoạn nhìn ra khỏi màn hình liên tục từ {LONG_AWAY_MS // 1000} giây trở lên.")
    else:
        notes.append("Hướng đầu trung bình lệch xa camera; không đủ căn cứ chấm hướng nhìn.")

    spoken = [t for t in turns if any(s.face for s in t.samples)]
    key = {spoken[0].turn_no, spoken[-1].turn_no}
    smiled = 0
    for t in spoken:
        if t.turn_no in key:
            face = [s for s in t.samples if s.face]
            smiled += mean(_bs(s, "mouthSmile") >= max(0.35, smile0 + 0.2) for s in face) >= 0.2
    criteria["mo_dau_ket"] = round(100 * smiled / len(key))

    def jitter(t: Turn) -> float:
        """Dao động đầu giữa hai khung liền nhau cùng nhìn màn hình; cú liếc đi/về có chủ đích không tính."""
        steps = [abs(b.yaw - a.yaw) + abs(b.pitch - a.pitch) for a, b in zip(t.samples, t.samples[1:])
                 if toward(a) and toward(b)]
        return median(steps) if steps else 0.0

    def brow_episode(t: Turn) -> bool:
        run = 0
        for s in t.samples:
            run = run + 1 if s.face and _bs(s, "browDown") >= max(0.5, brow0 + 0.25) else 0
            if run >= 2:
                return True
        return False

    pressure = [t for t in spoken if t.pressure]
    calm = [jitter(t) for t in spoken if not t.pressure]
    if pressure and calm:
        calm_jitter = median(calm)
        stable = [not brow_episode(t) and jitter(t) <= max(4.0, 2 * calm_jitter) for t in pressure]
        criteria["on_dinh"] = round(100 * mean(stable))
        quality["pressure_turns"] = len(pressure)
    else:
        notes.append("Không có lượt đáp lời khách phản đối có camera; bỏ tiêu chí ổn định.")
    return _result("ok", criteria, notes, quality)


def score_stored(turns: list[dict], customer_expressions: dict[str, str]) -> dict:
    """Mức B: từ SessionTurn.vision đang lưu (lượt Sale). Không có đường nền nên dùng ngưỡng tuyệt đối của production.

    turns: [{"turn_no", "vision"}] của lượt Sale; customer_expressions: settings["customer_expressions"] của phiên.
    """
    observed = [t for t in turns if (t.get("vision") or {}).get("status") in ("ok", "no_face_detected")]
    presence = mean((t["vision"].get("face_presence_ratio") or 0.0) for t in observed) if observed else 0.0
    quality = {"turns": len(observed), "face_presence": round(presence, 3)}
    empty = dict.fromkeys(WEIGHTS)
    if len(observed) < MIN_TURNS or presence < MIN_PRESENCE:
        return _result("khong_du_du_lieu", empty, ["Không đủ lượt có mặt rõ để chấm; không trừ điểm."], quality)
    ok = [t for t in observed if t["vision"]["status"] == "ok"]
    criteria: dict[str, int | None] = dict(empty)
    away = [t["vision"]["looking_away_ratio"] for t in ok if t["vision"].get("looking_away_ratio") is not None]
    if away:
        criteria["huong_nhin"] = _band(1 - mean(away), 0.2, 0.6)
    key = [ok[0], ok[-1]] if len(ok) > 1 else ok
    criteria["mo_dau_ket"] = round(100 * mean((t["vision"].get("friendly_ratio") or 0) >= 0.2 for t in key))
    pressure = [t for t in ok if customer_expressions.get(str(t["turn_no"] - 1)) in PRESSURE_EXPRESSIONS]
    if pressure:
        criteria["on_dinh"] = round(100 * mean(
            not any(m.get("trigger") == "browDown" for m in t["vision"].get("negative_moments") or []) for t in pressure))
    return _result("ok", criteria, ["Mức B: ngưỡng tuyệt đối, chưa hiệu chỉnh theo camera."], quality)
