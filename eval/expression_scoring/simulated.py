"""Phiên MÔ PHỎNG cho prototype chấm thể hiện qua camera — không phải dữ liệu người thật.

Mỗi phiên 8 lượt Sale, 2 khung/giây như browser-vision.ts; lượt 3, 5, 6 là lượt đáp lời khách phản đối.
Số đo (độ, hệ số blendshape) chọn theo khoảng giá trị MediaPipe hay trả về, để kiểm logic và độ nhạy của tiêu chí,
không dùng để ước lượng độ chính xác trên người thật.
"""

from __future__ import annotations

import random

from eval.expression_scoring.prototype import Sample, Turn

PRESSURE_TURNS = {3, 5, 6}
ARCHETYPES = {
    "chu_dong": "Nhìn màn hình phần lớn thời gian, liếc ngắn khi nghĩ; cười khi chào và chốt; bình tĩnh khi bị phản đối.",
    "doc_kich_ban": "Cúi đọc ghi chú thành từng đoạn dài; ít cười.",
    "cang_khi_bi_phan_doi": "Bình thường, nhưng hạ chân mày kéo dài và đầu dao động ở lượt đáp phản đối.",
    "camera_lech": "Như chu_dong, nhưng camera rời đặt lệch (đầu quay 18°, ngẩng 22° so với camera).",
    "thieu_sang": "Như chu_dong, nhưng phòng tối: chỉ nhận ra mặt khoảng 45% khung.",
}


def _sample(rng: random.Random, t_ms: int, *, face: bool, yaw: float, pitch: float, smile: float = 0.08,
            brow: float = 0.1, look_down: float = 0.05, look_side: float = 0.0) -> Sample:
    if not face:
        return Sample(timestamp_ms=t_ms, face=False)
    n = lambda scale: rng.gauss(0, scale)  # noqa: E731 — nhiễu đo
    clip = lambda v: min(1.0, max(0.0, v))  # noqa: E731
    side_out, side_in = clip(look_side + n(0.03)), clip(look_side + n(0.03))
    blend = {"mouthSmileLeft": clip(smile + n(0.04)), "mouthSmileRight": clip(smile + n(0.04)),
             "browDownLeft": clip(brow + n(0.04)), "browDownRight": clip(brow + n(0.04)),
             "mouthFrownLeft": clip(0.05 + n(0.02)), "mouthFrownRight": clip(0.05 + n(0.02)),
             "cheekSquintLeft": clip(smile * 0.6 + n(0.03)), "cheekSquintRight": clip(smile * 0.6 + n(0.03)),
             "eyeLookDownLeft": clip(look_down + n(0.03)), "eyeLookDownRight": clip(look_down + n(0.03)),
             "eyeLookUpLeft": clip(0.03 + n(0.02)), "eyeLookUpRight": clip(0.03 + n(0.02)),
             "eyeLookOutLeft": side_out, "eyeLookInRight": side_in,
             "eyeLookInLeft": clip(0.03 + n(0.02)), "eyeLookOutRight": clip(0.03 + n(0.02))}
    return Sample(timestamp_ms=t_ms, face=True, yaw=round(yaw + n(1.5), 1), pitch=round(pitch + n(1.5), 1),
                  blendshapes={k: round(v, 3) for k, v in blend.items()})


def session(kind: str, seed: int = 7) -> list[Turn]:
    if kind not in ARCHETYPES:
        raise ValueError(kind)
    rng = random.Random(f"{kind}:{seed}")
    yaw0, pitch0 = (18.0, 22.0) if kind == "camera_lech" else (2.0, -4.0)
    turns = []
    for turn_no in range(1, 9):
        pressure = turn_no in PRESSURE_TURNS
        frames = rng.randint(8, 18)  # 4–9 giây nói
        reading = kind == "doc_kich_ban" and turn_no not in (1, 8)
        read_from = rng.randint(1, 3)
        samples = []
        for i in range(frames):
            t_ms = i * 500
            face = rng.random() < (0.45 if kind == "thieu_sang" else 0.97)
            yaw, pitch, look_down, look_side = yaw0, pitch0, 0.05, 0.0
            if reading and read_from <= i < frames - 1:
                pitch, look_down = pitch0 - 24, 0.55  # cúi nhìn ghi chú liên tục
            elif rng.random() < 0.18:
                yaw, look_side = yaw0 + rng.choice((-1, 1)) * 20, 0.45  # liếc ngang ngắn khi nghĩ
            smile = 0.55 if turn_no in (1, 8) and kind != "doc_kich_ban" and i < frames * 0.6 else 0.08
            brow = 0.1
            if kind == "cang_khi_bi_phan_doi" and pressure:
                brow = 0.75 if 2 <= i <= 6 else 0.15
                yaw += rng.uniform(-7, 7)
                pitch += rng.uniform(-6, 6)
            samples.append(_sample(rng, t_ms, face=face, yaw=yaw, pitch=pitch, smile=smile, brow=brow,
                                   look_down=look_down, look_side=look_side))
        turns.append(Turn(turn_no=2 * turn_no - 1, pressure=pressure, samples=samples))  # Sale mở lời: lượt lẻ
    return turns
