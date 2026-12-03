"""Đọc scale_metrics.csv → 3 biểu đồ PNG + bảng tổng hợp Markdown.

    pip install -r eval/scale/requirements.txt        # pandas, matplotlib — chỉ cho phần phân tích
    python eval/scale/analyze_scale.py [--csv eval/results/scale/scale_metrics.csv]

    fig1_volume.png    số từ đầu vào → số claim, nút, nhánh
    fig2_blockers.png  lỗi chặn ở lần sinh đầu và sau tự sửa, theo bậc
    fig3_shape.png     A2 phân nhánh, A9 độ sâu tối thiểu, A6 độ lẫn nhánh anh em, C5 trùng nội dung
    scale_summary.md   bảng theo bậc, phân bố số vòng sửa, tỷ lệ rớt cổng, tương quan
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from eval.scale.eval_scale import FOCUS, OUT_CSV  # noqa: E402
from src.scenario.metrics import MIN_DEPTH_NODES  # noqa: E402

# Bảng màu tham chiếu (skill dataviz), đã chạy validate_palette.js chế độ sáng: đạt mọi kiểm tra; xanh ngọc
# và vàng tương phản dưới 3:1 nên mọi đường đều có nhãn trực tiếp và có bảng số trong scale_summary.md.
SURFACE, INK, INK2, GRID, BAND = "#fcfcfb", "#0b0b0b", "#52514e", "#e6e5e1", "#efeeea"
SERIES = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100")
MARKERS = ("o", "s", "^", "D")  # mã hoá phụ cho người khó phân biệt màu
BOOL_COLS = ("passed", "dropped", "json_truncated")
NUM_COLS = ("words", "synthetic_share", "chunks", "claims", "claims_per_1k_words", "verbatim_rate", "nodes", "edges",
            "claims_used", "claim_use_rate",
            "A2_branching", "A9_min_depth", "A6_sibling_jaccard", "C5_redundancy", "blockers_first",
            "blockers_final", "repair_rounds", "total_tokens", "cost_usd", "extract_s", "build_s", "total_s")

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "font.size": 10, "axes.titlesize": 12,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
    "lines.linewidth": 2, "lines.markersize": 8,
})


def k_label(words: float) -> str:
    return f"{words / 1000:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "K"


def vn(x: float, digits: int = 0) -> str:
    """Số kiểu Việt: 12.345,6"""
    s = f"{x:,.{digits}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def load(csv_path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(csv_path)
    for col in BOOL_COLS:
        df[col] = df[col].astype(str).eq("True")
    ok = df[df["error"].isna()].copy()
    return df, ok


def per_tier(ok: pd.DataFrame) -> pd.DataFrame:
    g = ok.groupby("file")
    t = g[list(NUM_COLS)].mean()
    t["runs"] = g.size()
    t["drop_rate"] = g["dropped"].mean()
    t["truncated"] = g["json_truncated"].sum()
    for col in ("claims", "claims_used", "nodes", "edges", "blockers_first", "blockers_final"):
        t[f"{col}_min"], t[f"{col}_max"] = g[col].min(), g[col].max()
    return t.sort_values("words")


def _xaxis(ax, t: pd.DataFrame) -> None:
    ax.set_xscale("log")
    ax.set_xticks(t["words"], [k_label(w) for w in t["words"]])
    ax.minorticks_off()
    ax.set_xlabel("số từ đầu vào (thang log)")


def _spread(values: list[float], gap: float) -> list[float]:
    """Đẩy các nhãn cuối đường cách nhau ít nhất `gap` (đơn vị trục y) để không chồng lên nhau."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = list(values)
    for prev, cur in zip(order, order[1:]):
        out[cur] = max(out[cur], out[prev] + gap)
    return out


