"""Công cụ scale test (eval/scale): bộ tài liệu theo bậc, một ca đo chạy qua builder thật với client giả,
CSV và báo cáo phân tích. Không gọi model."""

import csv
import json
import re

import pytest

from eval.scale import eval_scale as es
from src.scenario.generator import EXTRACT_SYSTEM
from tests.scenario_fakes import FakeCompletion


class FakeClient:
    """Trích claim có dẫn nguồn và viết lời thoại theo từng lô; cấu trúc do builder thật dựng."""

    def __init__(self):
        self.calls = {"extract": 0, "build": 0}
        self.chat = type("C", (), {"completions": type("P", (), {"create": staticmethod(self._create)})()})()

    def _create(self, **kw):
        if kw["messages"][0]["content"] == EXTRACT_SYSTEM:
            self.calls["extract"] += 1
            chunk = re.search(r"<tai_lieu[^>]*>\n(.*)\n</tai_lieu>", kw["messages"][1]["content"], re.S).group(1)
            lines = [ln.strip() for ln in chunk.splitlines() if re.search(r"\d", ln) and len(ln.strip()) >= 20]
            claims = [{"text": f"Dữ kiện: {ln[:120]}", "category": "gia", "source_span": ln} for ln in lines[:2]]
            return FakeCompletion(json.dumps({"claims": claims}, ensure_ascii=False))
        self.calls["build"] += 1
        rows = json.loads(kw["messages"][1]["content"])
        return FakeCompletion(json.dumps({"dialogues": [
            {"intent": r["intent"], "question": f"Về {r['subject']}, anh/chị muốn làm rõ thêm phần nào?",
             "examples": [f"Tôi còn băn khoăn {r['subject']}.", f"Giải thích rõ hơn về {r['subject']}."]} for r in rows
        ]}, ensure_ascii=False))


def test_bo_tai_lieu_theo_bac_tat_dinh_long_nhau_va_danh_dau_phan_tong_hop(tmp_path):
    m1 = es.build_corpus([600, 1500, 6000], tmp_path / "a")
    m2 = es.build_corpus([600, 1500, 6000], tmp_path / "b")
    assert m1 == m2
    texts = [(tmp_path / "a" / m["file"]).read_text(encoding="utf-8") for m in m1]
    assert all(m["words"] >= m["target_words"] for m in m1)
    assert texts[0] in texts[1] and texts[1] in texts[2]  # bậc lớn chứa trọn bậc nhỏ: chỉ đổi khối lượng
    assert m1[0]["synthetic_share"] == 0 and m1[2]["synthetic_share"] > 0
    assert json.loads((tmp_path / "a" / "manifest.json").read_text(encoding="utf-8")) == m1


def test_bien_the_phan_khu_doi_du_kien_nhung_giu_ty_le_luat_dinh():
    src = ("| A-05.02 | 2.100.000.000 VNĐ | Tòa B |\n"
           "Giá đã gồm thuế VAT 10%, chưa gồm 2% Kinh phí bảo trì. Chiết khấu **8,0%**, vay tối đa 70%.\n"
           "Xem DOC_CSBH_2026_02.")
    out = es.variant(src, 1)
    assert "C1-05.02" in out and "Tòa C2" in out and "2.184.000.000 VNĐ" in out
    assert "VAT 10%" in out and "2% Kinh phí bảo trì" in out and "70%" in out
    assert "**9%**" in out and "DOC_CSBH_2026_02_PKC" in out


def test_mot_ca_do_chay_qua_builder_that_va_ghi_du_cot(tmp_path):
    doc = tmp_path / "w00600.md"
    es.build_corpus([600], tmp_path)
    client = FakeClient()
    row = es.run_case(doc, 1, client=client, chunk_chars=1500, max_repairs=1, synthetic_share=0.0,
                      runs_dir=tmp_path / "runs")
    assert row.get("error") is None, row.get("error")
    assert row["chunks"] == client.calls["extract"] >= 2
    assert row["claims"] > 0 and row["claims_rejected"] == 0
    assert row["nodes"] > 0 and row["A2_branching"] is not None and row["A9_min_depth"] is not None
    assert 0 < row["claim_use_rate"] <= 1 and row["claims_used"] <= row["claims"]
    assert row["attempts"] == 1 and client.calls["build"] == 2 and row["repair_rounds"] == 0
    assert row["blockers_first"] == 0 and not row["dropped"] and row["rounds_to_zero"] == 0
    first = json.loads(row["first_blockers_by_metric"])
    assert sum(first.values()) == row["blockers_first"]
    assert all(row[f"first_{c}"] == first.get(c, 0) for c in es.FOCUS)
    assert row["json_truncated"] is False
    detail = json.loads(next((tmp_path / "runs").glob("*.json")).read_text(encoding="utf-8"))
    assert [a["kind"] for a in detail["attempts"]] == ["sinh"]
    assert sum(len(a["batches"]) for a in detail["attempts"]) == client.calls["build"]
    assert detail["tree"]["nodes"] and len(detail["metrics"]) == 19

    out = tmp_path / "scale_metrics.csv"
    es.append_row(out, row)
    es.append_row(out, row)
    with out.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2 and list(rows[0]) == es.COLUMNS


def test_mot_ca_loi_khong_lam_hong_ca_khac(tmp_path):
    es.build_corpus([600], tmp_path)

    class Broken:
        chat = type("C", (), {"completions": type("P", (), {"create": staticmethod(
            lambda **kw: (_ for _ in ()).throw(TimeoutError("model treo")))})()})()

    row = es.run_case(tmp_path / "w00600.md", 1, client=Broken(), chunk_chars=1500, max_repairs=1)
    assert row["error"].startswith("TimeoutError") and row["words"] > 0 and row["total_s"] >= 0


def test_csv_khac_cot_thi_khong_ghi_lan(tmp_path):
    out = tmp_path / "old.csv"
    out.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        es.append_row(out, {"run_id": "x"})


def test_phan_tich_ve_3_bieu_do_va_bang_tong_hop(tmp_path):
    pytest.importorskip("pandas")
    pytest.importorskip("matplotlib")
    from eval.scale import analyze_scale as an

    es.build_corpus([600, 1500], tmp_path)
    out = tmp_path / "scale_metrics.csv"
    for name in ("w00600.md", "w01500.md"):
        for k in (1, 2):
            es.append_row(out, es.run_case(tmp_path / name, k, client=FakeClient(), chunk_chars=1500, max_repairs=1))
    df, ok = an.load(out)
    t = an.per_tier(ok)
    assert list(t["runs"]) == [2, 2]
    an.fig_volume(t, tmp_path / "f1.png")
    an.fig_blockers(t, tmp_path / "f2.png")
    an.fig_shape(t, tmp_path / "f3.png")
    assert all((tmp_path / f).stat().st_size > 10_000 for f in ("f1.png", "f2.png", "f3.png"))
    md = an.summary_md(df, ok, t, out)
    assert "| A8 |" in md and "Tỷ lệ rớt cổng" in md and "0/4 (0%)" in md
