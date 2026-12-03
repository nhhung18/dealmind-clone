"""Gợi ý loại tài liệu, độ liên quan và độ phủ bộ tài liệu (services/document_insights.py) — không DB, không model."""

from datetime import date
from pathlib import Path

import pytest

from backend.services import document_insights as di

MOCK = Path(__file__).resolve().parents[1] / "mock-documents"
# Loại gán trong backend/db/demo_seed.py cho cùng tài liệu mẫu
LABELLED = {
    "bang_hang.md": "price_list", "chinh_sach_ban_hang.md": "sales_policy", "chinh_sach_ban_hang_cu.md": "sales_policy",
    "phap_ly_va_tien_do.md": "legal", "demo/lakeview_bang_hang_du_kien.md": "price_list",
    "demo/mira_bang_hang.md": "price_list", "demo/mira_chinh_sach.md": "sales_policy",
    "demo/mira_ho_tro_vay.md": "loan_policy", "demo/sunrise_bang_hang.md": "price_list",
    "demo/sunrise_chinh_sach.md": "sales_policy", "demo/sunrise_ho_tro_vay.md": "loan_policy",
    "demo/sunrise_phap_ly.md": "legal",
}


@pytest.mark.parametrize("path,kind", LABELLED.items())
def test_mock_project_documents_get_the_labelled_kind_with_confidence(path, kind):
    text = (MOCK / path).read_text(encoding="utf-8")
    found = di.analyze(Path(path).stem, text)
    assert found["suggested_kind"] == kind and found["confidence"] == "high", found
    assert found["signals"] and found["relevance"]["status"] == "related"


def test_title_beats_a_loan_section_inside_a_sales_policy_and_yaml_front_matter_is_skipped():
    text = ("---\ndocument_id: DOC_1\nversion: v2\n---\n# CHÍNH SÁCH BÁN HÀNG DỰ ÁN AN PHÚC\n\n"
            "Chiết khấu 8% khi thanh toán sớm.\n\n## Gói vay hỗ trợ lãi suất\nVay 70%, lãi suất 0% trong 18 tháng, "
            "ân hạn nợ gốc, ngân hàng liên kết giải ngân theo tiến độ.")
    found = di.classify("upload", text)
    assert found["suggested_kind"] == "sales_policy" and found["confidence"] == "high"


def test_matching_keeps_diacritics_so_vay_is_not_vay_loan():
    # Bỏ dấu thì «như vậy» thành «vay» — tài liệu này không được nghiêng về chính sách vay
    text = "Như vậy, quy trình đặt cọc gồm các bước: bước 1 ký phiếu đặt chỗ, bước 2 ký hợp đồng. Như vậy là xong thủ tục."
    assert di.classify("Quy trình", text)["scores"]["loan_policy"] == 0
    assert di.classify("Quy trình", text)["suggested_kind"] == "process"


def test_unknown_content_is_other_with_low_confidence():
    found = di.classify("ghi chú", "Họp nhóm thứ hai lúc 9 giờ, mang theo laptop.")
    assert found == {"suggested_kind": "other", "confidence": "low", "signals": [], "scores": found["scores"]}


@pytest.mark.parametrize("title,text", [
    ("Công thức bánh mì", "Trộn 500g bột mì với 300ml nước ấm, thêm men nở và muối. Ủ bột 2 giờ rồi nướng ở 220 độ "
                          "trong 25 phút cho vỏ giòn."),
    ("Bảo hiểm sức khỏe", "Gói bảo hiểm bệnh hiểm nghèo chi trả 500 triệu, phí đóng hàng năm 8 triệu, thời gian chờ 90 "
                          "ngày. Quyền lợi nằm viện và phẫu thuật được thanh toán theo hóa đơn."),
])
def test_documents_without_real_estate_content_are_flagged_unrelated_in_a_real_estate_project(title, text):
    assert di.relevance(title, text, product="real_estate")["status"] == "unrelated"


