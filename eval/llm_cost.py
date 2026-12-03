"""Đo token và chi phí từng vai LLM của agent kịch bản trên các model OpenAI — gọi API THẬT, tốn tiền thật.

    python eval/llm_cost.py --models gpt-4.1 gpt-5.6-luna      # đo, mỗi model ghi một file JSON
    python eval/llm_cost.py --report                          # gộp mọi file đã đo thành bảng Markdown

Mỗi model chạy trọn quy trình, mọi vai dùng cùng model đó:
  1. trích claim từ 4 tài liệu mẫu (src/scenario/samples.py)              vai extract
  2. dựng cây từ chính claim vừa trích, có vòng tự sửa                    vai build
  3. một phiên luyện trên CÙNG một cây đã qua cổng đo cho mọi model;      vai router + grader + customer
     sale trả lời bằng câu chuẩn của nút đang chờ, như một người tập giỏi
Mỗi lời gọi được ghi lại: vai, model, mức suy nghĩ, token vào / cache / ra / suy nghĩ, thời gian.
Chi phí cấu hình trộn model (vai này model A, vai kia model B) tính từ số đo từng vai, không phải chạy lại.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from openai import OpenAI  # noqa: E402

from src.config import get_settings  # noqa: E402
from src.scenario import coach, generator, store  # noqa: E402
from src.scenario.coach import PERSISTED_KEYS, fill_template, run_turn, start_session  # noqa: E402
from src.scenario.llm_client import ROLE_ENV, usage_of  # noqa: E402
from src.scenario.personas import resolve_profile  # noqa: E402
from src.scenario.samples import SAMPLE_DOCS  # noqa: E402
from src.scenario.schema import ScenarioTree  # noqa: E402
from src.scenario.seed import OBJECTION_TAXONOMY  # noqa: E402

OUT_DIR = ROOT / "eval" / "results" / "llm_cost"
REPORT = ROOT / "eval" / "results" / "llm_cost_report.md"

# USD / 1M token, bảng Standard, ngữ cảnh ngắn (<272K) — https://developers.openai.com/api/docs/pricing
# (đọc ngày 29/09/2026). Cột: input, cached input, cache write, output. Token suy nghĩ tính như output.
# Dòng 4.1 không tính phí ghi cache riêng → cache write = input.
PRICES: dict[str, tuple[float, float, float, float]] = {
    "gpt-4.1": (2.00, 0.50, 2.00, 8.00),
    "gpt-4.1-mini": (0.40, 0.10, 0.40, 1.60),
    "gpt-4.1-nano": (0.10, 0.025, 0.10, 0.40),
    "gpt-5.4-mini": (0.75, 0.075, 0.75, 4.50),
    "gpt-5.5": (5.00, 0.50, 5.00, 30.00),
    "gpt-5.6-sol": (2.00, 0.20, 2.50, 10.00),  # giá khuyến mãi, ít nhất tới 21/11/2026
    "gpt-5.6-terra": (2.00, 0.20, 2.50, 12.00),
    "gpt-5.6-luna": (0.20, 0.02, 0.25, 1.20),
}
DEFAULT_MODELS = ["gpt-4.1", "gpt-4.1-mini", "gpt-5.6-sol", "gpt-5.6-terra", "gpt-5.6-luna"]
PROFILE = {"preset": "de_dat"}  # khách dè dặt — hỏi lại nhiều, phiên dài vừa phải
USD_VND = 26_000  # giả định để quy đổi, sửa khi cần

ROLE_LABEL = {
    "extract": "Trích claim từ tài liệu",
    "build": "Sinh cây kịch bản (kể cả tự sửa)",
    "router": "Định tuyến chủ đề (route)",
    "grader": "Chấm câu sale + nhận giọng điệu (tông)",
    "customer": "Khách AI trả lời",
}
RUNTIME_ROLES = ("router", "grader", "customer")


# --------------------------------------------------------------------------- #
# Ghi lại từng lời gọi
# --------------------------------------------------------------------------- #

class Recorder:
    """Bọc client OpenAI: mọi lời gọi đi qua đây, ghi vai + token. An toàn khi chấm ∥ định tuyến chạy song song."""

    SYSTEM_ROLE = {coach.CUSTOMER_SYSTEM: "customer", coach.ROUTER_SYSTEM: "router", coach.GRADE_SYSTEM: "grader",
                   generator.EXTRACT_SYSTEM: "extract"}

    def __init__(self, inner: OpenAI):
        self._inner = inner
        self._lock = threading.Lock()
        self.calls: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw: Any) -> Any:
        system = kw["messages"][0]["content"]
        role = self.SYSTEM_ROLE.get(system, "build")  # prompt dựng cây / tự sửa ghép theo taxonomy
        rec: dict[str, Any] = {"role": role, "model": kw["model"], "effort": kw.get("reasoning_effort")}
        t0 = time.perf_counter()
        try:
            res = self._inner.chat.completions.create(**kw)
        except Exception as e:
            rec.update(ms=round((time.perf_counter() - t0) * 1000), error=f"{type(e).__name__}: {str(e)[:300]}")
            with self._lock:
                self.calls.append(rec)
            raise
        rec.update(ms=round((time.perf_counter() - t0) * 1000), finish=res.choices[0].finish_reason, **usage_of(res))
        with self._lock:
            self.calls.append(rec)
        return res


def cost_of(call: dict[str, Any]) -> float:
    p_in, p_cached, p_write, p_out = PRICES[call["model"]]
    cached, written = call.get("cached", 0), call.get("cache_write", 0)
    fresh = call.get("prompt", 0) - cached - written
    return (fresh * p_in + cached * p_cached + written * p_write + call.get("completion", 0) * p_out) / 1e6


# --------------------------------------------------------------------------- #
# Chạy một model
# --------------------------------------------------------------------------- #

def practice_tree() -> tuple[ScenarioTree, str]:
    """Cây mới nhất đã qua cổng đo trong kho — mọi model luyện trên cùng một cây."""
    for version in reversed(sorted(p.stem for p in (store.PROJECTS / "demo" / "trees").glob("*.json"))):
        report = store.load_report("demo", version) or {}
        if report.get("passed"):
            return ScenarioTree.model_validate(store.load_tree("demo", version)), version
    raise SystemExit("Kho chưa có cây nào qua cổng đo — dựng cây ở trang /scenario/ trước")


def run_model(model: str, turns: int) -> dict[str, Any]:
    if model not in PRICES:
        raise SystemExit(f"Chưa có giá của {model} trong PRICES")
    s = get_settings()
    s.llm_provider = "openai"
    for env in ROLE_ENV.values():
        os.environ[env] = model
    rec = Recorder(OpenAI(api_key=s.openai_api_key, max_retries=3))
    out: dict[str, Any] = {"model": model, "at": datetime.now().isoformat(timespec="seconds")}

    # 1 · trích claim
    claims = []
    for name, doc in SAMPLE_DOCS.items():
        r = generator.extract_claims(doc, doc_name=name, project_id="bench", client=rec,
                                     max_chars=s.scenario_chunk_chars)
        claims += r.claims
    for i, c in enumerate(claims, start=1):
        # mỗi tài liệu đánh số từ C001 — gộp nhiều tài liệu thì đánh lại như giao diện /scenario/ làm
        c.id, c.approved, c.approved_by = f"C{i:03d}", True, "bench"
    out["extract"] = {"docs": len(SAMPLE_DOCS), "doc_chars": sum(map(len, SAMPLE_DOCS.values())), "claims": len(claims)}
    print(f"[{model}] trích {len(claims)} claim", flush=True)

    # 2 · dựng cây
    b = generator.build_tree_from_claims(claims, OBJECTION_TAXONOMY, project_id="bench", title="Sunrise",
                                         client=rec, max_repairs=s.scenario_max_repairs)
    out["build"] = {"passed": b.passed, "verdict": b.verdict, "attempts": len(b.attempts),
                    "nodes": len(b.tree.nodes) if b.tree else 0, "edges": len(b.tree.edges) if b.tree else 0,
                    "errors": b.errors[:5]}
    print(f"[{model}] dựng cây: {b.verdict} · {len(b.attempts)} vòng hội thoại", flush=True)

    # 3 · phiên luyện trên cây chung
    tree, version = practice_tree()
    profile = resolve_profile(PROFILE)
    result = start_session(tree, profile, max_turns=s.scenario_max_turns, client=rec)
    state = {k: result[k] for k in PERSISTED_KEYS if k in result}
    scores: list[int] = []
    played = 0
    while played < turns and not result.get("done") and result.get("expected_node"):
        sale = fill_template(tree, tree.node(result["expected_node"]))
        result = run_turn(tree, profile, state, sale, max_turns=s.scenario_max_turns, client=rec)
        state = {k: result[k] for k in PERSISTED_KEYS if k in result}
        scores.append(result["grade"]["score"])
        played += 1
    out["coach"] = {"tree": version, "profile": PROFILE, "turns": played, "scores": scores,
                    "done": bool(result.get("done")), "outcome": result.get("outcome")}
    print(f"[{model}] phiên luyện: {played} lượt · điểm {scores} · {result.get('outcome')}", flush=True)

    out["calls"] = rec.calls
    out["cost_usd"] = round(sum(cost_of(c) for c in rec.calls if "error" not in c), 6)
    return out


# --------------------------------------------------------------------------- #
# Báo cáo
# --------------------------------------------------------------------------- #

def _usd(x: float) -> str:
    return f"${x:.4f}" if x < 0.1 else f"${x:.3f}"


def _n(x: float) -> str:
    """Số nguyên kiểu Việt: 12.345"""
    return f"{x:,.0f}".replace(",", ".")


def _vnd(x: float) -> str:
    return f"{_n(x * USD_VND)} đ"


def _wait_ms(x: dict[str, dict[str, Any]], mix: dict[str, str] | None = None) -> float:
    """Chấm ∥ định tuyến chạy song song, khách nói sau → người tập chờ max(chấm, định tuyến) + khách."""
    def ms(role: str) -> float:
        return (x[mix[role]][role] if mix else x[role])["ms"]
    return max(ms("grader"), ms("router")) + ms("customer")


def summarize(run: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Mỗi vai: số lời gọi, token trung bình mỗi lời gọi, chi phí mỗi ĐƠN VỊ (bộ tài liệu, cây, lượt luyện)."""
    by_role: dict[str, list[dict]] = defaultdict(list)
    for c in run["calls"]:
        if "error" not in c:
            by_role[c["role"]].append(c)
    turns = max(run["coach"]["turns"], 1)
    out = {}
    for role, calls in by_role.items():
        n = len(calls)
        total = sum(cost_of(c) for c in calls)
        # vai trong phiên: tính theo mỗi lượt sale; lời mở đầu của khách chia đều vào các lượt
        unit = turns if role in RUNTIME_ROLES else 1
        out[role] = {
            "calls": n,
            "prompt": sum(c.get("prompt", 0) for c in calls) / n,
            "cached": sum(c.get("cached", 0) for c in calls) / n,
            "completion": sum(c.get("completion", 0) for c in calls) / n,
            "reasoning": sum(c.get("reasoning", 0) for c in calls) / n,
            "ms": statistics.median(c["ms"] for c in calls),
            "cost_total": total,
            "cost_unit": total / unit,
            "calls_unit": n / unit,
        }
    return out