def fig_volume(t: pd.DataFrame, path: Path) -> None:
    series = [("claims", "claim", "claim", "-"), ("nodes", "nút", "nút", "-"), ("edges", "nhánh", "nhánh", "-"),
              ("claims_used", "claim được nút dùng", "đã dùng", "--")]
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    for (col, name, _, style), color, marker in zip(series, SERIES, MARKERS, strict=True):
        ax.plot(t["words"], t[col], color=color, marker=marker, linestyle=style, label=name)
        if (t["runs"] > 1).any():  # dao động giữa các lần đo
            ax.fill_between(t["words"], t[f"{col}_min"], t[f"{col}_max"], color=color, alpha=0.12, linewidth=0)
    _xaxis(ax, t)
    ax.set_ylim(bottom=0)
    ends = [float(t[col].iloc[-1]) for col, *_ in series]
    for (_, _, short, _), y, y_label in zip(series, ends, _spread(ends, ax.get_ylim()[1] * 0.06), strict=True):
        ax.annotate(f"{short} {vn(y)}", (t["words"].iloc[-1], y), xytext=(t["words"].iloc[-1] * 1.12, y_label),
                    textcoords="data", va="center", color=INK2, fontsize=9)
    ax.set_xlim(t["words"].iloc[0] / 1.25, t["words"].iloc[-1] * 1.9)
    ax.set_ylabel("số lượng (trung bình mỗi bậc)")
    ax.set_title("Đầu vào → đầu ra: claim, nút, nhánh theo số từ", pad=20)
    ax.text(0, 1.015, "khoảng cách giữa «claim» và «claim được nút dùng» = dữ kiện trích ra nhưng cây không dùng",
            transform=ax.transAxes, color=INK2, fontsize=8.5, va="bottom")
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_blockers(t: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    x = range(len(t))
    w = 0.38
    for offset, (col, name), color in zip((-w / 2, w / 2), [("blockers_first", "lần sinh đầu"),
                                                             ("blockers_final", "sau tự sửa")], SERIES[:2], strict=True):
        vals = t[col].fillna(0)
        bars = ax.bar([i + offset for i in x], vals, width=w, color=color, label=name,
                      edgecolor=SURFACE, linewidth=2)  # viền nền 2px = khe giữa hai cột
        for b, v, raw in zip(bars, vals, t[col], strict=True):
            ax.annotate("—" if pd.isna(raw) else vn(v, 1 if v % 1 else 0), (b.get_x() + b.get_width() / 2, v),
                        xytext=(0, 3), textcoords="offset points", ha="center", color=INK2, fontsize=9)
    top = max(1.0, float(t[["blockers_first", "blockers_final"]].max().max() or 1))
    ax.set_ylim(0, top * 1.25)
    for i, (_, r) in enumerate(t.iterrows()):  # kết luận mỗi bậc: ký hiệu + chữ, không dựa vào màu
        dropped = round(r["drop_rate"] * r["runs"])
        verdict = f"✗ rớt {dropped}/{int(r['runs'])}" if dropped else f"✓ đạt {int(r['runs'])}/{int(r['runs'])}"
        ax.text(i, 0.93, verdict, transform=ax.get_xaxis_transform(), ha="center", color=INK, fontsize=9)
    if not t[["blockers_first", "blockers_final"]].fillna(0).to_numpy().any():
        ax.text(0.5, 0.5, "không ca nào có lỗi chặn — kể cả ở lần sinh đầu", transform=ax.transAxes,
                ha="center", color=INK2, fontsize=10)
    ax.set_xticks(list(x), [k_label(wd) for wd in t["words"]])
    ax.set_xlabel("số từ đầu vào")
    ax.set_ylabel("số lỗi chặn (trung bình mỗi bậc)")
    ax.set_title("Lỗi chặn ở cổng đo: lần sinh đầu và sau tự sửa", pad=26)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncols=2, borderaxespad=0.2)
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def fig_shape(t: pd.DataFrame, path: Path) -> None:
    panels = [
        ("A2_branching", "A2 · Hệ số phân nhánh", "nhánh / nút có rẽ", (2.0, 5.0), "ngưỡng 2–5"),
        ("A9_min_depth", "A9 · Độ sâu tối thiểu tới nút kết", "nút", (MIN_DEPTH_NODES, None),
         f"ngưỡng ≥ {MIN_DEPTH_NODES}"),
        ("A6_sibling_jaccard", "A6 · Độ lẫn nhánh anh em", "Jaccard cao nhất", (None, 0.55), "ngưỡng < 0,55"),
        ("C5_redundancy", "C5 · Trùng lặp nội dung nút", "Jaccard cao nhất", (None, 0.8), "ngưỡng < 0,8"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6.6), sharex=True)
    for ax, (col, title, unit, (lo, hi), band_label) in zip(axes.flat, panels, strict=True):
        vals = t[col]
        top = max(float(vals.max() or 0), hi or 0, lo or 0) * 1.25 or 1
        ax.axhspan(lo if lo is not None else 0, hi if hi is not None else top, color=BAND, zorder=0)
        ax.plot(t["words"], vals, color=SERIES[0], marker=MARKERS[0])
        for wd, v in zip(t["words"], vals, strict=True):
            if pd.notna(v):
                ax.annotate(vn(v, 2).rstrip("0").rstrip(","), (wd, v), xytext=(0, 7), textcoords="offset points",
                            ha="center", color=INK2, fontsize=8)
        ax.text(0.99, 0.04, f"vùng nền: {band_label}", transform=ax.transAxes, ha="right", color=INK2, fontsize=8)
        ax.set_ylim(0, top)
        ax.set_title(title, fontsize=11)
        ax.set_ylabel(unit)
        _xaxis(ax, t)
    for ax in axes[0]:
        ax.set_xlabel("")
    fig.suptitle("Hình dáng cây khi nhồi thêm dữ liệu", x=0.01, ha="left", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _corr(ok: pd.DataFrame, col: str) -> str:
    sub = ok[["words", col]].dropna()
    if len(sub) < 3 or sub[col].nunique() < 2:
        return "chưa đủ số đo"
    return vn(sub["words"].corr(sub[col]), 2)


def summary_md(df: pd.DataFrame, ok: pd.DataFrame, t: pd.DataFrame, csv_path: Path) -> str:
    models = ok[["provider", "extract_model", "build_model"]].drop_duplicates().astype(str).agg(" / ".join, axis=1)
    lines = [
        "# Scale test — dựng cây kịch bản theo kích thước tài liệu",
        "",
        f"Nguồn: `{(csv_path.relative_to(ROOT) if csv_path.is_relative_to(ROOT) else csv_path).as_posix()}` · {len(ok)} ca đo "
        f"hợp lệ, {len(df) - len(ok)} ca lỗi · model (provider / trích / dựng): {', '.join(models) or '—'} · "
        f"tối đa {int(ok['max_repairs'].max()) if len(ok) else '—'} vòng sửa.",
        "",
        "Cột «Tổng hợp»: phần trăm số từ là biến thể phân khu sinh từ tài liệu thật (xem README) — bậc nhỏ là "
        "tài liệu thật, bậc lớn chủ yếu là dữ liệu tổng hợp.",
        "",
        "![Đầu vào → đầu ra](fig1_volume.png)",
        "![Lỗi chặn](fig2_blockers.png)",
        "![Hình dáng cây](fig3_shape.png)",
        "",
        "## Theo bậc (trung bình các lần đo)",
        "",
        "| Bậc | Từ | Tổng hợp | Phần | Claim | Claim/1K từ | Claim được dùng | Nút | Nhánh | A2 | A9 | A6 | C5 "
        "| Lỗi chặn sinh → cuối | Vòng sửa | Rớt cổng | JSON bị cắt | Token | Chi phí | Thời gian |",
        "|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|",
    ]
    for file, r in t.iterrows():
        cost = f"${r['cost_usd']:.3f}" if pd.notna(r["cost_usd"]) else "—"
        first = "—" if pd.isna(r["blockers_first"]) else vn(r["blockers_first"], 1)
        final = "—" if pd.isna(r["blockers_final"]) else vn(r["blockers_final"], 1)
        lines.append(
            f"| {k_label(r['words'])} (`{file}`) | {vn(r['words'])} | {r['synthetic_share']:.0%} | {vn(r['chunks'])} "
            f"| {vn(r['claims'], 1)} | {vn(r['claims_per_1k_words'], 1)} | {r['claim_use_rate']:.0%} "
            f"| {vn(r['nodes'], 1)} | {vn(r['edges'], 1)} "
            f"| {vn(r['A2_branching'], 2)} | {vn(r['A9_min_depth'], 1)} | {vn(r['A6_sibling_jaccard'], 2)} "
            f"| {vn(r['C5_redundancy'], 2)} | {first} → {final} | {vn(r['repair_rounds'], 1)} "
            f"| {round(r['drop_rate'] * r['runs'])}/{int(r['runs'])} | {int(r['truncated'])} | {vn(r['total_tokens'])} "
            f"| {cost} | {vn(r['total_s'])} s |"
        )

    n = len(ok)
    zero = ok["rounds_to_zero"]
    lines += ["", "## Tự sửa và rớt cổng", ""]
    if n:
        dist = [f"{int(k)} vòng sửa: {int((zero == k).sum())} ca" for k in sorted(zero.dropna().unique())]
        dist.append(f"vẫn còn lỗi chặn sau {int(ok['max_repairs'].max())} vòng: {int(zero.isna().sum())} ca")
        reached = zero.dropna()
        lines += [
            "- Số vòng sửa để về 0 lỗi chặn — " + " · ".join(dist),
            f"- Trung bình số vòng sửa của các ca đạt: {vn(reached.mean(), 2) if len(reached) else '—'}",
            f"- Tỷ lệ rớt cổng (hết vòng sửa vẫn còn lỗi chặn): {int(ok['dropped'].sum())}/{n} "
            f"({ok['dropped'].mean():.0%})",
            f"- Ca có lượt dựng cây trả JSON hỏng / bị cắt vì chạm trần token ra: {int(ok['json_truncated'].sum())}/{n}",
            "",
            "| Lỗi trọng điểm | Tổng ở lần sinh đầu | Tổng sau cùng | Số ca rớt còn lỗi này |",
            "|---|--:|--:|--:|",
        ]
        for c in FOCUS:
            still = int(((ok[f"final_{c}"] > 0) & ok["dropped"]).sum())
            lines.append(f"| {c} | {int(ok[f'first_{c}'].sum())} | {int(ok[f'final_{c}'].sum())} | {still} |")
        other: dict[str, int] = {}
        for raw in ok["final_blockers_by_metric"].dropna():
            for code, cnt in json.loads(raw).items():
                if code not in FOCUS:
                    other[code] = other.get(code, 0) + cnt
        if other:
            lines += ["", "Lỗi chặn khác còn lại sau cùng: " + ", ".join(f"{k} × {v}" for k, v in sorted(other.items()))]

    lines += [
        "", "## Tương quan với số từ (Pearson, theo từng ca đo)", "",
        "| Chỉ số | r |", "|---|--:|",
        *[f"| {name} | {_corr(ok, col)} |" for col, name in [
            ("claims", "Số claim"), ("nodes", "Số nút"), ("claims_per_1k_words", "Claim / 1K từ"),
            ("claim_use_rate", "Tỷ lệ claim được nút dùng"),
            ("A6_sibling_jaccard", "A6 · độ lẫn nhánh anh em"), ("C5_redundancy", "C5 · trùng nội dung"),
            ("blockers_first", "Lỗi chặn lần sinh đầu"), ("total_tokens", "Tổng token"), ("total_s", "Thời gian"),
        ]],
        "",
        "Ít bậc đo thì r chỉ để định hướng, không có ý nghĩa thống kê.",
    ]
    errors = df[df["error"].notna()]
    if len(errors):
        lines += ["", "## Ca lỗi", "", *[f"- `{r.file}` #{r.repeat}: {r.error}" for r in errors.itertuples()]]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", type=Path, default=OUT_CSV)
    ap.add_argument("--out-dir", type=Path, default=None, help="mặc định: thư mục chứa CSV")
    args = ap.parse_args()
    out = args.out_dir or args.csv.parent
    out.mkdir(parents=True, exist_ok=True)
    df, ok = load(args.csv)
    if ok.empty:
        raise SystemExit("Chưa có ca đo hợp lệ nào trong CSV")
    t = per_tier(ok)
    fig_volume(t, out / "fig1_volume.png")
    fig_blockers(t, out / "fig2_blockers.png")
    fig_shape(t, out / "fig3_shape.png")
    (out / "scale_summary.md").write_text(summary_md(df, ok, t, args.csv.resolve()), encoding="utf-8")
    print(f"đã ghi 3 biểu đồ + scale_summary.md vào {out}")


if __name__ == "__main__":
    main()