def test_too_short_extraction_asks_for_a_check():
    assert di.relevance("scan", "Trang 1")["status"] == "check"


PROJECTS = [("SUNRISE_RESIDENCE", "Sunrise Residence"), ("THE_MIRA", "The Mira"), ("P1", "Dự án một")]


def test_document_naming_another_project_is_flagged_as_a_possible_wrong_project():
    text = (MOCK / "demo/sunrise_bang_hang.md").read_text(encoding="utf-8")
    assert di.relevance("sunrise", text, ("SUNRISE_RESIDENCE", "Sunrise Residence"), PROJECTS)["status"] == "related"
    wrong = di.relevance("sunrise", text, ("THE_MIRA", "The Mira"), PROJECTS)
    assert wrong["status"] == "check" and "Sunrise Residence" in wrong["reasons"][0] and "The Mira" in wrong["reasons"][0]


def test_generic_project_names_never_count_as_a_mention():
    assert di._project_names(("P1", "Dự án một")) == set()  # «một» quá chung: không dò
    text = (MOCK / "demo/mira_bang_hang.md").read_text(encoding="utf-8")
    assert di.relevance("mira", text, ("THE_MIRA", "The Mira"), PROJECTS)["status"] == "related"


def doc(kind, start="2026-01-01", end="2026-12-31", status="ready", id_=None):
    return {"id": id_ or kind, "kind": kind, "effective_from": date.fromisoformat(start),
            "effective_to": date.fromisoformat(end), "index_status": status}


def test_coverage_lists_missing_required_and_recommended_kinds_at_the_chosen_date():
    docs = [doc("price_list"), doc("sales_policy", end="2026-03-31"), doc("legal", status="error", id_="scan"),
            doc("loan_policy", start="2027-01-01", end="2027-12-31"), doc("other")]
    got = di.coverage(docs, date(2026, 6, 1), product="real_estate")
    assert got["missing_required"] == ["sales_policy", "legal"]   # chính sách đã hết hạn, pháp lý lỗi xử lý
    assert got["missing_recommended"] == ["loan_policy", "process"]
    assert got["expired_only"] == ["sales_policy"] and got["upcoming_only"] == ["loan_policy"]
    assert got["failed"] == ["scan"]
    full = [doc("price_list"), doc("sales_policy"), doc("legal"), doc("loan_policy"), doc("process")]
    assert di.coverage(full, date(2026, 6, 1), product="real_estate")["missing_required"] == []
    assert di.coverage(full, date(2026, 6, 1), product="real_estate")["missing_recommended"] == []


def test_a_one_line_note_mentioning_a_price_list_is_not_preselected_as_one():
    found = di.analyze("ghi chu", "Gửi anh bảng giá nhé.")
    assert found["confidence"] == "low" and found["relevance"]["status"] == "check"


def checked(kind, status="related", mismatch=False):
    return {"suggested_kind": kind, "confidence": "high", "signals": [], "kind_mismatch": mismatch,
            "relevance": {"status": status, "reasons": []}}


def test_coverage_does_not_count_documents_whose_content_contradicts_their_kind():
    docs = [doc("price_list", id_="mira_price"), doc("sales_policy"), doc("legal", id_="recipe"), doc("other", id_="legal_doc")]
    found = {"mira_price": checked("price_list", status="check"),          # bảng hàng của dự án khác
             "recipe": checked("other", status="unrelated"),              # công thức nấu ăn gán «Pháp lý»
             "legal_doc": checked("legal", mismatch=True)}                # pháp lý gán nhầm «Khác»
    got = di.coverage(docs, date(2026, 6, 1), found, product="real_estate")
    assert got["missing_required"] == ["price_list", "legal"]
    assert got["unconfirmed"] == {"price_list": ["mira_price"], "legal": ["recipe"]}
    assert got["possibly_mislabeled"] == {"legal": ["legal_doc"]}
    # Không có kết quả soát (đang xử lý) thì vẫn tính theo loại đã chọn
    assert di.coverage(docs, date(2026, 6, 1), product="real_estate")["missing_required"] == []


