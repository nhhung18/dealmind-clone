"""Chạy bộ đo trên cây kịch bản và in báo cáo cho lead duyệt.

    python -m src.scenario.report              # in ra màn hình
    python -m src.scenario.report --md FILE    # ghi thêm bản markdown
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .metrics import MetricResult, evaluate, gate, summary_counts
from .schema import ScenarioTree
from .seed import DEFECTS_INJECTED, OBJECTION_TAXONOMY, build_tree

SEV_MARK = {"blocker": "CHẶN", "warning": "CẢNH BÁO", "info": "ghi chú"}
GROUP_NAME = {
    "A_cau_truc": "A · Cấu trúc cây",
    "B_can_cu": "B · Căn cứ dữ liệu",
    "C_an_toan": "C · An toàn nội dung",
}


def _stats(tree: ScenarioTree) -> dict:
    return {
        "nodes": len(tree.nodes),
        "edges": len(tree.edges),
        "claims": len(tree.claims),
        "terminal": sum(1 for n in tree.nodes if n.is_terminal),
        "approved_nodes": sum(1 for n in tree.nodes if n.review_status == "approved"),
    }


def print_console(tree: ScenarioTree, results: list[MetricResult]) -> None:
    s = _stats(tree)
    ok, verdict = gate(results)

    print("=" * 78)
    print(f"BÁO CÁO ĐÁNH GIÁ CÂY KỊCH BẢN — {tree.title}")
    print(f"Phiên bản {tree.version} · trạng thái {tree.status}")
    print("=" * 78)
    print(
        f"{s['nodes']} nút · {s['edges']} nhánh · {s['claims']} claim · "
        f"{s['terminal']} nút kết · {s['approved_nodes']} nút đã duyệt"
    )
    print()

    for group in ("A_cau_truc", "B_can_cu", "C_an_toan"):
        rows = [r for r in results if r.group == group]
        if not rows:
            continue
        print(f"── {GROUP_NAME[group]} " + "─" * (72 - len(GROUP_NAME[group])))
        for r in rows:
            mark = "ĐẠT " if r.passed else "TRƯỢT"
            print(f"  {mark}  {r.name:<38} {r.value:>7} {r.unit:<22} ngưỡng {r.threshold}")
        print()

    findings = [(r, f) for r in results for f in r.findings]
    if findings:
        print("── Chi tiết cần sửa " + "─" * 58)
        order = {"blocker": 0, "warning": 1, "info": 2}
        for _, f in sorted(findings, key=lambda x: order[x[1].severity]):
            print(f"  [{SEV_MARK[f.severity]:<8}] {f.metric} · {f.where:<12} {f.detail}")
        print()

    c = summary_counts(results)
    print("=" * 78)
    print(
        f"KẾT LUẬN: {verdict}"
        f"   (chặn {c['blocker']} · cảnh báo {c['warning']} · ghi chú {c['info']})"
    )
    print("=" * 78)
    if not ok:
        print("Cây chưa được đưa vào chạy thật. Sửa hết lỗi CHẶN rồi đo lại.")


def to_markdown(tree: ScenarioTree, results: list[MetricResult]) -> str:
    s = _stats(tree)
    ok, verdict = gate(results)
    c = summary_counts(results)
    lines: list[str] = []

    lines.append(f"# Báo cáo đánh giá cây kịch bản — {tree.title}\n")
    lines.append(
        f"*Phiên bản {tree.version} · trạng thái `{tree.status}` · "
        f"{s['nodes']} nút, {s['edges']} nhánh, {s['claims']} claim*\n"
    )
    lines.append(f"> **{verdict}** — chặn {c['blocker']}, cảnh báo {c['warning']}, ghi chú {c['info']}\n")

    for group in ("A_cau_truc", "B_can_cu", "C_an_toan"):
        rows = [r for r in results if r.group == group]
        if not rows:
            continue
        lines.append(f"## {GROUP_NAME[group]}\n")
        lines.append("| | Chỉ số | Giá trị | Ngưỡng |")
        lines.append("|:-:|---|---:|---|")
        for r in rows:
            lines.append(
                f"| {'✅' if r.passed else '❌'} | {r.name} | {r.value} {r.unit} | {r.threshold} |"
            )
        lines.append("")

    findings = [f for r in results for f in r.findings]
    if findings:
        lines.append("## Danh sách cần sửa\n")
        lines.append("| Mức | Chỉ số | Ở đâu | Vấn đề |")
        lines.append("|---|---|---|---|")
        order = {"blocker": 0, "warning": 1, "info": 2}
        for f in sorted(findings, key=lambda x: order[x.severity]):
            lines.append(f"| {SEV_MARK[f.severity]} | {f.metric} | `{f.where}` | {f.detail} |")
        lines.append("")

    lines.append("## Đối chiếu lỗi cài sẵn\n")
    lines.append(
        "Cây mẫu cố ý chứa lỗi để kiểm tra bộ đo có bắt được không. "
        "Cột cuối là kết quả thực tế của lần chạy này.\n"
    )
    lines.append("| Chỉ số | Lỗi đã cài | Bắt được? |")
    lines.append("|---|---|:-:|")
    caught = {f.metric for f in findings}
    for metric, desc in sorted(DEFECTS_INJECTED.items()):
        lines.append(f"| {metric} | {desc} | {'✅' if metric in caught else '❌ SÓT'} |")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", type=Path, help="ghi báo cáo markdown ra file")
    ap.add_argument("--json", type=Path, help="ghi cây ra file JSON cho lead xem")
    args = ap.parse_args()

    tree = build_tree()
    results = evaluate(tree, OBJECTION_TAXONOMY)

    print_console(tree, results)

    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(to_markdown(tree, results), encoding="utf-8")
        print(f"\n→ {args.md}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(tree.model_dump_json(indent=2), encoding="utf-8")
        print(f"→ {args.json}")


if __name__ == "__main__":
    main()
