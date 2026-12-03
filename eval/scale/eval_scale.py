"""Scale test tầng 1 (offline build): tài liệu lớn dần thì claim, cây, cổng đo, token và thời gian đổi thế nào.

    python eval/scale/eval_scale.py corpus                     # dựng bộ tài liệu 1.000 → 50.000 từ
    python eval/scale/eval_scale.py run --dry-run              # xem số phần / số lời gọi, không gọi model
    python eval/scale/eval_scale.py run --max-words 10000      # chạy thật — GỌI API THẬT, tốn tiền
    python eval/scale/analyze_scale.py                         # vẽ 3 biểu đồ + bảng tổng hợp

Mỗi file trong thư mục đầu vào là MỘT ca đo: trích claim (chia phần 3.500 ký tự) → code dựng cấu trúc,
AI viết hội thoại ngắn theo lô → cổng đo 19 chỉ số → ghi một dòng vào CSV ngay sau mỗi ca.
Chỉ hội thoại không hợp lệ được thử lại tối đa N vòng; chi tiết từng vòng và lô ghi riêng ra JSON.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from eval.llm_cost import PRICES, cost_of  # noqa: E402
from src.config import get_settings  # noqa: E402
from src.scenario.generator import build_tree_from_claims, chunk_document, extract_claims  # noqa: E402
from src.scenario.llm_client import model_for, provider  # noqa: E402
from src.scenario.seed import OBJECTION_TAXONOMY  # noqa: E402

CORPUS_DIR = ROOT / "eval" / "scale" / "corpus"
OUT_CSV = ROOT / "eval" / "results" / "scale" / "scale_metrics.csv"
SOURCE_DIR = ROOT / "mock-documents"
# Tài liệu hiện hành của dự án mẫu. Bỏ chinh_sach_ban_hang_cu.md: chính sách đã hết hạn sẽ tạo claim
# mâu thuẫn — đó là bài kiểm khác (độ mới của claim, B4), không phải bài kiểm quy mô.
SOURCE_DOCS = ("bang_hang.md", "chinh_sach_ban_hang.md", "phap_ly_va_tien_do.md", "tien_do_thanh_toan.md")
DEFAULT_TIERS = (1_000, 2_500, 5_000, 10_000, 20_000, 35_000, 50_000)
FOCUS = ("A8", "A10", "B1", "C1")  # lỗi chặn cần theo dõi riêng khi rớt cổng
METRIC_COLUMNS = {  # mã chỉ số → tên cột
    "A1": "A1_coverage", "A2": "A2_branching", "A3": "A3_max_depth", "A6": "A6_sibling_jaccard",
    "A9": "A9_min_depth", "C5": "C5_redundancy",
}

COLUMNS = [
    "run_id", "started_at", "file", "repeat", "synthetic_share",
    "provider", "extract_model", "build_model", "chunk_chars", "max_repairs",
    # đầu vào → đầu ra
    "words", "chars", "chunks", "extract_warnings",
    "claims", "claims_rejected", "claims_duplicates", "verbatim_rate", "claims_per_1k_words",
    # claim_use_rate: phần claim được ít nhất một nút dùng — cổng đo không đo, cây chạm trần token thì tụt âm thầm
    "nodes", "edges", "claims_used", "claim_use_rate", *METRIC_COLUMNS.values(),
    # chất lượng khi scale
    "attempts", "repair_rounds", "rounds_to_zero", "blockers_first", "blockers_final", "passed", "dropped",
    "json_truncated", *[f"{p}_{c}" for c in FOCUS for p in ("first", "final")],
    "first_blockers_by_metric", "final_blockers_by_metric",
    # hiệu suất & chi phí
    "extract_prompt_tokens", "extract_completion_tokens", "extract_reasoning_tokens",
    "build_prompt_tokens", "build_completion_tokens", "build_reasoning_tokens", "total_tokens",
    "extract_cost_usd", "build_cost_usd", "cost_usd", "extract_s", "build_s", "total_s",
    "verdict", "error",
]


def word_count(text: str) -> int:
    return len(text.split())


# --------------------------------------------------------------------------- #
# Bộ tài liệu theo bậc
# --------------------------------------------------------------------------- #

ZONES = "CDEFGHKLMNPQRST"
MONEY = re.compile(r"\b\d{1,3}(?:\.\d{3}){2,}\b")  # từ 1.000.000 trở lên — giá, tiền cọc
PCT = re.compile(r"(?<![\d,])(\d{1,2}(?:,\d+)?)(\s?%)")
LEGAL_PCT = re.compile(r"VAT|thuế|bảo trì|KPBT", re.IGNORECASE)  # tỷ lệ do luật định (VAT 10%, bảo trì 2%)


def split_sections(text: str) -> tuple[str, list[str]]:
    """(tiêu đề `# …`, các mục `## …`) — bỏ phần front matter."""
    body = re.sub(r"\A---\n.*?\n---\n", "", text.replace("\r\n", "\n"), flags=re.S)
    head, *parts = re.split(r"(?m)^(?=## )", body)
    title = next((ln[2:].strip() for ln in head.splitlines() if ln.startswith("# ")), "TÀI LIỆU")
    return title, [p.strip() for p in parts if p.strip()]


def variant(text: str, k: int) -> str:
    """Biến thể «phân khu k» của một mục tài liệu thật: đổi mã tòa/mã căn, giá, tỷ lệ ưu đãi nhỏ, mã văn bản.

    Mục đích: khi tài liệu thật đã dùng hết, bậc lớn hơn vẫn chứa dữ kiện MỚI (con số khác nên trích dẫn
    khác) thay vì lặp nguyên văn — lặp nguyên văn chỉ đo bộ khử trùng, không đo khả năng dựng cây.
    Tỷ lệ luật định (VAT, kinh phí bảo trì) và ngày tháng giữ nguyên.
    """
    zone = ZONES[(k - 1) % len(ZONES)] + ("" if k <= len(ZONES) else str((k - 1) // len(ZONES)))
    towers = {"A": f"{zone}1", "B": f"{zone}2"}
    out = re.sub(r"\b([AB])-(\d{2})\.(\d{2})\b", lambda m: f"{towers[m[1]]}-{m[2]}.{m[3]}", text)
    out = re.sub(r"\b([Tt]òa|[Bb]lock) ([AB])\b", lambda m: f"{m[1]} {towers[m[2]]}", out)
    factor = 1 + 0.04 * k
    out = MONEY.sub(lambda m: f"{round(int(m[0].replace('.', '')) * factor, -6):,.0f}".replace(",", "."), out)

    def pct(m: re.Match) -> str:
        value = float(m[1].replace(",", "."))
        legal = LEGAL_PCT.search(m.string[max(0, m.start() - 14):m.start()]) or             LEGAL_PCT.search(m.string[m.end():m.end() + 22])  # từ khoá phải đứng sát con số
        if value > 20 or legal:
            return m[0]  # tỷ lệ lớn (vay 70%, tiến độ thanh toán) phải cộng đủ 100% — không đổi
        new = value + 0.5 * (k % 4 + 1)
        return f"{new:.1f}".replace(".", ",").replace(",0", "") + m[2]

    out = PCT.sub(pct, out)
    return re.sub(r"\bDOC_([A-Z]+)_(\d{4})_(\d{2})\b", rf"DOC_\1_\2_\3_PK{zone}", out)


def build_corpus(tiers: list[int], out_dir: Path, source_dir: Path = SOURCE_DIR) -> list[dict[str, Any]]:
    """Mỗi bậc là một hồ sơ dự án: lần lượt từng mục của 4 tài liệu (xen kẽ để bậc nhỏ vẫn có đủ giá, chính
    sách, pháp lý, tiến độ), hết tài liệu thật thì nối biến thể phân khu. Cùng tham số → cùng nội dung."""
    docs = [split_sections((source_dir / name).read_text(encoding="utf-8")) for name in SOURCE_DOCS]
    order = [(title, secs[j]) for j in range(max(len(s) for _, s in docs)) for title, secs in docs if j < len(secs)]

    def blocks():
        k = 0
        while True:
            for title, sec in order:
                if k == 0:
                    yield f"# {title}\n\n{sec}", False
                else:
                    zone = ZONES[(k - 1) % len(ZONES)]
                    yield f"# {variant(title, k)} — PHÂN KHU {zone}\n\n{variant(sec, k)}", True
            k += 1

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for target in sorted(tiers):
        parts, real, synthetic = [], 0, 0
        for block, is_synthetic in blocks():
            parts.append(block)
            n = word_count(block)
            synthetic += n if is_synthetic else 0
            real += 0 if is_synthetic else n
            if real + synthetic >= target:
                break
        text = "\n\n".join(parts) + "\n"
        name = f"w{target:05d}.md"
        (out_dir / name).write_text(text, encoding="utf-8")
        manifest.append({"file": name, "target_words": target, "words": word_count(text), "chars": len(text),
                         "real_words": real, "synthetic_words": synthetic,
                         "synthetic_share": round(synthetic / max(1, real + synthetic), 3)})
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return manifest


# --------------------------------------------------------------------------- #
# Một ca đo
# --------------------------------------------------------------------------- #

def _cost(model: str, usage: dict[str, int]) -> float | None:
    return round(cost_of({"model": model, **usage}), 6) if model in PRICES and usage else None


def _blockers_by_metric(results) -> dict[str, int]:
    out: dict[str, int] = {}
    for f in (f for r in results for f in r.findings if f.severity == "blocker"):
        out[f.metric] = out.get(f.metric, 0) + 1
    return dict(sorted(out.items()))


def run_case(path: Path, repeat: int, *, client: Any = None, chunk_chars: int, max_repairs: int,
             synthetic_share: float | None = None, runs_dir: Path | None = None) -> dict[str, Any]:
    """Trích claim + dựng cây cho một file, trả một dòng CSV. Lỗi giữa chừng ghi vào cột `error`."""
    text = path.read_text(encoding="utf-8")
    words = word_count(text)
    row: dict[str, Any] = {
        "run_id": uuid.uuid4().hex[:8], "started_at": datetime.now().isoformat(timespec="seconds"),
        "file": path.name, "repeat": repeat, "synthetic_share": synthetic_share,
        "provider": provider(), "extract_model": model_for("extract"), "build_model": model_for("build"),
        "chunk_chars": chunk_chars, "max_repairs": max_repairs,
        "words": words, "chars": len(text), "chunks": len(chunk_document(text, chunk_chars)),
    }
    detail: dict[str, Any] = {"row": row}
    t0 = time.perf_counter()
    try:
        ex = extract_claims(text, doc_name=path.name, project_id="scale", client=client, max_chars=chunk_chars)
        t1 = time.perf_counter()
        for c in ex.claims:  # cổng duyệt claim của lead không thuộc bài đo này
            c.approved, c.approved_by = True, "scale-eval"
        row.update(
            extract_warnings=len(ex.warnings), claims=len(ex.claims), claims_rejected=len(ex.rejected),
            claims_duplicates=ex.duplicates, verbatim_rate=round(ex.verbatim_rate, 1),
            claims_per_1k_words=round(1000 * len(ex.claims) / max(1, words), 2),
            extract_prompt_tokens=ex.usage.get("prompt", 0), extract_completion_tokens=ex.usage.get("completion", 0),
            extract_reasoning_tokens=ex.usage.get("reasoning", 0),
            extract_cost_usd=_cost(row["extract_model"], ex.usage), extract_s=round(t1 - t0, 1),
        )
        detail["extract_warnings"] = ex.warnings
        if not ex.claims:
            raise RuntimeError("không trích được claim nào — không dựng cây")

        b = build_tree_from_claims(ex.claims, OBJECTION_TAXONOMY, project_id="scale", title=path.stem,
                                   client=client, max_repairs=max_repairs)
        t2 = time.perf_counter()
        attempts = b.attempts
        values = {r.name.split(" · ")[0]: r.value for r in b.results}
        final_by_metric = _blockers_by_metric(b.results) if b.tree else {}
        first_by_metric = attempts[0].get("blockers_by_metric", {}) if attempts else {}
        zero = next((a["attempt"] for a in attempts if a.get("blockers") == 0), None)
        used = {cid for n in b.tree.nodes for cid in n.allowed_claims} if b.tree else set()
        row.update(
            nodes=len(b.tree.nodes) if b.tree else 0, edges=len(b.tree.edges) if b.tree else 0,
            claims_used=len(used), claim_use_rate=round(len(used) / len(ex.claims), 3),
            **{col: values.get(code) for code, col in METRIC_COLUMNS.items()},
            attempts=len(attempts), repair_rounds=max(0, len(attempts) - 1), rounds_to_zero=zero,
            blockers_first=attempts[0].get("blockers") if attempts else None,
            blockers_final=sum(final_by_metric.values()) if b.tree else None,
            passed=b.passed, dropped=not b.passed,
            json_truncated=any(not a.get("raw_ok", True) for a in attempts),
            **{f"first_{c}": first_by_metric.get(c, 0) for c in FOCUS},
            **{f"final_{c}": final_by_metric.get(c, 0) for c in FOCUS},
            first_blockers_by_metric=json.dumps(first_by_metric), final_blockers_by_metric=json.dumps(final_by_metric),
            build_prompt_tokens=b.usage.get("prompt", 0), build_completion_tokens=b.usage.get("completion", 0),
            build_reasoning_tokens=b.usage.get("reasoning", 0),
            build_cost_usd=_cost(row["build_model"], b.usage), build_s=round(t2 - t1, 1), verdict=b.verdict,
        )
        detail.update(
            attempts=attempts, build_errors=b.errors,
            metrics=[{"name": r.name, "value": r.value, "passed": r.passed,
                      "blockers": sum(f.severity == "blocker" for f in r.findings)} for r in b.results],
            tree=b.tree.model_dump(mode="json", include={"root", "nodes", "edges", "taxonomy"}) if b.tree else None,
        )
    except Exception as e:  # một ca hỏng không được làm mất các ca còn lại
        row["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    row["total_s"] = round(time.perf_counter() - t0, 1)
    row["total_tokens"] = sum(row.get(k) or 0 for k in (
        "extract_prompt_tokens", "extract_completion_tokens", "build_prompt_tokens", "build_completion_tokens"))
    costs = [row.get("extract_cost_usd"), row.get("build_cost_usd")]
    row["cost_usd"] = round(sum(c for c in costs if c), 6) if any(c is not None for c in costs) else None
    if runs_dir is not None:
        runs_dir.mkdir(parents=True, exist_ok=True)
        (runs_dir / f"{path.stem}_r{repeat}_{row['run_id']}.json").write_text(
            json.dumps(detail, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return row


def append_row(out_csv: Path, row: dict[str, Any]) -> None:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    new = not out_csv.exists() or out_csv.stat().st_size == 0
    if not new:
        with out_csv.open(encoding="utf-8") as f:
            if next(csv.reader(f), []) != COLUMNS:
                raise SystemExit(f"{out_csv} có cột khác phiên bản script — đổi --out sang file mới")
    with out_csv.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k) for k in COLUMNS})


def input_files(input_dir: Path, max_words: int | None, min_words: int = 0) -> list[tuple[Path, int]]:
    files = [(p, word_count(p.read_text(encoding="utf-8")))
             for p in sorted(input_dir.iterdir()) if p.suffix in (".md", ".txt")]
    keep = [(p, w) for p, w in files if w >= min_words and (max_words is None or w <= max_words)]
    return sorted(keep, key=lambda x: x[1])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("corpus", help="dựng bộ tài liệu theo bậc số từ")
    c.add_argument("--tiers", type=int, nargs="+", default=list(DEFAULT_TIERS))
    c.add_argument("--out-dir", type=Path, default=CORPUS_DIR)
    r = sub.add_parser("run", help="đo từng file trong thư mục")
    r.add_argument("--input-dir", type=Path, default=CORPUS_DIR)
    r.add_argument("--out", type=Path, default=OUT_CSV)
    r.add_argument("--repeats", type=int, default=1, help="số lần đo mỗi file (LLM có dao động giữa các lần)")
    r.add_argument("--max-words", type=int, default=None, help="bỏ các file lớn hơn — giới hạn chi phí")
    r.add_argument("--min-words", type=int, default=0, help="bỏ các file nhỏ hơn — đo tiếp bậc lớn sau")
    r.add_argument("--max-repairs", type=int, default=None, help="mặc định: SCENARIO_MAX_REPAIRS")
    r.add_argument("--dry-run", action="store_true", help="chỉ in kế hoạch, không gọi model")
    args = ap.parse_args()

    if args.cmd == "corpus":
        for m in build_corpus(args.tiers, args.out_dir):
            print(f"{m['file']}: {m['words']:>6} từ · {m['chars']:>7} ký tự · tổng hợp {m['synthetic_share']:.0%}")
        return

    s = get_settings()
    max_repairs = s.scenario_max_repairs if args.max_repairs is None else args.max_repairs
    manifest_path = args.input_dir / "manifest.json"
    share = {m["file"]: m["synthetic_share"] for m in json.loads(manifest_path.read_text(encoding="utf-8"))} \
        if manifest_path.exists() else {}
    files = input_files(args.input_dir, args.max_words, args.min_words)
    print(f"{provider()} · trích {model_for('extract')} · dựng {model_for('build')} · "
          f"phần {s.scenario_chunk_chars} ký tự · tối đa {max_repairs} vòng sửa · {args.repeats} lần/file")
    for path, words in files:
        chunks = len(chunk_document(path.read_text(encoding="utf-8"), s.scenario_chunk_chars))
        print(f"  {path.name}: {words} từ → {chunks} lời gọi trích + ≤ {1 + max_repairs} lời gọi dựng cây")
    if args.dry_run:
        return
    runs_dir = args.out.parent / "runs"
    for path, _ in files:
        for k in range(1, args.repeats + 1):
            row = run_case(path, k, chunk_chars=s.scenario_chunk_chars, max_repairs=max_repairs,
                           synthetic_share=share.get(path.name), runs_dir=runs_dir)
            append_row(args.out, row)
            print(f"[{path.name} #{k}] {row.get('claims')} claim · {row.get('nodes')} nút · lỗi chặn "
                  f"{row.get('blockers_first')} → {row.get('blockers_final')} · {row.get('total_s')} s · "
                  f"${row.get('cost_usd') or 0:.3f}" + (f" · LỖI {row['error']}" if row.get("error") else ""),
                  flush=True)


if __name__ == "__main__":
    main()
