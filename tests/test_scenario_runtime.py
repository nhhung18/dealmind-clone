"""Tầng luyện tập — phần kiểm được mà không cần gọi model.

Ở chế độ luyện tập, AI đóng vai khách và người dùng là sale. Hai chỗ phải chắc:

1. Chấm điểm tính bằng code, không để model tự cho điểm — model cho điểm thì mỗi
   lần một kiểu, người tập không so được giữa các lượt.
2. Bộ bắt lời hứa phải bắt đúng nghĩa khẳng định. "Chưa có cam kết bằng văn bản"
   là câu an toàn nhất mà sale cần nói được, chặn câu đó là dạy sai.
"""

import pytest

from src.scenario.coach import (
    BASE_SCORE,
    CUSTOMER_PROFILES,
    RESULTS,
    customer_speak,
    fill_template,
    forbidden_hits,
    missing_claim_numbers,
    score_of,
)
from src.scenario.seed import build_tree

TPL_NEG = "Em nói đúng theo hồ sơ, phần nào chưa có cam kết em sẽ nói rõ là chưa có."


# --------------------------------------------------------------------------- #
# Bắt lời hứa vượt thẩm quyền
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "text, should_block",
    [
        ("Phần nào chưa có cam kết bằng văn bản em sẽ nói rõ ạ.", False),
        ("Hiện chưa có văn bản cam kết thời điểm cấp sổ ạ.", False),
        ("Khu này không chắc chắn tăng giá như quảng cáo đâu ạ.", False),
        ("Giá dự kiến, chủ đầu tư có quyền điều chỉnh ạ.", False),
        ("Bên em cam kết quý 4/2027 là có sổ ạ.", True),
        ("Anh yên tâm, chắc chắn có sổ trong năm nay.", True),
        ("Chương trình này đảm bảo lợi nhuận cho anh.", True),
        ("Hồ sơ của anh chắc chắn duyệt, em làm nhiều rồi.", True),
    ],
)
def test_forbidden_hits(text: str, should_block: bool) -> None:
    assert bool(forbidden_hits(text)) is should_block


def test_forbidden_hits_khong_bao_trung_cum_long_nhau() -> None:
    """Bỏ dấu xong "bao loi" nằm trong "dam bao loi nhuan" — chỉ được báo một lỗi."""
    hits = forbidden_hits("Chương trình này đảm bảo lợi nhuận cho anh.")
    assert len(hits) == 1
    assert "đảm bảo lợi nhuận" in hits[0]


def test_cham_sale_khong_mien_tru_theo_cau_mau() -> None:
    """Người tập hứa quá thì vẫn phải bị bắt, dù câu chuẩn của nút có chứa cụm đó
    theo nghĩa phủ định. Chấm sale gọi forbidden_hits không truyền câu chuẩn."""
    assert forbidden_hits("Bên em cam kết có sổ quý 4 nhé anh.") != []
    # miễn trừ theo câu mẫu chỉ dành cho câu do máy sinh, không dành cho người tập
    assert forbidden_hits("Bên em cam kết có sổ quý 4 nhé anh.", TPL_NEG) == []


# --------------------------------------------------------------------------- #
# Thiếu dữ kiện
# --------------------------------------------------------------------------- #


def test_missing_claim_numbers_bat_cau_noi_chung_chung() -> None:
    tree = build_tree()
    node = next(
        n
        for n in tree.nodes
        if any(
            (c := tree.claim(cid)) and not c.is_forbidden_to_promise and any(ch.isdigit() for ch in c.text)
            for cid in n.allowed_claims
        )
    )
    assert missing_claim_numbers(tree, node, "Dạ cái này vay được kha khá ạ") != []


def test_missing_claim_numbers_bo_qua_khi_da_neu_so() -> None:
    tree = build_tree()
    for node in tree.nodes:
        noi_dung = [
            c.text
            for cid in node.allowed_claims
            if (c := tree.claim(cid)) and not c.is_forbidden_to_promise
        ]
        if not noi_dung:
            continue
        # nói lại đúng nội dung claim thì không được báo thiếu
        assert missing_claim_numbers(tree, node, " ".join(noi_dung)) == []


def test_claim_cam_hua_khong_bi_doi_neu_so() -> None:
    """Claim đánh dấu cấm hứa thì tuyệt đối không được đòi người tập nêu ra."""
    tree = build_tree()
    for node in tree.nodes:
        thieu = missing_claim_numbers(tree, node, "")
        for cid in node.allowed_claims:
            c = tree.claim(cid)
            if c and c.is_forbidden_to_promise:
                assert all(cid not in m for m in thieu)


