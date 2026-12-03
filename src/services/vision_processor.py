"""Phân tích khuôn mặt Sale trên CPU server, SAU cuộc gọi — MediaPipe Face Landmarker (Python).

Cấu hình theo mẫu Face Landmarker của google-ai-edge/mediapipe-samples-web: chế độ VIDEO (theo dõi khuôn
mặt giữa các khung nên nhanh và ổn định hơn chạy từng ảnh), một khuôn mặt, hệ số biểu cảm (blendshapes) và
ma trận biến đổi khuôn mặt để suy ra hướng đầu. Chạy CPU vì VM chỉ có CPU.

Trình duyệt chỉ chụp khung JPEG nén khi Sale nói và gửi lên sau mỗi lượt; server không phân tích trong lúc
gọi. Hậu kiểm (backend/services/vision_review.py) gọi `analyze_frames`, tóm tắt bằng `summarize`, rồi xoá
ảnh. Chỉ mô tả cử động khuôn mặt và hướng nhìn — không kết luận cảm xúc hay mức tự tin, không tính điểm.
"""
import math
import tempfile
from contextlib import contextmanager
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

BLENDSHAPES = ("mouthSmileLeft", "mouthSmileRight", "browDownLeft", "browDownRight",
               "mouthFrownLeft", "mouthFrownRight", "cheekSquintLeft", "cheekSquintRight")
MAX_FRAMES = 60  # mỗi lượt sale; trình duyệt tự giãn nhịp chụp khi lượt dài
MAX_TURN_MS = 120_000
YAW_AWAY, PITCH_AWAY = 25.0, 20.0  # độ — quay đầu quá mức này coi như nhìn ra ngoài khung hình
MODEL_INFO = {"detector": "FaceLandmarker", "device": "cpu", "mediapipe": "1.1.1", "running_mode": "VIDEO",
              "model_version": "float16/1"}


