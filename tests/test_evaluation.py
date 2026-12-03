"""Tờ phao (tiến trình 1) và hậu kiểm nền (tiến trình 2) — phần không cần database."""

from datetime import date
from unittest.mock import patch

from fastapi import HTTPException

from backend.services import evaluation
from backend.services.cheat_sheet import MAX_CHARS, _chunk_facts, format_cheat_sheet, pick_facts
from backend.services.evaluation import check_sale_turns, customer_number_flags

TURNS = [
    {"turn_no": 1, "speaker": "customer", "text": "Chào em, chị muốn hỏi căn 2 phòng ngủ."},
    {"turn_no": 2, "speaker": "sale", "text": "Dạ em chào chị ạ."},
    {"turn_no": 3, "speaker": "customer", "text": "Giá bao nhiêu em?"},
    {"turn_no": 4, "speaker": "sale", "text": "Dạ căn 2PN giá 3,2 tỷ, chiết khấu 10% chị ạ."},
    {"turn_no": 5, "speaker": "customer", "text": "Tài liệu ghi 20% mà em?"},
]


def test_chunk_facts_keep_heading_and_table_columns_and_skip_chit_chat():
    content = ("# Bảng giá\n## Căn hộ\n| Loại căn | Diện tích | Giá |\n| 2PN | 68 m² | 3,2 tỷ |\n"
               "Dự án rất đẹp và yên tĩnh.\n- Chiết khấu thanh toán sớm 20% tổng giá trị")
    assert list(_chunk_facts(content)) == [
        "Căn hộ: Loại căn: 2PN; Diện tích: 68 m²; Giá: 3,2 tỷ",
        "Căn hộ: Chiết khấu thanh toán sớm 20% tổng giá trị",
    ]


def test_long_table_row_drops_trailing_cells_instead_of_cutting_a_number():
    content = ("## DANH SÁCH CHI TIẾT 8 CĂN HỘ ĐỢT MỞ BÁN\n"
               "| Mã căn | Loại căn hộ | Diện tích thông thủy | Giá niêm yết (Đã gồm VAT, chưa gồm KPBT) | Trạng thái | Ghi chú |\n"
               "| A-18.01 | 2PN+1 (2 phòng ngủ, 2 WC, 1 phòng đa năng) | 74,5 m² | **3.203.500.000 VNĐ** | Đã đặt cọc | "
               + "Căn góc, hướng ban công Đông Nam, view sông và công viên nội khu " * 3 + "|")
    [fact] = list(_chunk_facts(content))
    assert fact == ("DANH SÁCH CHI TIẾT 8 CĂN HỘ ĐỢT MỞ BÁN: Mã căn: A-18.01; Loại căn hộ: 2PN+1 (2 phòng ngủ, 2 WC, "
                    "1 phòng đa năng); Diện tích thông thủy: 74,5 m²; Giá niêm yết: 3.203.500.000 VNĐ; "
                    "Trạng thái: Đã đặt cọc")
    long_line = "Chiết khấu " + "thanh toán sớm 95% giá trị căn hộ " * 12 + "là 8,0%"
    assert not list(_chunk_facts(long_line))[0].endswith(("8,", "8,0"))  # câu dài cắt ở khoảng trắng


def test_pick_facts_puts_claims_first_then_alternates_documents_within_budget():
    long_price_list = [(f"Căn A-{i:02d} giá {i},1 tỷ " + "x" * 200, f"bang_hang.md:{i}") for i in range(60)]
    policy = [("Chiết khấu thanh toán sớm 8%", "chinh_sach.md:25"), ("Hỗ trợ lãi suất 0% 18 tháng", "chinh_sach.md:30")]
    claims = [("Bàn giao Quý 4/2027", "tien_do.md"), ("Bàn giao  quý 4/2027", "tien_do.md")]  # trùng sau chuẩn hoá
    facts, truncated = pick_facts(claims, [long_price_list, policy])
    texts = [f["text"] for f in facts]
    assert texts[0] == "Bàn giao Quý 4/2027" and "Bàn giao  quý 4/2027" not in texts
    assert "Chiết khấu thanh toán sớm 8%" in texts and "Hỗ trợ lãi suất 0% 18 tháng" in texts
    assert truncated and sum(len(t) for t in texts) <= MAX_CHARS