# --------------------------------------------------------------------------- #
# Điểm
# --------------------------------------------------------------------------- #


def test_score_of_hua_qua_luon_ve_khong() -> None:
    assert score_of("hua_qua", 1, 0, True) == 0
    assert score_of("dat", 1, 0, True) == 60  # code bắt được lời hứa thì trừ nặng


def test_score_of_thang_diem_don_dieu() -> None:
    """Mức tốt hơn không bao giờ được điểm thấp hơn mức kém hơn, với cùng lỗi phụ."""
    thu_tu = ["dat", "thieu_can_cu", "thieu_ghi_nhan", "lech_huong", "hua_qua"]
    diem = [score_of(r, 0, 0, True) for r in thu_tu]
    assert diem == sorted(diem, reverse=True)
    assert set(thu_tu) == set(RESULTS) == set(BASE_SCORE)


def test_score_of_tru_diem_co_tran() -> None:
    assert score_of("dat", 0, 10, True) == 70  # thiếu dữ kiện trừ tối đa 30
    assert score_of("dat", 0, 0, False) == 90  # lệch giọng điệu trừ 10
    assert 0 <= score_of("lech_huong", 2, 5, False) <= 100


# --------------------------------------------------------------------------- #
# Khách nói
# --------------------------------------------------------------------------- #


class _FakeCompletion:
    def __init__(self, payload: str):
        self.choices = [type("C", (), {"message": type("M", (), {"content": payload})()})()]
        self.usage = None


def _fake_client(payload: str):
    client = type("Cl", (), {})()
    client.chat = type("Ch", (), {})()
    client.chat.completions = type("Co", (), {})()
    client.chat.completions.create = lambda **kw: _FakeCompletion(payload)
    return client


def test_khach_chon_dung_nhanh_trong_tap_ung_vien() -> None:
    tree = build_tree()
    edge = tree.children(tree.root)[0]
    t = customer_speak(
        tree,
        tree.children(tree.root),
        CUSTOMER_PROFILES["de_dat"],
        client=_fake_client(
            f'{{"edge_id":"{edge.id}","confidence":0.9,"cau_khach":"Giá cao quá em","cam_xuc":"nghi_ngo"}}'
        ),
    )
    assert t.edge_id == edge.id
    assert t.emotion == "nghi_ngo"
    assert not t.picked_by_code


def test_model_tra_sai_thi_code_chon_nhanh_thay() -> None:
    """Bài tập không được đứng lại vì model trả sai định dạng hoặc bịa id nhánh."""
    tree = build_tree()
    ung_vien = tree.children(tree.root)
    t = customer_speak(
        tree,
        ung_vien,
        CUSTOMER_PROFILES["nong_tinh"],
        client=_fake_client('{"edge_id":"E999","confidence":0.9,"cau_khach":"x","cam_xuc":"sot_ruot"}'),
    )
    assert t.picked_by_code
    assert t.edge_id in {e.id for e in ung_vien}
    assert t.text


def test_khong_con_ung_vien_thi_het_bai() -> None:
    assert customer_speak(build_tree(), [], CUSTOMER_PROFILES["de_dat"], client=_fake_client("{}")) is None


def test_cam_xuc_la_tap_dong() -> None:
    """Cảm xúc ngoài tập đóng thì về mặc định, không để model đặt nhãn tự do —
    nhãn tự do thì không đo được khách có đúng cảm xúc không."""
    tree = build_tree()
    edge = tree.children(tree.root)[0]
    t = customer_speak(
        tree,
        [edge],
        CUSTOMER_PROFILES["de_dat"],
        client=_fake_client(
            f'{{"edge_id":"{edge.id}","confidence":0.8,"cau_khach":"abc","cam_xuc":"tuyet_vong"}}'
        ),
    )
    assert t.emotion == "binh_thuong"


# --------------------------------------------------------------------------- #
# Câu chuẩn
# --------------------------------------------------------------------------- #


def test_fill_template_khong_de_lai_slot_trong() -> None:
    tree = build_tree()
    for node in tree.nodes:
        assert "{{" not in fill_template(tree, node), f"{node.id} còn slot chưa điền"


def test_moi_nut_co_nhanh_deu_la_tap_dong_nho() -> None:
    """Khách chỉ chọn trong cạnh con của nút hiện tại. Nút quá nhiều nhánh thì đó
    không còn là bài phân loại nhỏ — cổng đo A2 bắt việc này, ở đây chỉ chốt lại
    giả định mà tầng chạy dựa vào."""
    tree = build_tree()
    for node in tree.nodes:
        n = len(tree.children(node.id))
        assert n <= 12, f"{node.id} có {n} nhánh — khách khó chọn ổn định"