def build_report(runs: list[dict[str, Any]]) -> str:
    models = [r["model"] for r in runs]
    summ = {r["model"]: summarize(r) for r in runs}
    spent = sum(r["cost_usd"] for r in runs)
    lines = [
        "# Chi phí token của agent kịch bản theo từng vai LLM",
        "",
        f"Đo ngày {datetime.now():%d/%m/%Y} bằng `python eval/llm_cost.py` trên key OpenAI của dự án — số liệu từ "
        f"trường `usage` của từng lời gọi thật, không ước lượng. Tổng tiền đã tốn để đo: **{_usd(spent)}**.",
        "",
        "Giá: bảng Standard của OpenAI, ngữ cảnh ngắn (<272K), USD / 1M token — "
        "[developers.openai.com/api/docs/pricing](https://developers.openai.com/api/docs/pricing), đọc ngày 29/09/2026. "
        f"Token suy nghĩ tính theo giá output. Quy đổi 1 USD = {_n(USD_VND)} đ (giả định).",
        "",
        "| Model | Input | Cached input | Ghi cache | Output |",
        "|---|--:|--:|--:|--:|",
        *[f"| `{m}` | ${PRICES[m][0]:.2f} | ${PRICES[m][1]:.3f} | ${PRICES[m][2]:.2f} | ${PRICES[m][3]:.2f} |"
          for m in models],
        "",
        "`gpt-5.6-sol` đang ở giá khuyến mãi (ít nhất tới 21/11/2026).",
        "",
        "## Cách đo",
        "",
        f"Mỗi model chạy trọn quy trình với **mọi vai dùng cùng model đó**: trích claim từ "
        f"{runs[0]['extract']['docs']} tài liệu mẫu ({_n(runs[0]['extract']['doc_chars'])} ký tự), dựng cây từ chính "
        f"claim vừa trích (tối đa {get_settings().scenario_max_repairs} vòng tự sửa), rồi một phiên luyện với khách "
        f"`{PROFILE['preset']}` trên cùng một cây đã qua cổng đo (`{runs[0]['coach']['tree']}`). "
        "Sale trả lời bằng câu chuẩn của nút đang chờ.",
        "",
        "Mức suy nghĩ của dòng GPT-5.6: trích claim / dựng cây `low`, ba vai trong phiên luyện `none` "
        "(mặc định trong `src/scenario/llm_client.py`, đổi bằng `OPENAI_REASONING_EFFORT`).",
        "",
        "## 1 · Chi phí theo vai",
        "",
        "Đơn vị: trích claim — một bộ tài liệu; sinh cây — một cây; ba vai còn lại — **một lượt** sale nói "
        "(lời mở đầu của khách đã chia đều vào các lượt).",
        "",
        "| Vai | Đơn vị | " + " | ".join(f"`{m}`" for m in models) + " |",
        "|---|---|" + "--:|" * len(models),
    ]
    for role in ("extract", "build", *RUNTIME_ROLES):
        unit = "1 lượt" if role in RUNTIME_ROLES else ("1 bộ tài liệu" if role == "extract" else "1 cây")
        cells = [_usd(summ[m][role]["cost_unit"]) if role in summ[m] else "—" for m in models]
        lines.append(f"| {ROLE_LABEL[role]} | {unit} | " + " | ".join(cells) + " |")
    turn_cells = [_usd(sum(summ[m][k]["cost_unit"] for k in RUNTIME_ROLES if k in summ[m])) for m in models]
    lines.append("| **Cả một lượt luyện** (route + chấm + khách) | 1 lượt | "
                 + " | ".join(f"**{c}**" for c in turn_cells) + " |")
    lines += [
        "",
        "## 2 · Token trung bình mỗi lời gọi",
        "",
        "`vào` gồm cả phần đọc từ cache; `ra` gồm cả token suy nghĩ (trong ngoặc). Thời gian là trung vị mỗi lời gọi.",
        "",
        "| Vai | Model | Lời gọi | Vào | Từ cache | Ra (suy nghĩ) | Thời gian |",
        "|---|---|--:|--:|--:|--:|--:|",
    ]
    for role in ("extract", "build", *RUNTIME_ROLES):
        for m in models:
            x = summ[m].get(role)
            if not x:
                continue
            lines.append(f"| {ROLE_LABEL[role]} | `{m}` | {x['calls']} | {_n(x['prompt'])} | {_n(x['cached'])} | "
                         f"{_n(x['completion'])} ({_n(x['reasoning'])}) | {x['ms'] / 1000:.1f} s |")

    lines += [
        "",
        "## 3 · Tổng hợp theo model",
        "",
        "| Model | Dựng 1 kịch bản (trích + sinh cây) | 1 lượt luyện | Phiên 10 lượt | Phiên 10 lượt (VND) | "
        "Chờ mỗi lượt* | Cây qua cổng đo | Điểm trung bình** |",
        "|---|--:|--:|--:|--:|--:|---|--:|",
    ]
    for r in runs:
        m, x = r["model"], summ[r["model"]]
        build = sum(x[k]["cost_unit"] for k in ("extract", "build") if k in x)
        turn = sum(x[k]["cost_unit"] for k in RUNTIME_ROLES if k in x)
        wait = _wait_ms(x)
        scores = r["coach"]["scores"]
        lines.append(
            f"| `{m}` | {_usd(build)} | {_usd(turn)} | {_usd(turn * 10)} | {_vnd(turn * 10)} | {wait / 1000:.1f} s | "
            f"{'✅' if r['build']['passed'] else '❌'} {r['build']['verdict']} ({r['build']['attempts']} lần gọi) | "
            f"{statistics.mean(scores) if scores else 0:.0f} ({len(scores)} lượt) |"
        )
    lines += [
        "",
        "\\* trung vị của thời gian model trả lời, chưa gồm nhận giọng (ElevenLabs) và đọc giọng (TTS).  ",
        "\\*\\* sale luôn đọc câu chuẩn của nút đang chờ. Khi khách hỏi dồn cùng một ý, sale lặp lại đúng câu cũ "
        "nên các lượt sau bị chấm thấp hơn. Mỗi model gặp một diễn biến phiên khác nhau (vai khách cũng đổi model), nên "
        "cột này chỉ cho thấy vai chấm hoạt động, **không dùng để so chất lượng model**.",
        "",
    ]

    # ---- cấu hình trộn
    def mix(build: str, grader: str, runtime: str) -> dict[str, str]:
        return {"extract": build, "build": build, "grader": grader, "customer": runtime, "router": runtime}

    mixes = {
        "**Mặc định mới**: `terra` trích + dựng · `gpt-4.1` chấm · `gpt-4.1-mini` khách + route":
            mix("gpt-5.6-terra", "gpt-4.1", "gpt-4.1-mini"),
        "Tiết kiệm: `terra` trích + dựng · `gpt-4.1-mini` cả phiên": mix("gpt-5.6-terra", "gpt-4.1-mini", "gpt-4.1-mini"),
        "Rẻ nhất mà cây vẫn qua cổng: `terra` trích + dựng · `luna` cả phiên":
            mix("gpt-5.6-terra", "gpt-5.6-luna", "gpt-5.6-luna"),
        "`sol` trích + dựng · `luna` cả phiên": mix("gpt-5.6-sol", "gpt-5.6-luna", "gpt-5.6-luna"),
        "Mặc định cũ: `gpt-4.1` trích + dựng + chấm · `gpt-4.1-mini` khách + route":
            mix("gpt-4.1", "gpt-4.1", "gpt-4.1-mini"),
        "Toàn bộ `gpt-4.1`": mix("gpt-4.1", "gpt-4.1", "gpt-4.1"),
        "Toàn bộ `gpt-5.6-terra`": mix("gpt-5.6-terra", "gpt-5.6-terra", "gpt-5.6-terra"),
        "Toàn bộ `gpt-5.6-luna` — cây KHÔNG qua cổng đo": mix("gpt-5.6-luna", "gpt-5.6-luna", "gpt-5.6-luna"),
    }
    lines += [
        "## 4 · Cấu hình trộn model và dự toán theo tháng",
        "",
        "Tính từ số đo từng vai ở mục 1 (không chạy lại). Dự toán tháng: **20 kịch bản** được dựng + "
        "**1.000 phiên luyện × 10 lượt**.",
        "",
        "| Cấu hình | Dựng 1 kịch bản | Phiên 10 lượt | Chờ mỗi lượt | Tháng (USD) | Tháng (VND) |",
        "|---|--:|--:|--:|--:|--:|",
    ]
    for name, combo in mixes.items():
        if any(m not in summ or role not in summ[m] for role, m in combo.items()):
            continue
        build = sum(summ[combo[k]][k]["cost_unit"] for k in ("extract", "build"))
        session = 10 * sum(summ[combo[k]][k]["cost_unit"] for k in RUNTIME_ROLES)
        month = 20 * build + 1000 * session
        lines.append(f"| {name} | {_usd(build)} | {_usd(session)} | {_wait_ms(summ, combo) / 1000:.1f} s | "
                     f"${month:,.2f} | {_vnd(month)} |")
    lines += [
        "",
        "## Lưu ý",
        "",
        "- Tài liệu mẫu rất ngắn. Chi phí **trích claim tăng gần tuyến tính theo độ dài tài liệu** (mỗi 3.500 ký tự "
        "một lời gọi); **sinh cây tăng theo số claim**.",
        "- Prompt vai trong phiên dài dần theo lịch sử hội thoại, nên lượt về cuối đắt hơn lượt đầu. Bảng lấy trung "
        "bình trên cả phiên.",
        "- Cache của OpenAI chỉ áp dụng cho phần đầu prompt giống nhau từ 1.024 token trở lên. Dòng GPT-5.6 tính phí "
        "**ghi cache** cao hơn input thường; cột «Từ cache» cho biết phần được giảm giá.",
        "- Chưa gồm: giọng đọc của khách (Gemini TTS khi dùng Chrome; Edge dùng giọng có sẵn, miễn phí) và nhận "
        "giọng (ElevenLabs, tính phí theo thời lượng audio).",
        "",
    ]
    errors = [(r["model"], c) for r in runs for c in r["calls"] if "error" in c]
    if errors:
        lines += ["## Lời gọi lỗi khi đo", ""]
        lines += [f"- `{m}` · {c['role']}: {c['error']}" for m, c in errors]
        lines.append("")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="*", default=None, help=f"mặc định: {' '.join(DEFAULT_MODELS)}")
    ap.add_argument("--turns", type=int, default=8, help="số lượt sale trong phiên luyện")
    ap.add_argument("--report", action="store_true", help="chỉ gộp các file đã đo thành báo cáo")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not args.report:
        for model in args.models or DEFAULT_MODELS:
            run = run_model(model, args.turns)
            path = OUT_DIR / f"{model}.json"
            path.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[{model}] tốn {_usd(run['cost_usd'])} → {path.relative_to(ROOT)}", flush=True)
        return
    order = {m: i for i, m in enumerate(DEFAULT_MODELS)}
    runs = sorted((json.loads(p.read_text(encoding="utf-8")) for p in OUT_DIR.glob("*.json")),
                  key=lambda r: order.get(r["model"], 99))
    if not runs:
        raise SystemExit("Chưa có số đo — chạy không kèm --report trước")
    REPORT.write_text(build_report(runs), encoding="utf-8")
    print(f"đã ghi {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