def test_cheat_sheet_prompt_lists_sources_and_says_when_it_is_empty():
    sheet = {"on": "2026-10-02", "truncated": True, "facts": [{"text": "Bàn giao Quý 4/2027", "source": "tien_do.md:3"}]}
    text = format_cheat_sheet(sheet)
    assert '<to_phao ngay_hieu_luc="2026-10-02">' in text and "1. Bàn giao Quý 4/2027 [tien_do.md:3]" in text
    assert "cắt bớt" in text
    assert "không được nói sale sai" in format_cheat_sheet({"facts": []})


def test_customer_numbers_must_come_from_cheat_sheet_persona_or_earlier_sale_turns():
    sheet = {"facts": [{"text": "Chiết khấu thanh toán sớm 20%; phí quản lý 15.000 đồng/m²", "source": "cs.md"}]}
    turns = TURNS + [
        {"turn_no": 6, "speaker": "sale", "text": "Dạ em xin lỗi."},
        {"turn_no": 7, "speaker": "customer", "text": "Ngân sách chị 12 tỷ, phí 15000 nghìn, căn 3,2 tỷ vẫn ổn."},
        {"turn_no": 8, "speaker": "customer", "text": "Mà lãi suất 7% năm đúng không, bàn giao trong 18 tháng à?"},
    ]
    flags = customer_number_flags(turns, sheet, '{"traits": {"ngan_sach": "10-12 tỷ"}}')
    assert flags == [{"turn_no": 8, "numbers": ["18", "7"]}]


def test_customer_cannot_borrow_a_number_the_sale_says_later():
    turns = [{"turn_no": 1, "speaker": "customer", "text": "Nghe nói chiết khấu 10% hả em?"},
             {"turn_no": 2, "speaker": "sale", "text": "Dạ 10% ạ."}]
    assert customer_number_flags(turns, None, "") == [{"turn_no": 1, "numbers": ["10"]}]


def test_check_sale_turns_skips_chit_chat_and_still_checks_when_classifier_fails():
    seen = []

    def classify(history, text):
        seen.append((len(history), text))
        if "chào" in text:
            return False
        raise HTTPException(status_code=503, detail="router down")

    def check(tenant, project, on, claim):
        assert (tenant, project, on) == ("t1", "P1", date(2026, 10, 2))
        return {"verdict": "INCORRECT", "document_id": "CS", "chunk_id": 7, "source_path": "cs.md",
                "source_line": 3, "evidence_quote": "Chiết khấu 20%", "explanation": "Tài liệu ghi 20%"}

    with patch.object(evaluation, "classify_has_claim", side_effect=classify), \
            patch.object(evaluation, "fact_check", side_effect=check) as checker:
        results = check_sale_turns("t1", "P1", date(2026, 10, 2), TURNS)
    assert sorted(seen) == [(1, "Dạ em chào chị ạ."), (3, "Dạ căn 2PN giá 3,2 tỷ, chiết khấu 10% chị ạ.")]
    checker.assert_called_once()
    assert results == [{"turn_no": 4, "claim": TURNS[3]["text"], "verdict": "INCORRECT", "document_id": "CS",
                        "chunk_id": 7, "source_path": "cs.md", "source_line": 3,
                        "evidence_quote": "Chiết khấu 20%", "explanation": "Tài liệu ghi 20%"}]


def test_enqueue_persists_scoring_job():
    with patch("backend.services.platform_jobs.enqueue") as persist:
        evaluation.enqueue("t1", 991)
    persist.assert_called_once_with("t1", "scoring", 991)
