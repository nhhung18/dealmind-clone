"""Hồ sơ khách sinh theo ma trận cho AI đóng vai khách.

Ba biến chính, mỗi biến đổi LUỒNG hội thoại chứ không chỉ đổi giọng văn:

    behavior_style     dè dặt · nóng tính · phân tích · cả tin
                       → hỏi lại mấy lần, có ngắt lời không, có khoá chủ đề đòi số liệu không,
                         có dễ chấp nhận câu trả lời chung chung không
    buying_intent      thăm dò · đang so sánh · sẵn sàng chốt
                       → mở lời ở đâu, thêm thắc mắc nào, phải chốt mấy lần mới đồng ý
    primary_objection  quan tâm giá · quan tâm pháp lý · quan tâm dòng tiền
                       → hàng đợi thắc mắc chính, và chủ đề khách nóng tính kéo về khi ngắt lời

4 × 3 × 3 = 36 tổ hợp. Thêm hoàn cảnh (7), tên gọi và một thắc mắc phụ ngẫu nhiên thì ra
hàng trăm khách khác nhau. Mọi tham số rẽ nhánh do code đọc trong policy.py — model chỉ
nhận phần mô tả để nói cho đúng vai.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from itertools import product
from typing import Any

from .schema import Topic
from .topics import INTENT_TOPIC

RANDOM = "random"

# Mười rào cản — cùng taxonomy với cổng đo A1 (tests/test_scenario_graph.py kiểm)
OBJECTIONS: dict[str, str] = {
    "gia_cao": "giá cao, dự án bên cạnh rẻ hơn",
    "kha_nang_chi_tra": "vượt ngân sách",
    "tai_chinh_vay": "không chắc vay được, lãi suất cao",
    "thoi_diem": "muốn chờ thêm, để năm sau tính",
    "phap_ly": "bao giờ có sổ, dự án đủ pháp lý chưa",
    "tien_do_ban_giao": "sợ chậm bàn giao",
    "san_pham_vi_tri": "xa trung tâm, hướng hoặc tầng không hợp",
    "canh_tranh": "đang xem một dự án khác",
    "can_hoi_y_kien": "phải về bàn với gia đình",
    "khong_tin_moi_gioi": "sale nào cũng nói hay",
}

# --------------------------------------------------------------------------- #
# Ba biến của ma trận
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BehaviorStyle:
    id: str
    ten: str
    cach_noi: str
    persistence: int  # hỏi lại bao nhiêu lần trước khi bỏ qua một thắc mắc
    closing_attempts: int  # cần sale chốt đúng bao nhiêu lần mới đồng ý (trước khi cộng ý định mua)
    interrupt_after: int | None = None  # sale nán ở chủ đề mềm quá N lượt thì ngắt lời
    locks_on_numbers: bool = False  # chưa nghe số liệu thì khoá chủ đề
    lenient: bool = False  # chấp nhận câu trả lời đúng hướng dù thiếu căn cứ
    topic_bias: dict[Topic, float] = field(default_factory=dict)


@dataclass(frozen=True)
class BuyingIntent:
    id: str
    ten: str
    bieu_hien: str
    canh_mo_dau: str
    closing_delta: int  # cộng vào số lần phải chốt
    extra_objection: str | None
    opening_topic: Topic | None  # None: mở lời ở chủ đề của mối quan tâm chính
    topic_bias: dict[Topic, float] = field(default_factory=dict)


@dataclass(frozen=True)
class PrimaryObjection:
    id: str
    ten: str
    mo_ta: str
    intents: tuple[str, ...]
    topic: Topic


BEHAVIOR_STYLES: dict[str, BehaviorStyle] = {
    s.id: s
    for s in [
        BehaviorStyle("de_dat", "Dè dặt",
                      "Nói chậm, câu ngắn, hay dừng lại nghĩ. Không gay gắt nhưng không dễ tin, hỏi lại khi "
                      "thấy câu trả lời chung chung.",
                      persistence=3, closing_attempts=2,
                      topic_bias={Topic.PHAP_LY: 1, Topic.TIEN_DO_BAN_GIAO: 1}),
        BehaviorStyle("nong_tinh", "Nóng tính",
                      "Nói nhanh, hỏi dồn, cắt lời. Đòi câu trả lời ngay, dễ gay gắt khi bị trả lời lòng vòng.",
                      persistence=2, closing_attempts=1, interrupt_after=2),
        BehaviorStyle("phan_tich", "Phân tích",
                      "Bình tĩnh, hỏi từng lớp, yêu cầu nói rõ giả định và con số. Sale nói quá thì bắt lại ngay "
                      "bằng một câu hỏi.",
                      persistence=3, closing_attempts=1, locks_on_numbers=True,
                      topic_bias={Topic.CHI_TIET_SAN_PHAM: 1}),
        BehaviorStyle("ca_tin", "Cả tin",
                      "Dễ tin, dễ bị thuyết phục bởi lời hứa, ít hỏi lại. Nghe sale nói chắc chắn là yên tâm.",
                      persistence=1, closing_attempts=1, lenient=True),
    ]
}

BUYING_INTENTS: dict[str, BuyingIntent] = {
    i.id: i
    for i in [
        BuyingIntent("tham_do", "Thăm dò", "chưa có kế hoạch mua cụ thể, đi xem cho biết",
                     "Khách đi một vòng nhà mẫu, cầm tờ rơi, chưa vội hỏi gì.",
                     closing_delta=1, extra_objection="thoi_diem", opening_topic=Topic.KHAM_PHA_NHU_CAU,
                     topic_bias={Topic.KHAM_PHA_NHU_CAU: 2}),
        BuyingIntent("dang_so_sanh", "Đang so sánh", "đang cân giữa dự án này và một dự án khác",
                     "Khách đặt lên bàn bảng giá của một dự án khác vừa xem.",
                     closing_delta=0, extra_objection="canh_tranh", opening_topic=None,
                     topic_bias={Topic.SO_SANH_DOI_THU: 2}),
        BuyingIntent("san_sang_chot", "Sẵn sàng chốt", "đã có ngân sách, muốn giữ chỗ nếu thấy ổn",
                     "Khách hẹn trước, đến đúng giờ và hỏi ngay căn nào còn trống.",
                     closing_delta=-1, extra_objection=None, opening_topic=None,
                     topic_bias={Topic.CHOT_SALE: 2}),
    ]
}

PRIMARY_OBJECTIONS: dict[str, PrimaryObjection] = {
    o.id: o
    for o in [
        PrimaryObjection("gia", "Quan tâm giá", "Điều băn khoăn nhất là giá và tổng số tiền phải bỏ ra.",
                         ("gia_cao", "kha_nang_chi_tra"), Topic.CHINH_SACH_GIA),
        PrimaryObjection("phap_ly", "Quan tâm pháp lý", "Điều băn khoăn nhất là sổ, giấy phép và tiến độ bàn giao.",
                         ("phap_ly", "tien_do_ban_giao"), Topic.PHAP_LY),
        PrimaryObjection("dong_tien", "Quan tâm dòng tiền",
                         "Điều băn khoăn nhất là vay được bao nhiêu và mỗi tháng phải trả bao nhiêu.",
                         ("tai_chinh_vay", "kha_nang_chi_tra"), Topic.TAI_CHINH_VAY),
    ]
}

# --------------------------------------------------------------------------- #
# Hoàn cảnh và tên gọi — chỉ đổi giọng văn, không đổi luồng
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Background:
    id: str
    ten: str
    mo_ta: str
    cach_noi: str


BACKGROUNDS: dict[str, Background] = {
    b.id: b
    for b in [
        Background("gia_dinh_tre", "Gia đình trẻ", "Vợ chồng trẻ, con nhỏ, mua căn đầu tiên để ở.",
                   "Hay nhắc tới con cái, trường học, sự an toàn."),
        Background("mua_lan_dau", "Người mua nhà lần đầu", "Chưa từng mua bất động sản, chưa rành thủ tục.",
                   "Hỏi những câu cơ bản, dễ bối rối khi nghe thuật ngữ."),
        Background("nha_dau_tu", "Nhà đầu tư", "Đã có vài căn cho thuê, xem dự án để xuống tiền nếu có lời.",
                   "Hay nói chuyện lợi suất, thanh khoản."),
        Background("doanh_nhan", "Doanh nhân", "Chủ doanh nghiệp, rất bận, quyết nhanh nếu thấy hợp.",
                   "Nói ngắn, đi thẳng vào việc."),
        Background("khach_cao_cap", "Khách cao cấp", "Tài chính mạnh, quan tâm chất lượng hoàn thiện và sự riêng tư.",
                   "Lịch sự nhưng kén, để ý thái độ phục vụ."),
        Background("nguoi_lon_tuoi", "Người lớn tuổi", "Đã nghỉ hưu, mua cho con cháu, tin người quen hơn quảng cáo.",
                   "Cần giải thích rõ ràng, không thích bị giục."),
        Background("dan_tai_chinh", "Người làm tài chính", "Làm ngân hàng, tự tính được dòng tiền.",
                   "Hay hỏi giả định đằng sau con số."),
    ]
}

NAMES: dict[str, tuple[str, ...]] = {
    "anh": ("Minh", "Tuấn", "Hùng", "Nam", "Phong", "Quân", "Khoa", "Đức"),
    "chị": ("Hà", "Lan", "Mai", "Thảo", "Hương", "Ngọc", "Trang", "Linh"),
}
DEFAULT_BACKGROUND = {"gia": "nha_dau_tu", "phap_ly": "gia_dinh_tre", "dong_tien": "dan_tai_chinh"}

# --------------------------------------------------------------------------- #
# Hồ sơ
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class CustomerProfile:
    id: str
    ten: str
    mo_ta: str
    cach_noi: str
    hanh_vi: str
    canh_mo_dau: str
    behavior_style: str
    buying_intent: str
    primary_objection: str
    background: str
    ten_goi: str
    xung_ho: str
    extra_objection: str | None
    objections: tuple[str, ...]
    opening_topic: Topic
    difficulty: str = "medium"  # easy | medium | hard | very_hard (từ SalesLLM benchmark)
    buy_inclination: float = 0.5  # 0.0 - 1.0 (từ SalesLLM benchmark)

    def spec(self) -> dict[str, Any]:
        """Đủ để dựng lại y hệt hồ sơ này — phiên luyện lưu spec, mỗi lượt dựng lại từ spec."""
        return {
            "behavior_style": self.behavior_style,
            "buying_intent": self.buying_intent,
            "primary_objection": self.primary_objection,
            "background": self.background,
            "ten_goi": self.ten_goi,
            "xung_ho": self.xung_ho,
            "extra_objection": self.extra_objection,
            "difficulty": self.difficulty,
            "buy_inclination": self.buy_inclination,
        }

    def to_salesllm_prompt(self, language: str = "vi") -> str:
        """Định dạng hồ sơ theo chuẩn CustomerLM / SalesLLM user_system_prompt."""
        info = {
            "name": f"{self.xung_ho.capitalize()} {self.ten_goi}",
            "gender": "male" if self.xung_ho == "anh" else "female",
            "background": self.background,
            "behavior_style": self.behavior_style,
            "buying_intent": self.buying_intent,
        }
        lines = [
            f"- Difficulty level: {self.difficulty}",
            f"- Buy-inclination score: {self.buy_inclination:.2f}",
            f"- Persona: {self.mo_ta}",
            "CUSTOMER_INFORMATION (private):",
            "Basic information",
            json.dumps(info, ensure_ascii=False),
            "Motivation",
            self.hanh_vi,
            "Pain points",
            "; ".join(self.objections),
            "Communication preference",
            self.cach_noi,
            "Language",
            "Vietnamese" if language == "vi" else ("English" if language == "en" else "Chinese"),
        ]
        return "\n".join(lines)


def _check(name: str, value: str | None, valid: dict | tuple) -> list[str]:
    return [] if value in valid else [f"{name} «{value}» không hợp lệ; chọn một trong {sorted(valid)}"]


def build_profile(
    behavior_style: str,
    buying_intent: str,
    primary_objection: str,
    *,
    background: str | None = None,
    ten_goi: str | None = None,
    xung_ho: str | None = None,
    extra_objection: str | None = None,
) -> CustomerProfile:
    """Dựng một hồ sơ từ toạ độ trong ma trận. Mã lạ thì báo lỗi kèm danh sách mã hợp lệ."""
    background = background or DEFAULT_BACKGROUND.get(primary_objection, "gia_dinh_tre")
    xung_ho = xung_ho or "anh"
    problems = (
        _check("behavior_style", behavior_style, BEHAVIOR_STYLES)
        + _check("buying_intent", buying_intent, BUYING_INTENTS)
        + _check("primary_objection", primary_objection, PRIMARY_OBJECTIONS)
        + _check("background", background, BACKGROUNDS)
        + _check("xung_ho", xung_ho, tuple(NAMES))
        + (_check("extra_objection", extra_objection, OBJECTIONS) if extra_objection else [])
    )
    if problems:
        raise ValueError("; ".join(problems))

    style = BEHAVIOR_STYLES[behavior_style]
    intent = BUYING_INTENTS[buying_intent]
    primary = PRIMARY_OBJECTIONS[primary_objection]
    bg = BACKGROUNDS[background]
    ten_goi = ten_goi or NAMES[xung_ho][0]
    queue = [*primary.intents, *([intent.extra_objection] if intent.extra_objection else []),
             *([extra_objection] if extra_objection else [])]
    objections = tuple(dict.fromkeys(queue))[:4]

    # Suy luận difficulty & buy_inclination tương thích SalesLLM benchmark
    # BuyingIntent: san_sang_chot -> 0.85, dang_so_sanh -> 0.50, tham_do -> 0.20
    # BehaviorStyle: ca_tin (dễ), de_dat/phan_tich (vừa), nong_tinh (khó)
    intent_score_map = {"san_sang_chot": 0.85, "dang_so_sanh": 0.50, "tham_do": 0.20}
    buy_inclination = intent_score_map.get(buying_intent, 0.50)

    if behavior_style == "ca_tin" and buying_intent == "san_sang_chot":
        difficulty = "easy"
    elif behavior_style in ("nong_tinh", "phan_tich") and buying_intent == "tham_do":
        difficulty = "hard"
    elif behavior_style == "nong_tinh" and primary_objection == "phap_ly":
        difficulty = "very_hard"
    else:
        difficulty = "medium"

    return CustomerProfile(
        id=f"{behavior_style}.{buying_intent}.{primary_objection}",
        ten=f"{xung_ho.capitalize()} {ten_goi} · {bg.ten.lower()}, {style.ten.lower()}",
        mo_ta=f"{bg.mo_ta} {primary.mo_ta} Hiện {intent.bieu_hien}.",
        cach_noi=f"{style.cach_noi} {bg.cach_noi}",
        hanh_vi=f"{style.ten}; {intent.ten.lower()} ({intent.bieu_hien}); {primary.ten.lower()}",
        canh_mo_dau=intent.canh_mo_dau,
        behavior_style=behavior_style,
        buying_intent=buying_intent,
        primary_objection=primary_objection,
        background=background,
        ten_goi=ten_goi,
        xung_ho=xung_ho,
        extra_objection=extra_objection,
        objections=objections,
        opening_topic=intent.opening_topic or primary.topic,
        difficulty=difficulty,
        buy_inclination=buy_inclination,
    )


def _pick(rng: random.Random, value: str | None, options: dict) -> str:
    return rng.choice(sorted(options)) if value in (None, RANDOM) else value


def generate_random_persona(
    *,
    seed: int | str | None = None,
    behavior_style: str | None = None,
    buying_intent: str | None = None,
    primary_objection: str | None = None,
    background: str | None = None,
    xung_ho: str | None = None,
) -> CustomerProfile:
    """Phối ngẫu nhiên các biến của ma trận. Biến nào truyền mã cụ thể thì giữ nguyên, bỏ trống
    hoặc "random" thì bốc ngẫu nhiên. Cùng seed và cùng tham số thì ra đúng một khách."""
    rng = random.Random(seed)
    style = _pick(rng, behavior_style, BEHAVIOR_STYLES)
    intent = _pick(rng, buying_intent, BUYING_INTENTS)
    primary = _pick(rng, primary_objection, PRIMARY_OBJECTIONS)
    bg = _pick(rng, background, BACKGROUNDS)
    xh = _pick(rng, xung_ho, NAMES)
    ten_goi = rng.choice(NAMES[xh]) if xh in NAMES else None
    taken = set(PRIMARY_OBJECTIONS[primary].intents) if primary in PRIMARY_OBJECTIONS else set()
    extra = rng.choice([None, *sorted(set(OBJECTIONS) - taken)])
    return build_profile(style, intent, primary, background=bg, ten_goi=ten_goi, xung_ho=xh, extra_objection=extra)


def matrix_combinations() -> list[tuple[str, str, str]]:
    return list(product(BEHAVIOR_STYLES, BUYING_INTENTS, PRIMARY_OBJECTIONS))


def sample_personas(n: int, seed: int | str | None = None) -> list[CustomerProfile]:
    """n khách phủ đều ma trận: đi lần lượt qua 36 tổ hợp, phần còn lại (hoàn cảnh, tên,
    thắc mắc phụ) bốc ngẫu nhiên — để danh sách không dồn vào vài tổ hợp."""
    rng = random.Random(seed)
    combos = matrix_combinations()
    rng.shuffle(combos)
    return [
        generate_random_persona(
            seed=rng.random(), behavior_style=s, buying_intent=i, primary_objection=o
        )
        for s, i, o in (combos[k % len(combos)] for k in range(n))
    ]


# Bốn toạ độ mặc định cho giao diện chọn nhanh — dựng từ ma trận, không viết tay từng khách
PRESET_COORDINATES: dict[str, dict[str, str]] = {
    "de_dat": {"buying_intent": "tham_do", "primary_objection": "phap_ly",
               "background": "gia_dinh_tre", "xung_ho": "anh", "ten_goi": "Minh"},
    "nong_tinh": {"buying_intent": "dang_so_sanh", "primary_objection": "gia",
                  "background": "nha_dau_tu", "xung_ho": "chị", "ten_goi": "Hà"},
    "phan_tich": {"buying_intent": "dang_so_sanh", "primary_objection": "phap_ly",
                  "background": "dan_tai_chinh", "xung_ho": "anh", "ten_goi": "Tuấn"},
    "ca_tin": {"buying_intent": "san_sang_chot", "primary_objection": "gia",
               "background": "mua_lan_dau", "xung_ho": "chị", "ten_goi": "Lan"},
}
CUSTOMER_PROFILES: dict[str, CustomerProfile] = {
    style: build_profile(style, **coords) for style, coords in PRESET_COORDINATES.items()
}


def resolve_profile(spec: dict) -> CustomerProfile:
    """Dựng lại hồ sơ từ spec lưu trong phiên. Phiên tạo trước khi có ma trận lưu {"preset": …}."""
    if "preset" in spec:
        return CUSTOMER_PROFILES[spec["preset"]]
    # Lọc bỏ các trường phụ (như difficulty, buy_inclination) nếu build_profile không nhận
    allowed_keys = {
        "behavior_style",
        "buying_intent",
        "primary_objection",
        "background",
        "ten_goi",
        "xung_ho",
        "extra_objection",
    }
    clean_kwargs = {k: v for k, v in spec.items() if k in allowed_keys}
    return build_profile(**clean_kwargs)


# --------------------------------------------------------------------------- #
# Tham số rẽ nhánh — policy.py chỉ đọc cái này
# --------------------------------------------------------------------------- #


def describe_policy(profile: CustomerProfile) -> list[str]:
    """Luật rẽ nhánh của khách viết thành câu cho người tập đọc — cùng nguồn với policy.py."""
    p = branch_policy(profile)
    lines = []
    if p.interrupt_after:
        lines.append(f"Ngắt lời nếu bạn nói lan man quá {p.interrupt_after} lượt, kéo về chuyện khách cần")
    if p.lock_topics:
        lines.append("Không cho chuyển chủ đề khi chưa nghe con số cụ thể có căn cứ")
    if p.lenient:
        lines.append("Dễ chấp nhận câu trả lời chung chung — nhưng câu của bạn vẫn bị chấm như thường")
    lines.append(f"Hỏi lại tối đa {p.persistence} lần cho mỗi thắc mắc chưa được trả lời thoả đáng")
    lines.append(f"Cần bạn chốt đúng {p.closing_attempts} lần mới đồng ý giữ chỗ")
    return lines


@dataclass(frozen=True)
class BranchPolicy:
    topic_bias: dict[str, float]
    interrupt_after: int | None
    interrupt_to: tuple[str, ...]
    lock_topics: tuple[str, ...]
    persistence: int
    closing_attempts: int
    lenient: bool = False


def branch_policy(profile: CustomerProfile) -> BranchPolicy:
    style = BEHAVIOR_STYLES[profile.behavior_style]
    intent = BUYING_INTENTS[profile.buying_intent]
    primary = PRIMARY_OBJECTIONS[profile.primary_objection]

    bias: dict[str, float] = {}
    for source in (style.topic_bias, intent.topic_bias, {primary.topic: 2}):
        for t, w in source.items():
            bias[t.value] = bias.get(t.value, 0.0) + w
    for o in profile.objections:  # điều khách đang vướng cũng là điều khách quan tâm
        t = INTENT_TOPIC[o].value
        bias[t] = bias.get(t, 0.0) + 1

    return BranchPolicy(
        topic_bias=bias,
        interrupt_after=style.interrupt_after,
        # Khách nóng tính kéo về đúng điều mình quan tâm nhất, rồi mới tới giá
        interrupt_to=tuple(dict.fromkeys([primary.topic.value, Topic.CHINH_SACH_GIA.value]))
        if style.interrupt_after
        else (),
        lock_topics=tuple(dict.fromkeys([primary.topic.value, Topic.PHAP_LY.value, Topic.CHI_TIET_SAN_PHAM.value]))
        if style.locks_on_numbers
        else (),
        persistence=style.persistence,
        closing_attempts=max(1, style.closing_attempts + intent.closing_delta),
        lenient=style.lenient,
    )
