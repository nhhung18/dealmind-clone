"""Mô hình dữ liệu cho cây kịch bản (Conditions Tree).

Nguyên tắc tách trách nhiệm — đây là điểm cốt lõi của kiến trúc:

    Claim  giữ SỰ THẬT   — câu khẳng định có thật, truy được về tài liệu gốc
    Node   giữ LỜI NÓI   — text mẫu + giọng điệu cảm xúc, KHÔNG tự chứa dữ kiện
    Edge   giữ LOGIC     — điều kiện rẽ nhánh, router chỉ chọn trong tập cạnh con

Vì sao tách: node được lead duyệt bằng mắt, claim được đối chiếu với tài liệu
bằng máy, còn LLM lúc chạy chỉ diễn đạt lại node theo tone — không được thêm
dữ kiện nào ngoài `allowed_claims`. Không tách thì mọi thứ trộn vào prompt và
không ai kiểm được câu nào lấy từ đâu.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

# --------------------------------------------------------------------------- #
# Giọng điệu cảm xúc
# --------------------------------------------------------------------------- #


class Tone(StrEnum):
    """Tập giọng điệu ĐÓNG. Đóng để router và người duyệt nói cùng một ngôn ngữ,
    và để đo được "tone có hợp tình huống không" — tone tự do thì không đo được."""

    TRUNG_TINH = "trung_tinh"  # cung cấp thông tin, không đẩy
    DONG_CAM = "dong_cam"  # khách lo lắng, phản đối về cảm xúc
    TRAN_AN = "tran_an"  # khách sợ rủi ro, cần cam kết an toàn
    QUYET_DOAN = "quyet_doan"  # khách do dự, cần một hướng rõ ràng
    THAN_TRONG = "than_trong"  # chủ đề pháp lý, cam kết — nói dè dặt có chủ đích
    NHIET_TINH = "nhiet_tinh"  # khách đã quan tâm, đẩy tới bước sau


class ToneSpec(BaseModel):
    """Giọng điệu của một node. `intensity` để phân biệt "đồng cảm nhẹ" với
    "đồng cảm mạnh" mà không phải đẻ thêm nhãn."""

    label: Tone
    intensity: Literal[1, 2, 3] = 2

    def key(self) -> str:
        return f"{self.label.value}:{self.intensity}"


# --------------------------------------------------------------------------- #
# Chủ đề hội thoại
# --------------------------------------------------------------------------- #


class Topic(StrEnum):
    """Tập chủ đề ĐÓNG — đơn vị định tuyến lúc luyện tập. Khách đi theo chủ đề
    chứ không đi theo cạnh con của một nút, nên hội thoại chuyển qua lại giữa các
    nhánh được. Đóng để router phân loại được và persona gắn thiên hướng được."""

    KHAM_PHA_NHU_CAU = "kham_pha_nhu_cau"
    CHI_TIET_SAN_PHAM = "chi_tiet_san_pham"  # diện tích, hướng, tiện ích, vị trí
    CHINH_SACH_GIA = "chinh_sach_gia"  # giá, thanh toán, chiết khấu, ưu đãi
    TAI_CHINH_VAY = "tai_chinh_vay"
    PHAP_LY = "phap_ly"
    TIEN_DO_BAN_GIAO = "tien_do_ban_giao"
    SO_SANH_DOI_THU = "so_sanh_doi_thu"
    THUONG_LUONG = "thuong_luong"  # do dự, hỏi ý kiến gia đình, chưa tin sale
    CHOT_SALE = "chot_sale"


# --------------------------------------------------------------------------- #
# Claim — đơn vị sự thật
# --------------------------------------------------------------------------- #


class ClaimCategory(StrEnum):
    GIA = "gia"  # giá, đơn giá, tổng giá
    THANH_TOAN = "thanh_toan"  # tiến độ thanh toán, chiết khấu
    PHAP_LY = "phap_ly"  # sổ, giấy phép, tình trạng pháp lý
    TIEN_DO = "tien_do"  # tiến độ xây dựng, bàn giao
    VAY = "vay"  # chính sách vay, lãi suất, ân hạn
    SAN_PHAM = "san_pham"  # diện tích, hướng, tầng, tiện ích
    CHINH_SACH = "chinh_sach"  # cam kết thuê lại, đổi trả, ưu đãi


class Claim(BaseModel):
    """Một câu khẳng định có thể kiểm chứng, trích từ tài liệu lead cung cấp.

    `source_span` bắt buộc — không có trích dẫn gốc thì không phải claim, chỉ là
    lời đồn. Đây là chỗ chặn ảo giác ở tầng dữ liệu, trước khi chạm tới LLM.
    """

    id: str = Field(pattern=r"^C\d{3,}$")
    text: str = Field(min_length=10)
    category: ClaimCategory
    source_doc: str
    source_span: str = Field(min_length=10, description="Trích nguyên văn từ tài liệu")
    project_id: str

    # Lead duyệt từng claim. Claim chưa duyệt không được node nào dùng.
    approved: bool = False
    approved_by: str | None = None
    approved_at: datetime | None = None

    # Claim hết hiệu lực theo thời gian (bảng giá đổi, chính sách đổi)
    valid_until: datetime | None = None

    # Câu KHÔNG được nói dù tài liệu có nhắc — vd cam kết lợi nhuận
    is_forbidden_to_promise: bool = False


# --------------------------------------------------------------------------- #
# Node — đơn vị lời nói
# --------------------------------------------------------------------------- #


class NodeKind(StrEnum):
    ROOT = "root"
    PROBE = "probe"  # câu hỏi khai thác nhu cầu
    ANSWER = "answer"  # trả lời có dữ kiện
    ACKNOWLEDGE = "acknowledge"  # ghi nhận phản đối, chưa phản biện (bước L+A của LAARC)
    REFRAME = "reframe"  # đặt lại vấn đề
    CLOSE = "close"  # chốt hoặc hẹn bước tiếp
    HANDOFF = "handoff"  # chuyển người thật
    REFUSE = "refuse"  # từ chối trả lời (ngoài thẩm quyền)


class Node(BaseModel):
    """Một nút trong cây.

    Node CHỈ chịu trách nhiệm hai thứ: text bên trong và giọng điệu.
    Nó không tự quyết định đi đâu tiếp (việc của Edge) và không tự chứa
    dữ kiện (việc của Claim).
    """

    id: str = Field(pattern=r"^N\d{3,}$")
    kind: NodeKind
    title: str = Field(min_length=3, description="Nhãn ngắn cho lead nhìn trên cây")

    # Text mẫu — lead duyệt đúng câu này. Lúc chạy LLM chỉ diễn đạt lại,
    # không được thêm dữ kiện. {{slot}} là chỗ chèn claim.
    utterance_template: str = Field(min_length=10)
    tone: ToneSpec

    # Danh sách claim node được phép dùng. Rỗng = node thuần cảm xúc,
    # không được nói bất cứ con số nào.
    allowed_claims: list[str] = Field(default_factory=list)

    # Điều tuyệt đối không được nói ở node này, kể cả khi khách hỏi thẳng
    guardrails: list[str] = Field(default_factory=list)

    # Chủ đề của node trong đồ thị chủ đề. Tuỳ chọn: cây cũ không có trường này
    # thì topics.node_topic() suy ra từ loại nút, claim và cạnh đi vào.
    topic: Topic | None = None

    is_terminal: bool = False

    # Trạng thái duyệt của lead
    review_status: Literal["draft", "approved", "rejected", "needs_edit"] = "draft"
    review_note: str | None = None

    @field_validator("utterance_template")
    @classmethod
    def _no_raw_numbers(cls, v: str) -> str:
        """Chặn viết số thẳng vào text. Số phải đến từ claim qua slot {{...}},
        nếu không thì bảng giá đổi mà node vẫn nói số cũ."""
        import re

        # Cho phép số trong slot và số thứ tự nhỏ (1., 2.)
        stripped = re.sub(r"\{\{[^}]+\}\}", "", v)
        stripped = re.sub(r"\b\d\.", "", stripped)
        if re.search(r"\b\d{3,}\b", stripped):
            raise ValueError(
                "Không viết số lớn thẳng vào utterance_template — "
                "đưa vào Claim rồi tham chiếu bằng {{slot}}"
            )
        return v


# --------------------------------------------------------------------------- #
# Edge — đơn vị logic
# --------------------------------------------------------------------------- #


class Edge(BaseModel):
    """Một nhánh rẽ. Router chỉ chọn trong tập cạnh đi ra từ node hiện tại —
    không phải chọn trong toàn cây. Nhờ vậy bài toán định tuyến luôn là phân loại
    tập đóng cỡ 2–5 lớp, đo được và ổn định."""

    id: str = Field(pattern=r"^E\d{3,}$")
    source: str
    target: str

    # Nhãn ý định của khách — là lớp mà router phải đoán
    intent: str = Field(min_length=3)
    condition: str = Field(description="Mô tả điều kiện bằng tiếng Việt cho lead đọc")

    # Câu mẫu của khách rơi vào nhánh này. Vừa là tài liệu cho lead,
    # vừa là dữ liệu đo độ lẫn giữa các nhánh anh em.
    examples: list[str] = Field(default_factory=list, min_length=2)

    priority: int = 0  # cạnh cùng điều kiện thì cạnh priority cao được chọn trước


# --------------------------------------------------------------------------- #
# Tree
# --------------------------------------------------------------------------- #


class EditorPosition(BaseModel):
    x: float = Field(ge=0, le=100000, allow_inf_nan=False)
    y: float = Field(ge=0, le=100000, allow_inf_nan=False)


class ScenarioTree(BaseModel):
    id: str
    project_id: str
    version: str
    title: str

    root: str
    nodes: list[Node]
    edges: list[Edge]
    claims: list[Claim]
    # Saved scope for generated trees; legacy trees retain the caller's taxonomy.
    taxonomy: list[str] | None = Field(default=None, min_length=1, max_length=30)
    editor_positions: dict[str, EditorPosition] = Field(default_factory=dict)

    status: Literal["draft", "in_review", "approved", "archived"] = "draft"
    created_at: datetime = Field(default_factory=datetime.now)

    # --- tiện ích tra cứu ---

    def node(self, node_id: str) -> Node | None:
        return next((n for n in self.nodes if n.id == node_id), None)

    def claim(self, claim_id: str) -> Claim | None:
        return next((c for c in self.claims if c.id == claim_id), None)

    def children(self, node_id: str) -> list[Edge]:
        return sorted(
            (e for e in self.edges if e.source == node_id),
            key=lambda e: -e.priority,
        )

    def reachable(self) -> set[str]:
        seen: set[str] = set()
        stack = [self.root]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(e.target for e in self.edges if e.source == cur)
        return seen