# ---- Loại sản phẩm theo dự án: cùng công ty, dự án này bán căn hộ, dự án kia bán xe ----

CAR_PRICE = ("# BẢNG GIÁ XE THÁNG 10\n\nMẫu xe sedan bản 1.5 AT giá niêm yết 589 triệu, giá lăn bánh tại Hà Nội "
             "672 triệu đã gồm phí trước bạ và biển số.\n\nPhiên bản 1.5 CVT giá đề xuất 629 triệu. Ô tô giao xe trong "
             "7 ngày.")
CAR_SPECS = ("# THÔNG SỐ KỸ THUẬT\n\nĐộng cơ 1.5L công suất 118 mã lực, mô-men xoắn 145 Nm, hộp số CVT. Kích thước "
             "tổng thể 4.425 x 1.730 x 1.475 mm, chiều dài cơ sở 2.620 mm, khoảng sáng gầm 135 mm. Mức tiêu hao nhiên "
             "liệu 5,8 lít/100 km, 6 túi khí.")
CAR_WARRANTY = ("# CHÍNH SÁCH BẢO HÀNH – BẢO DƯỠNG\n\nXe được bảo hành 3 năm hoặc 100.000 km. Bảo dưỡng định kỳ mỗi "
                "5.000 km tại đại lý ủy quyền, dùng phụ tùng chính hãng. Hậu mãi: miễn phí công bảo dưỡng 2 lần đầu.")
FLAT = "Căn hộ 2 phòng ngủ tầng 12, bàn giao quý 4."


def test_product_type_is_detected_from_the_documents_not_fixed_to_real_estate():
    flat = (MOCK / "demo/sunrise_bang_hang.md").read_text(encoding="utf-8")
    assert di.detect_product("Sunrise Residence", flat)["product"] == "real_estate"
    car = di.detect_product("Đợt bán tháng 10", CAR_PRICE)
    assert car["product"] == "vehicle" and car["signals"]
    assert di.detect_product("Dự án một") == {"product": "general", "signals": []}   # chưa có gì để nhận
    assert di.detect_product(CAR_PRICE, FLAT)["product"] == "general"                # lẫn hai loại: không đoán bừa


@pytest.mark.parametrize("title,text,kind", [
    ("bang-gia", CAR_PRICE, "price_list"), ("thong-so", CAR_SPECS, "specs"), ("bao-hanh", CAR_WARRANTY, "warranty"),
])
def test_vehicle_documents_get_vehicle_kinds(title, text, kind):
    found = di.analyze(title, text, product="vehicle")
    assert found["suggested_kind"] == kind and found["confidence"] == "high", found
    assert found["product"] == "vehicle" and found["relevance"] == {"status": "related", "reasons": []}


def test_a_car_price_list_is_related_to_a_vehicle_project_but_flagged_in_a_real_estate_project():
    assert di.analyze("bang-gia", CAR_PRICE)["product"] == "vehicle"   # không biết dự án: nhận theo chính file
    assert di.relevance("bang-gia", CAR_PRICE, product="vehicle")["status"] == "related"
    wrong = di.relevance("bang-gia", CAR_PRICE, product="real_estate")
    assert wrong["status"] == "check" and "ô tô – xe máy" in wrong["reasons"][0]
    # «Sản phẩm khác» nhận mọi loại hàng: không báo lệch loại sản phẩm
    assert di.relevance("bang-gia", CAR_PRICE, product="general")["status"] == "related"


def test_required_kinds_follow_the_product_type():
    docs = [doc("price_list"), doc("sales_policy")]
    car = di.coverage(docs, date(2026, 6, 1), product="vehicle")
    assert car["missing_required"] == ["specs"] and car["missing_recommended"] == ["warranty", "loan_policy"]
    assert di.coverage(docs, date(2026, 6, 1), product="general")["missing_required"] == []
    assert di.coverage(docs, date(2026, 6, 1), product="real_estate")["missing_required"] == ["legal"]