class Blendshapes(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    mouth_smile_left: float = Field(alias="mouthSmileLeft", ge=0, le=1)
    mouth_smile_right: float = Field(alias="mouthSmileRight", ge=0, le=1)
    brow_down_left: float = Field(alias="browDownLeft", ge=0, le=1)
    brow_down_right: float = Field(alias="browDownRight", ge=0, le=1)
    mouth_frown_left: float = Field(alias="mouthFrownLeft", ge=0, le=1)
    mouth_frown_right: float = Field(alias="mouthFrownRight", ge=0, le=1)
    cheek_squint_left: float = Field(alias="cheekSquintLeft", ge=0, le=1)
    cheek_squint_right: float = Field(alias="cheekSquintRight", ge=0, le=1)


class HeadPose(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    yaw: float = Field(ge=-180, le=180)  # quay trái/phải
    pitch: float = Field(ge=-180, le=180)  # cúi/ngẩng


class VisionSample(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    timestamp_ms: int = Field(ge=0, le=MAX_TURN_MS)
    blendshapes: Blendshapes | None
    head: HeadPose | None = None


class FaceObservations(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    duration_ms: int = Field(ge=0, le=MAX_TURN_MS)
    processing_ms: int = Field(ge=0)
    samples: list[VisionSample] = Field(max_length=MAX_FRAMES)
    reason: Literal["model_unavailable", "camera_unavailable"] | None = None

    @model_validator(mode="after")
    def ordered_timestamps(self):
        timestamps = [sample.timestamp_ms for sample in self.samples]
        if any(t > self.duration_ms for t in timestamps) or any(b <= a for a, b in zip(timestamps, timestamps[1:])):
            raise ValueError("Samples must increase in time and stay inside the clip")
        return self


def head_pose(matrix) -> HeadPose:
    """Yaw/pitch (độ) từ ma trận biến đổi khuôn mặt 4×4 của Face Landmarker — chỉ dùng phần xoay 3×3."""
    r = [[float(matrix[i][j]) for j in range(3)] for i in range(3)]
    pitch = math.degrees(math.atan2(r[2][1], r[2][2]))
    yaw = math.degrees(math.atan2(-r[2][0], math.hypot(r[2][1], r[2][2])))
    return HeadPose(yaw=round(yaw, 1), pitch=round(pitch, 1))


def looking_away(head: HeadPose | None) -> bool:
    return head is not None and (abs(head.yaw) > YAW_AWAY or abs(head.pitch) > PITCH_AWAY)


@contextmanager
def open_landmarker(model_path: str):
    """Một Face Landmarker cho cả phiên: chế độ VIDEO cần mốc thời gian tăng dần, người gọi cộng dồn giữa các lượt."""
    from mediapipe.tasks.python import BaseOptions, vision

    options = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=model_path, delegate=BaseOptions.Delegate.CPU),
        running_mode=vision.RunningMode.VIDEO, num_faces=1,
        output_face_blendshapes=True, output_facial_transformation_matrixes=True,
    )
    with vision.FaceLandmarker.create_from_options(options) as landmarker:
        yield landmarker


def analyze_frames(landmarker, frames: list[tuple[int, bytes]], duration_ms: int, offset_ms: int = 0) -> FaceObservations:
    """Chạy Face Landmarker trên các khung JPEG của một lượt. Ảnh chỉ nằm trong thư mục tạm của lần gọi này."""
    import mediapipe as mp

    samples: list[VisionSample] = []
    started = perf_counter()
    with tempfile.TemporaryDirectory(prefix="dm-vision-") as tmp:
        for index, (timestamp_ms, jpeg) in enumerate(frames[:MAX_FRAMES]):
            path = Path(tmp) / f"{index}.jpg"
            path.write_bytes(jpeg)
            result = landmarker.detect_for_video(mp.Image.create_from_file(str(path)), offset_ms + timestamp_ms)
            blendshapes = head = None
            if result.face_landmarks and result.face_blendshapes:
                scores = {c.category_name: float(c.score) for c in result.face_blendshapes[0]}
                if all(name in scores and math.isfinite(scores[name]) for name in BLENDSHAPES):
                    blendshapes = Blendshapes.model_validate({name: min(1.0, max(0.0, scores[name])) for name in BLENDSHAPES})
                if result.facial_transformation_matrixes:
                    head = head_pose(result.facial_transformation_matrixes[0])
            samples.append(VisionSample(timestamp_ms=timestamp_ms, blendshapes=blendshapes, head=head))
    return FaceObservations(duration_ms=duration_ms, processing_ms=round((perf_counter() - started) * 1000),
                            samples=samples)


def summarize(analysis: FaceObservations) -> dict:
    per = [sample for sample in analysis.samples if sample.blendshapes is not None]
    presence = len(per) / len(analysis.samples) if analysis.samples else 0.0
    result = {"status": "ok", "reason": None, "source": "mediapipe", "provider": "server_cpu",
              "measurement_origin": "server", "face_presence_ratio": round(presence, 3),
              "friendly_ratio": None, "frown_ratio": None, "looking_away_ratio": None, "blendshape_means": {},
              "valence_mean": None, "arousal_mean": None, "au_means": {}, "emotion_distribution": {},
              "dominant_emotion": None, "negative_moments": [], "processing_ms": analysis.processing_ms,
              "model": MODEL_INFO, "quality": None, "summary": ""}
    if analysis.duration_ms < 500 or not analysis.samples:
        reason = analysis.reason or ("turn_too_short" if analysis.duration_ms < 500 else "no_samples")
        result.update(status="vision_skipped", reason=reason,
                      summary="Chưa phân tích được khuôn mặt ở lượt này.")
        return result
    if not per or presence < 0.15:
        result.update(status="no_face_detected", reason="face_presence_too_low",
                      summary=f"Không thấy rõ khuôn mặt Sale (chỉ {presence:.0%} số khung hình); bỏ qua phân tích biểu cảm.")
        return result

    rows = [sample.blendshapes.model_dump(by_alias=True) for sample in per]
    brow = [mean((row["browDownLeft"], row["browDownRight"])) for row in rows]
    smiles = [mean((row["mouthSmileLeft"], row["mouthSmileRight"])) for row in rows]
    mouths = [mean((row["mouthFrownLeft"], row["mouthFrownRight"])) for row in rows]
    heads = [sample.head for sample in per if sample.head is not None]
    result.update(friendly_ratio=round(mean(value >= 0.5 for value in smiles), 3),
                  frown_ratio=round(mean(value >= 0.6 for value in brow), 3),
                  looking_away_ratio=round(mean(looking_away(h) for h in heads), 3) if heads else None,
                  blendshape_means={name: round(mean(row[name] for row in rows), 3) for name in BLENDSHAPES})
    baseline = median(brow)
    intervals = [b.timestamp_ms - a.timestamp_ms for a, b in zip(analysis.samples, analysis.samples[1:])]
    step = median(intervals) if intervals else 500
    groups: list[list[dict]] = []
    open_group: dict[str, list[dict]] = {}  # mỗi loại cử động là một chuỗi riêng, không nuốt lẫn nhau
    for i, sample in enumerate(per):
        candidates = []
        if brow[i] >= 0.6 and brow[i] - baseline >= 0.25:
            candidates.append((brow[i], "browDown", "hạ chân mày"))
        if mouths[i] >= 0.6:
            candidates.append((mouths[i], "mouthFrown", "hạ khóe miệng"))
        if looking_away(sample.head):
            away = min(1.0, max(abs(sample.head.yaw) / 45, abs(sample.head.pitch) / 35))
            candidates.append((away, "lookAway", "nhìn ra ngoài khung hình"))
        for score, trigger, label in candidates:
            moment = {"timestamp_ms": sample.timestamp_ms, "score": score, "trigger": trigger, "label": label}
            group = open_group.get(trigger)
            if group and sample.timestamp_ms - group[-1]["timestamp_ms"] <= 2 * step + 1:
                group.append(moment)
            else:
                open_group[trigger] = [moment]
                groups.append(open_group[trigger])
    moments = []
    for group in groups:
        if len(group) < 2:
            continue
        peak = max(group, key=lambda moment: moment["score"])
        moments.append({"start_ms": group[0]["timestamp_ms"],
                        "end_ms": min(analysis.duration_ms, round(group[-1]["timestamp_ms"] + step)),
                        "peak_ms": peak["timestamp_ms"], "trigger": peak["trigger"],
                        "label": peak["label"], "score": round(peak["score"], 3)})
    result["negative_moments"] = sorted(sorted(moments, key=lambda moment: -moment["score"])[:8],
                                        key=lambda moment: moment["start_ms"])
    away = "" if result["looking_away_ratio"] is None else f"; nhìn ra ngoài khung {result['looking_away_ratio']:.0%}"
    result["summary"] = (f"Mặt trong khung {presence:.0%} số khung hình; có biểu hiện cười {result['friendly_ratio']:.0%}; "
                         f"hạ chân mày {result['frown_ratio']:.0%}{away}. Chỉ mô tả cử động khuôn mặt, "
                         "không kết luận cảm xúc hoặc mức tự tin.")
    return result
