"""Chế độ dựng cây: chia tài liệu khi trích claim, vòng tự sửa sau cổng đo — không gọi model thật."""

import json
import re

from src.scenario.generator import chunk_document, extract_claims
from src.scenario.metrics import (
    evaluate,
    first_objection_handlers,
    m_handoff_present,
    m_min_depth,
)
from src.scenario.samples import SAMPLE_DOCS
from src.scenario.seed import OBJECTION_TAXONOMY, build_tree
from tests.scenario_fakes import FakeCompletion, ReplayClient
from tests.scenario_trees import narrow_deep_tree, wide_shallow_tree

DOC = "\n\n".join(SAMPLE_DOCS.values())


# --------------------------------------------------------------------------- #
# Chia tài liệu
# --------------------------------------------------------------------------- #


def test_chia_tai_lieu_khong_mat_ky_tu_va_dung_nguong():
    chunks = chunk_document(DOC, max_chars=500)
    assert "".join(chunks) == DOC
    assert len(chunks) > 3
    assert all(len(c) <= 500 for c in chunks)


def test_chia_theo_tieu_de_truoc():
    doc = "BẢNG GIÁ\nĐơn giá từ 52 triệu.\n\nCHÍNH SÁCH VAY\nHỗ trợ vay 70%.\n"
    assert chunk_document(doc, max_chars=60) == ["BẢNG GIÁ\nĐơn giá từ 52 triệu.\n\n", "CHÍNH SÁCH VAY\nHỗ trợ vay 70%.\n"]


def test_doan_dai_khong_co_tieu_de_van_bi_cat():
    doc = ("Một câu rất dài về chính sách bán hàng. " * 60).strip()
    chunks = chunk_document(doc, max_chars=400)
    assert "".join(chunks) == doc and all(len(c) <= 400 for c in chunks)


# --------------------------------------------------------------------------- #
# Trích claim theo phần
# --------------------------------------------------------------------------- #


def _chunk_of(kw) -> str:
    return re.search(r"<tai_lieu[^>]*>\n(.*)\n</tai_lieu>", kw["messages"][1]["content"], re.S).group(1)


def _claims_from_chunk(kw, *, bogus=True, repeat=False):
    lines = [x.strip() for x in _chunk_of(kw).splitlines() if len(x.strip()) >= 15]
    claims = [{"text": f"Claim: {ln}", "category": "gia", "source_span": ln} for ln in lines[:2]]
    if repeat and claims:
        claims.append(dict(claims[0]))
    if bogus:
        claims.append({"text": "Claim bịa ra hoàn toàn", "category": "gia", "source_span": "câu này không có trong tài liệu"})
    return FakeCompletion(json.dumps({"claims": claims}, ensure_ascii=False))


def test_trich_claim_tu_moi_phan_va_loai_trich_dan_bia():
    client = ReplayClient([_claims_from_chunk])
    r = extract_claims(DOC, doc_name="all.txt", project_id="t", client=client, max_chars=800)
    assert r.chunks == len(client.requests) > 1
    assert len(r.rejected) == r.chunks  # mỗi phần một trích dẫn bịa, đều bị loại
    assert [c.id for c in r.claims] == [f"C{i:03d}" for i in range(1, len(r.claims) + 1)]
    # claim đến từ cả những phần cuối tài liệu, không chỉ phần đầu
    last_chunk = chunk_document(DOC, 800)[-1]
    assert any(c.source_span in last_chunk for c in r.claims)


def test_trich_trung_o_ranh_gioi_thi_gop():
    client = ReplayClient([lambda kw: _claims_from_chunk(kw, bogus=False, repeat=True)])
    r = extract_claims(DOC, doc_name="all.txt", project_id="t", client=client, max_chars=800)
    assert r.duplicates == r.chunks
    assert len({c.source_span for c in r.claims}) == len(r.claims)


def test_phan_bi_cat_vi_het_token_thi_chia_doi_trich_lai():
    def respond(kw):
        if len(_chunk_of(kw)) > 700:  # phần dài: model hết token ra giữa chừng
            return FakeCompletion('{"claims": [{"text": "bị cắt', finish_reason="length")
        return _claims_from_chunk(kw, bogus=False)

    client = ReplayClient([respond])
    r = extract_claims(DOC, doc_name="all.txt", project_id="t", client=client, max_chars=1200)
    assert len(client.requests) > r.chunks  # đã gọi lại cho từng nửa
    assert r.claims and not r.warnings


# --------------------------------------------------------------------------- #
# Vòng tự sửa
# --------------------------------------------------------------------------- #

def _codes(results, metric):
    return [f.severity for r in results for f in r.findings if f.metric == metric]


def test_cay_rong_nong_bi_cong_do_chan():
    results = evaluate(wide_shallow_tree(), OBJECTION_TAXONOMY)
    assert "blocker" in _codes(results, "A8")  # gốc rẽ 5 rào cản
    assert "blocker" in _codes(results, "A9")  # gốc → trả lời → chốt: 3 nút
    assert "blocker" in _codes(results, "A10")  # xử lý rào cản đầu tiên nối thẳng tới chốt


def test_cay_hep_sau_qua_ca_ba_chi_so_hinh_dang():
    tree = narrow_deep_tree()
    results = evaluate(tree, OBJECTION_TAXONOMY)
    for metric in ("A8", "A9", "A10"):
        assert _codes(results, metric) == [], metric
    assert m_min_depth(tree).value == 5
    assert first_objection_handlers(tree, OBJECTION_TAXONOMY) == {"N011", "N021"}


def test_c3_tinh_ca_nguoi_that_cach_mot_nut_giang_co():
    """A10 cấm nút pháp lý đầu tiên nối thẳng tới chuyển người; C3 không được phạt đúng thiết kế đó."""
    assert _codes([m_handoff_present(narrow_deep_tree())], "C3") == []


def test_bo_do_giu_16_chi_so_cu_them_3_chi_so_hinh_dang():
    names = [r.name.split(" ·")[0] for r in evaluate(build_tree(), OBJECTION_TAXONOMY)]
    assert names == ["A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10",
                     "B1", "B2", "B3", "B4", "C1", "C2", "C3", "C4", "C5"]
