"""Chạy prototype chấm thể hiện qua camera trên phiên mô phỏng hoặc phiên thật (chỉ đọc, không ghi điểm).

    python -m eval.expression_scoring.run --simulated --out eval/results/expression_scoring/simulated.json
    DATABASE_URL=… python -m eval.expression_scoring.run --tenant DEMO --sessions 3574,3580 --out real.json

Phiên mô phỏng chấm cả mức A (mẫu từng khung, có hiệu chỉnh) và mức B (đưa cùng mẫu qua summarize() của production
rồi chấm như dữ liệu đang lưu). Phiên thật chỉ có mức B vì SessionTurn.vision không giữ mẫu từng khung.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from eval.expression_scoring.prototype import PRESSURE_EXPRESSIONS, Turn, score_samples, score_stored
from eval.expression_scoring.simulated import ARCHETYPES, session
from src.services.vision_processor import BLENDSHAPES, FaceObservations, summarize


def stored_vision(turn: Turn) -> dict:
    """Tóm tắt production của một lượt mô phỏng: đúng dạng SessionTurn.vision sau hậu kiểm."""
    samples = [{"timestamp_ms": s.timestamp_ms,
                "blendshapes": {k: s.blendshapes[k] for k in BLENDSHAPES} if s.face else None,
                "head": {"yaw": s.yaw, "pitch": s.pitch} if s.face else None} for s in turn.samples]
    duration = turn.samples[-1].timestamp_ms + 500 if turn.samples else 0
    return summarize(FaceObservations.model_validate({"duration_ms": duration, "processing_ms": 0, "samples": samples}))


def _both(kind: str, seed: int) -> tuple[dict, dict]:
    turns = session(kind, seed)
    stored = [{"turn_no": t.turn_no, "vision": stored_vision(t)} for t in turns]
    expressions = {str(t.turn_no - 1): "skeptical" if t.pressure else "neutral" for t in turns}
    return score_samples(turns), score_stored(stored, expressions)


def simulated(seeds: int) -> list[dict]:
    """Seed 7 là phiên in chi tiết; khoảng điểm khối qua `seeds` lần sinh khác kiểm độ ổn định của tiêu chí."""
    rows = []
    for kind, description in ARCHETYPES.items():
        a, b = _both(kind, 7)
        spread = {"muc_a": [], "muc_b": []}
        for seed in range(seeds):
            for level, result in zip(spread, _both(kind, seed)):
                spread[level].append(result["block_score"])
        rows.append({"session": kind, "mo_ta": description, "du_lieu": "mo_phong", "muc_a": a, "muc_b": b,
                     "khoi_qua_seed": {level: {"seeds": seeds, "min": min(v, key=lambda x: -1 if x is None else x),
                                               "max": max(v, key=lambda x: -1 if x is None else x)}
                                       for level, v in spread.items()}})
    return rows


def real(tenant: str, ids: list[int]) -> list[dict]:
    from sqlalchemy import select

    from backend.db.base import get_sessionmaker
    from backend.db.models import PracticeSession, SessionTurn

    rows = []
    with get_sessionmaker()() as db:
        for session_id in ids:
            practice = db.scalar(select(PracticeSession).where(
                PracticeSession.tenant_id == tenant, PracticeSession.id == session_id))
            if practice is None:
                rows.append({"session": session_id, "loi": "không thấy phiên trong tenant này"})
                continue
            turns = db.scalars(select(SessionTurn).where(
                SessionTurn.tenant_id == tenant, SessionTurn.session_id == session_id, SessionTurn.speaker == "sale")
                .order_by(SessionTurn.turn_no)).all()
            expressions = (practice.settings or {}).get("customer_expressions", {})
            rows.append({"session": session_id, "du_lieu": "phien_that", "channel": practice.channel,
                         "luot_khach_ap_luc": sorted(k for k, v in expressions.items() if v in PRESSURE_EXPRESSIONS),
                         "muc_b": score_stored([{"turn_no": t.turn_no, "vision": t.vision} for t in turns], expressions)})
    return rows


def table(rows: list[dict]) -> str:
    lines = ["| Phiên | Mức | Trạng thái | Hướng nhìn | Mở đầu/chốt | Ổn định | Khối (0–100) | Điểm /100 |",
             "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        for level in ("muc_a", "muc_b"):
            r = row.get(level)
            if not r:
                continue
            c = r["criteria"]
            cell = lambda v: "—" if v is None else str(v)  # noqa: E731
            lines.append(f"| {row['session']} | {level[-1].upper()} | {r['status']} | {cell(c['huong_nhin'])} | "
                         f"{cell(c['mo_dau_ket'])} | {cell(c['on_dinh'])} | {cell(r['block_score'])} | "
                         f"{cell(r['rubric_points_of_100'])} |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--simulated", action="store_true")
    parser.add_argument("--seeds", type=int, default=20, help="số lần sinh lại mỗi kiểu phiên mô phỏng")
    parser.add_argument("--tenant")
    parser.add_argument("--sessions", help="ID phiên, cách nhau bởi dấu phẩy")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.simulated:
        rows = simulated(args.seeds)
    elif args.tenant and args.sessions:
        rows = real(args.tenant, [int(x) for x in args.sessions.split(",")])
    else:
        parser.error("cần --simulated hoặc --tenant và --sessions")
    print(table(rows))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({"affects_score": False, "rows": rows}, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
