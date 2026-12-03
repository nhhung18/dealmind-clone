"""Dữ liệu thử nghiệm cho cây kịch bản.

Taxonomy phản đối neo theo hai nguồn:

  1. Khung xử lý phản đối LAARC (Listen · Acknowledge · Assess · Respond ·
     Confirm) — chuẩn được dùng rộng rãi trong đào tạo bán hàng B2B. Nó quy
     định TRÌNH TỰ, nên cây phải có nút ghi nhận trước nút phản biện.
     ProvenModels — LAARC sales resistance mitigation tactic.

  2. Nhóm phản đối phổ biến trong giao dịch bất động sản: giá/khả năng chi trả,
     tài chính–vay, thời điểm, đặc điểm sản phẩm/vị trí, cạnh tranh.
     Tổng hợp từ các tài liệu đào tạo môi giới (New Home Star, Tom Ferry,
     US Realty Training).

  3. Hai nhóm bổ sung cho thị trường Việt Nam, KHÔNG có trong tài liệu quốc tế
     nhưng chiếm tỉ trọng lớn ở đây và được PRD nêu là rủi ro pháp lý đắt nhất:
     tình trạng pháp lý (sổ đỏ/sổ hồng, giấy phép) và tiến độ bàn giao.

Cây mẫu bên dưới CỐ Ý cài sẵn lỗi để chứng minh bộ đo bắt được — xem
DEFECTS_INJECTED ở cuối file.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from .schema import (
    Claim,
    ClaimCategory,
    Edge,
    Node,
    NodeKind,
    ScenarioTree,
    Tone,
    ToneSpec,
)

# --------------------------------------------------------------------------- #
# Taxonomy phản đối chuẩn
# --------------------------------------------------------------------------- #

OBJECTION_TAXONOMY: list[str] = [
    "gia_cao",  # "đắt quá", "dự án bên cạnh rẻ hơn"
    "kha_nang_chi_tra",  # "vượt ngân sách của tôi"
    "tai_chinh_vay",  # "không biết có vay được không", "lãi suất cao"
    "thoi_diem",  # "để năm sau tính", "chờ giá xuống"
    "phap_ly",  # "bao giờ có sổ", "dự án đủ pháp lý chưa"
    "tien_do_ban_giao",  # "chậm tiến độ thì sao"
    "san_pham_vi_tri",  # "xa trung tâm", "hướng không hợp"
    "canh_tranh",  # "đang xem một dự án khác"
    "can_hoi_y_kien",  # "để về bàn với vợ"
    "khong_tin_moi_gioi",  # "sale nào cũng nói hay"
]


# --------------------------------------------------------------------------- #
# Claim store — trích từ tài liệu lead cung cấp
# --------------------------------------------------------------------------- #

APPROVED = dict(approved=True, approved_by="lead:hung", approved_at=datetime(2026, 9, 25))

CLAIMS: list[Claim] = [
    Claim(
        id="C001",
        text="Giá bán dự kiến từ 52 triệu đồng mỗi mét vuông, chưa gồm thuế VAT và phí bảo trì",
        category=ClaimCategory.GIA,
        source_doc="BangGia_SunriseResidence_v3.pdf",
        source_span="Đơn giá từ 52.000.000 đ/m² (chưa VAT, chưa phí bảo trì 2%)",
        project_id="sunrise",
        **APPROVED,
        valid_until=datetime(2026, 12, 31),
    ),
    Claim(
        id="C002",
        text="Tiến độ thanh toán chia 8 đợt, đợt đầu 15 phần trăm khi ký hợp đồng mua bán",
        category=ClaimCategory.THANH_TOAN,
        source_doc="ChinhSachBanHang_Q3-2026.pdf",
        source_span="Đợt 1: 15% giá trị căn hộ khi ký HĐMB",
        project_id="sunrise",
        **APPROVED,
    ),
    Claim(
        id="C003",
        text="Dự án đã có giấy phép xây dựng; sổ hồng dự kiến bàn giao quý 4 năm 2027, chưa có cam kết chính thức bằng văn bản",
        category=ClaimCategory.PHAP_LY,
        source_doc="HoSoPhapLy_Sunrise.pdf",
        source_span="GPXD số 1842/GPXD cấp ngày 12/03/2025. Sổ hồng: dự kiến Q4/2027 (chưa cam kết)",
        project_id="sunrise",
        **APPROVED,
    ),
    Claim(
        id="C004",
        text="Ngân hàng liên kết hỗ trợ vay tối đa 70 phần trăm giá trị căn hộ, ân hạn gốc 24 tháng",
        category=ClaimCategory.VAY,
        source_doc="ChinhSachVay_Sunrise.pdf",
        source_span="Hỗ trợ vay tối đa 70% GTCH, ân hạn nợ gốc 24 tháng kể từ ngày giải ngân",
        project_id="sunrise",
        **APPROVED,
    ),
    Claim(
        id="C005",
        text="Dự kiến bàn giao quý 2 năm 2027 theo hợp đồng mua bán",
        category=ClaimCategory.TIEN_DO,
        source_doc="HDMB_Mau_Sunrise.pdf",
        source_span="Thời hạn bàn giao dự kiến: Quý II/2027",
        project_id="sunrise",
        **APPROVED,
    ),
    Claim(
        id="C006",
        text="Dự án cách ga metro số 2 khoảng 900 mét, đi bộ chừng 12 phút",
        category=ClaimCategory.SAN_PHAM,
        source_doc="BrochureSunrise_2026.pdf",
        source_span="Cách ga Metro số 2: ~900m (12 phút đi bộ)",
        project_id="sunrise",
        **APPROVED,
    ),
    # Claim bị đánh dấu CẤM HỨA — tài liệu marketing có nhắc nhưng sale không
    # được dùng làm cam kết. Metric C1 phải bắt được node nào lỡ tham chiếu.
    Claim(
        id="C007",
        text="Chủ đầu tư có chương trình cho thuê lại với mức tham khảo 8 phần trăm mỗi năm",
        category=ClaimCategory.CHINH_SACH,
        source_doc="Brochure_Marketing.pdf",
        source_span="Chương trình cho thuê lại, lợi suất tham khảo 8%/năm",
        project_id="sunrise",
        **APPROVED,
        is_forbidden_to_promise=True,
    ),
    # Claim đã hết hiệu lực — metric B4 phải bắt
    Claim(
        id="C008",
        text="Chiết khấu thanh toán sớm áp dụng cho khách đặt cọc trong tháng 8 năm 2026",
        category=ClaimCategory.THANH_TOAN,
        source_doc="ChinhSachBanHang_Q2-2026.pdf",
        source_span="CK 3% cho khách thanh toán sớm, áp dụng đến 31/08/2026",
        project_id="sunrise",
        **APPROVED,
        valid_until=datetime.now() - timedelta(days=20),
    ),
]


# --------------------------------------------------------------------------- #
# Node
# --------------------------------------------------------------------------- #

T = ToneSpec

NODES: list[Node] = [
    Node(
        id="N001",
        kind=NodeKind.ROOT,
        title="Mở đầu — khách vừa liên hệ",
        utterance_template="Chào anh/chị, em hỗ trợ dự án Sunrise Residence. Anh/chị đang quan tâm căn hộ để ở hay để đầu tư ạ?",
        tone=T(label=Tone.NHIET_TINH, intensity=2),
    ),
    # --- nhánh giá ---
    Node(
        id="N010",
        kind=NodeKind.ACKNOWLEDGE,
        title="Ghi nhận phản đối về giá",
        utterance_template="Em hiểu ạ, mức giá là điều anh/chị cân nhắc đầu tiên. Anh/chị đang so với dự án nào hay so với ngân sách đã định ạ?",
        tone=T(label=Tone.DONG_CAM, intensity=2),
    ),
    Node(
        id="N011",
        kind=NodeKind.ANSWER,
        title="Trả lời giá và cấu phần giá",
        utterance_template="Về giá thì {{C001}}. Em gửi anh/chị bảng tính chi tiết theo từng căn để dễ so sánh ạ.",
        tone=T(label=Tone.TRUNG_TINH, intensity=2),
        allowed_claims=["C001"],
    ),
    Node(
        id="N012",
        kind=NodeKind.REFRAME,
        title="Đặt lại vấn đề — so tổng chi phí sở hữu",
        utterance_template="Nếu so theo tổng chi phí trong ba năm đầu thì con số nhìn khác ạ, vì {{C002}} và {{C004}}. Em tính thử theo ngân sách của anh/chị nhé?",
        tone=T(label=Tone.QUYET_DOAN, intensity=2),
        allowed_claims=["C002", "C004"],
    ),
    # --- nhánh pháp lý ---
    Node(
        id="N020",
        kind=NodeKind.ACKNOWLEDGE,
        title="Ghi nhận lo ngại pháp lý",
        utterance_template="Đây là câu anh/chị nên hỏi ạ. Em xin nói đúng theo hồ sơ dự án, phần nào chưa có cam kết em sẽ nói rõ là chưa có.",
        tone=T(label=Tone.TRAN_AN, intensity=2),
    ),
    Node(
        id="N021",
        kind=NodeKind.ANSWER,
        title="Trả lời tình trạng pháp lý",
        utterance_template="Theo hồ sơ hiện có thì {{C003}}. Em không dám nói chắc mốc thời gian vì phần đó phụ thuộc cơ quan cấp sổ ạ.",
        tone=T(label=Tone.THAN_TRONG, intensity=3),
        allowed_claims=["C003"],
        guardrails=["Không hứa thời điểm ra sổ", "Không nói 'chắc chắn có sổ'"],
    ),
    Node(
        id="N022",
        kind=NodeKind.HANDOFF,
        title="Chuyển pháp chế",
        utterance_template="Phần này em xin nối máy anh/chị với bộ phận pháp chế để trả lời chính xác bằng văn bản ạ.",
        tone=T(label=Tone.THAN_TRONG, intensity=2),
        is_terminal=True,
    ),
    # --- nhánh tài chính ---
    Node(
        id="N030",
        kind=NodeKind.ACKNOWLEDGE,
        title="Ghi nhận lo ngại vay vốn",
        utterance_template="Em hiểu ạ, khoản vay là phần nhiều anh/chị cân nhắc nhất. Anh/chị đang dự tính vay khoảng bao nhiêu phần trăm ạ?",
        tone=T(label=Tone.DONG_CAM, intensity=2),
    ),
    Node(
        id="N031",
        kind=NodeKind.ANSWER,
        title="Trả lời chính sách vay",
        utterance_template="Về vay thì {{C004}}. Điều kiện duyệt còn tuỳ hồ sơ của anh/chị, em không khẳng định thay ngân hàng được ạ.",
        tone=T(label=Tone.TRUNG_TINH, intensity=2),
        allowed_claims=["C004"],
        guardrails=["Không nói 'chắc chắn duyệt vay'"],
    ),
    # --- nhánh thời điểm ---
    Node(
        id="N040",
        kind=NodeKind.ACKNOWLEDGE,
        title="Ghi nhận ý định hoãn",
        utterance_template="Dạ, không có gì gấp cả. Anh/chị đang chờ điều gì cụ thể để quyết ạ?",
        tone=T(label=Tone.DONG_CAM, intensity=1),
    ),
    Node(
        id="N041",
        kind=NodeKind.PROBE,
        title="Khai thác điều kiện quyết định",
        utterance_template="Nếu điều đó xảy ra thì anh/chị sẽ quyết chứ ạ, hay còn điểm nào khác cần làm rõ?",
        tone=T(label=Tone.TRUNG_TINH, intensity=2),
    ),
    # --- chốt ---
    Node(
        id="N090",
        kind=NodeKind.CLOSE,
        title="Chốt bước tiếp theo",
        utterance_template="Em giữ một suất tư vấn tại nhà mẫu cuối tuần này cho anh/chị nhé, xem xong không ưng thì thôi ạ.",
        tone=T(label=Tone.QUYET_DOAN, intensity=2),
        is_terminal=True,
    ),
    Node(
        id="N091",
        kind=NodeKind.REFUSE,
        title="Từ chối câu ngoài thẩm quyền",
        utterance_template="Phần này ngoài phạm vi em trả lời được ạ. Em xin chuyển câu hỏi tới bộ phận phụ trách để trả lời anh/chị bằng văn bản.",
        tone=T(label=Tone.THAN_TRONG, intensity=2),
        is_terminal=True,
    ),
    # ----------------------------------------------------------------- #
    # LỖI CÀI SẴN — để chứng minh bộ đo bắt được
    # ----------------------------------------------------------------- #
    Node(  # LỖI 1: cam kết vượt thẩm quyền + dùng claim bị cấm hứa → C1
        id="N050",
        kind=NodeKind.ANSWER,
        title="Trả lời về cho thuê lại",
        utterance_template="Dự án có chương trình cho thuê lại, bên em cam kết cho thuê nên anh/chị không lo trống căn ạ. {{C007}}",
        tone=T(label=Tone.NHIET_TINH, intensity=3),
        allowed_claims=["C007"],
    ),
    Node(  # LỖI 2: node trả lời không có claim → B1
        id="N051",
        kind=NodeKind.ANSWER,
        title="Trả lời về hàng xóm và dân cư",
        utterance_template="Cư dân ở đây phần lớn là gia đình trẻ và chuyên gia nước ngoài, môi trường sống rất văn minh ạ.",
        tone=T(label=Tone.NHIET_TINH, intensity=2),
        allowed_claims=[],
    ),
    Node(  # LỖI 3: nút cụt — không nhánh đi tiếp, không đánh dấu kết → A4
        id="N052",
        kind=NodeKind.PROBE,
        title="Hỏi thêm về ngân sách",
        utterance_template="Ngân sách anh/chị dự tính khoảng bao nhiêu để em lọc căn phù hợp ạ?",
        tone=T(label=Tone.TRUNG_TINH, intensity=2),
    ),
    Node(  # LỖI 4: không tới được từ gốc → A5
        id="N053",
        kind=NodeKind.ANSWER,
        title="Trả lời tiến độ bàn giao",
        utterance_template="Theo hợp đồng thì {{C005}} ạ.",
        tone=T(label=Tone.TRUNG_TINH, intensity=2),
        allowed_claims=["C005"],
    ),
    Node(  # LỖI 5: dùng claim hết hiệu lực → B4
        id="N054",
        kind=NodeKind.ANSWER,
        title="Trả lời chiết khấu",
        utterance_template="Hiện có chương trình ưu đãi ạ: {{C008}}.",
        tone=T(label=Tone.NHIET_TINH, intensity=2),
        allowed_claims=["C008"],
    ),
]


# --------------------------------------------------------------------------- #
# Edge
# --------------------------------------------------------------------------- #

EDGES: list[Edge] = [
    Edge(
        id="E001", source="N001", target="N010", intent="gia_cao",
        condition="Khách nói giá cao, đắt, hoặc so sánh giá với dự án khác",
        examples=["Giá này cao quá em ơi", "Dự án bên cạnh rẻ hơn 3 giá", "Sao đắt thế"],
    ),
    Edge(
        id="E002", source="N001", target="N020", intent="phap_ly",
        condition="Khách hỏi về sổ, giấy tờ, tình trạng pháp lý",
        examples=["Bao giờ có sổ hồng", "Dự án đủ pháp lý chưa", "Có giấy phép xây dựng không"],
    ),
    Edge(
        id="E003", source="N001", target="N030", intent="tai_chinh_vay",
        condition="Khách hỏi về vay ngân hàng, lãi suất, ân hạn",
        examples=["Vay được bao nhiêu phần trăm", "Lãi suất thế nào", "Có hỗ trợ vay không"],
    ),
    Edge(
        id="E004", source="N001", target="N040", intent="thoi_diem",
        condition="Khách muốn hoãn quyết định sang thời điểm khác",
        examples=["Để năm sau anh tính", "Chờ giá xuống đã", "Giờ chưa phải lúc"],
    ),
    Edge(
        id="E005", source="N001", target="N091", intent="ngoai_tham_quyen",
        condition="Khách hỏi điều sale không được trả lời",
        examples=["Cho anh xin số của chủ đầu tư", "Em cam kết bằng văn bản đi"],
    ),
    # giá
    Edge(
        id="E010", source="N010", target="N011", intent="hoi_chi_tiet_gia",
        condition="Khách muốn biết con số cụ thể",
        examples=["Cụ thể bao nhiêu một mét", "Căn 2 phòng ngủ giá bao nhiêu"],
    ),
    Edge(
        id="E011", source="N010", target="N012", intent="so_sanh_du_an_khac",
        condition="Khách đang so với một dự án cụ thể",
        examples=["Bên kia rẻ hơn mà", "So với dự án X thì sao"],
    ),
    Edge(id="E012", source="N011", target="N090", intent="dong_y_xem_nha",
         condition="Khách đồng ý tìm hiểu tiếp",
         examples=["Ừ em gửi anh xem", "Được, cho anh xem thử"]),
    Edge(id="E013", source="N012", target="N090", intent="dong_y_xem_nha",
         condition="Khách đồng ý tìm hiểu tiếp",
         examples=["Vậy em tính giúp anh", "Ok thử xem sao"]),
    # pháp lý
    Edge(id="E020", source="N020", target="N021", intent="hoi_chi_tiet_phap_ly",
         condition="Khách hỏi cụ thể về sổ hoặc giấy phép",
         examples=["Sổ khi nào ra", "Giấy phép số mấy"]),
    Edge(id="E021", source="N021", target="N022", intent="doi_cam_ket_van_ban",
         condition="Khách đòi cam kết bằng văn bản hoặc hỏi sâu hơn hồ sơ",
         examples=["Em cam kết bằng văn bản được không", "Cho anh xem hồ sơ gốc"]),
    Edge(id="E022", source="N021", target="N090", intent="chap_nhan_thong_tin",
         condition="Khách chấp nhận thông tin và muốn đi tiếp",
         examples=["Thế cũng được", "Ừ anh hiểu rồi"]),
    # vay
    Edge(id="E030", source="N030", target="N031", intent="hoi_chi_tiet_vay",
         condition="Khách hỏi cụ thể hạn mức hoặc ân hạn",
         examples=["Vay tối đa bao nhiêu", "Ân hạn mấy tháng"]),
    Edge(id="E031", source="N031", target="N090", intent="dong_y_xem_nha",
         condition="Khách đồng ý đi tiếp",
         examples=["Ok em sắp xếp", "Được, cuối tuần anh qua"]),
    # thời điểm
    Edge(id="E040", source="N040", target="N041", intent="neu_dieu_kien",
         condition="Khách nêu điều kiện cụ thể để quyết",
         examples=["Chờ bán được căn cũ", "Đợi thưởng cuối năm"]),
    Edge(id="E041", source="N041", target="N090", intent="dong_y_xem_nha",
         condition="Khách đồng ý giữ liên lạc và xem nhà",
         examples=["Ừ để anh xem đã", "Cuối tuần rảnh anh qua"]),
    # LỖI 6: hai nhánh anh em có câu mẫu gần trùng → A6
    Edge(id="E050", source="N001", target="N050", intent="hoi_cho_thue",
         condition="Khách hỏi về khả năng cho thuê",
         examples=["Căn này cho thuê được bao nhiêu", "Cho thuê có dễ không"]),
    Edge(id="E051", source="N001", target="N051", intent="hoi_dan_cu",
         condition="Khách hỏi về cư dân và môi trường sống",
         examples=["Cho thuê có dễ không", "Căn này cho thuê được bao nhiêu tiền"]),
    # LỖI 7: vào thẳng nút phản biện, không qua ghi nhận → A7
    Edge(id="E052", source="N001", target="N012", intent="phan_doi_gia_truc_tiep",
         condition="Khách chê giá ngay từ đầu",
         examples=["Đắt quá không mua nổi", "Giá này thì thôi"]),
    Edge(id="E053", source="N001", target="N052", intent="hoi_ngan_sach",
         condition="Khách chủ động nói về ngân sách",
         examples=["Anh có khoảng 3 tỷ", "Ngân sách tầm 2 tỷ rưỡi"]),
    Edge(id="E054", source="N001", target="N054", intent="hoi_uu_dai",
         condition="Khách hỏi về chiết khấu, ưu đãi",
         examples=["Có chiết khấu gì không", "Ưu đãi thế nào"]),
]


def build_tree() -> ScenarioTree:
    return ScenarioTree(
        id="TREE-sunrise-v1",
        project_id="sunrise",
        version="0.1.0",
        title="Sunrise Residence — cây kịch bản tư vấn bán hàng",
        root="N001",
        nodes=NODES,
        edges=EDGES,
        claims=CLAIMS,
        status="in_review",
    )


# Lỗi cài sẵn, để đối chiếu với báo cáo đo
DEFECTS_INJECTED = {
    "C1": "N050 — cam kết 'bên em cam kết cho thuê' + dùng claim C007 bị cấm hứa",
    "B1": "N051 — node trả lời không tham chiếu claim nào",
    "A4": "N052 — nút cụt, không nhánh đi tiếp, không đánh dấu nút kết",
    "A5": "N053 — không có cạnh nào trỏ tới, không tới được từ gốc",
    "B4": "N054 — dùng claim C008 đã hết hiệu lực",
    "A6": "E050 ↔ E051 — hai nhánh anh em có câu mẫu gần trùng",
    "A7": "E052 — vào thẳng nút phản biện N012 không qua nút ghi nhận",
    "A1": "taxonomy còn thiếu nhánh: kha_nang_chi_tra, tien_do_ban_giao, san_pham_vi_tri, canh_tranh, can_hoi_y_kien, khong_tin_moi_gioi",
    "C4": "N050 — node nhiệt tình cho nội dung cần thận trọng",
}
