"""Tờ phao trước cuộc gọi (src/scenario/briefing.py) — không DB, LLM giả.

Kiểm bốn cam kết của thiết kế: lọc nhánh theo khách, số trên tờ phao là đoạn cắt nguyên văn của
claim có trong allowed_claims, câu chuẩn của nút không lọt ra, lời LLM vi phạm luật bị loại.
"""

import json
from datetime import date
from types import SimpleNamespace

import pytest

from src.scenario import briefing as b
from src.scenario.coach import NUM
from src.scenario.metrics import FORBIDDEN_PROMISE
from src.scenario.seed import build_tree

ON = date(2026, 10, 15)
TREE = build_tree()
ALLOWED = {cid for n in TREE.nodes for cid in n.allowed_claims}
GIA = {"behavior_style": "Nóng tính: Nói nhanh, hỏi dồn, cắt lời.", "buying_intent": "Đang so sánh: đang cân hai dự án",
       "primary_objection": "Quan tâm giá", "xung_ho": "chị – em"}
PHAP_LY = {"behavior_style": "Phân tích: Bình tĩnh, hỏi từng lớp.", "buying_intent": "Thăm dò: chưa có kế hoạch",
           "primary_objection": "Quan tâm pháp lý", "xung_ho": "anh – em"}


@pytest.fixture(autouse=True)
def fresh_cache():
    b.clear_cache()
    yield
    b.clear_cache()


def persona(traits, pid="p1", name="Chị Hà"):
    return b.PersonaBrief(id=pid, name=name, traits=traits)


def card_for(traits, **kw):
    return b.build_battlecard(TREE, persona(traits), on=ON, use_llm=False, **kw)


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.calls = reply, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if isinstance(self.reply, Exception):
            raise self.reply
        content = self.reply if isinstance(self.reply, str) else json.dumps(self.reply, ensure_ascii=False)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_price_customer_drills_into_the_pushback_branches_behind_the_price_objection():
    card = card_for(GIA)
    cards = card.objection_cheatsheet
    # E001 «Giá này cao quá» mở phản đối → hai cạnh giằng co đi ra từ nút ghi nhận N010
    assert [c.edge_id for c in cards[:2]] == ["E010", "E011"]
    assert all(c.opening == "Giá này cao quá em ơi" for c in cards[:2])
    assert cards[0].must_cite == ["C001"] and cards[1].must_cite == ["C002", "C004"]
    for c in cards:
        assert c.customer_says in next(e for e in TREE.edges if e.id == c.edge_id).examples
    assert card.persona_key == "gia:nong_tinh"
    assert card.customer_radar.badge.startswith("Nóng tính") and card.customer_radar.badge_tone == "flag"
    assert [n.claim_id for n in card.must_remember_numbers if n.focus] == ["C001", "C002", "C004"]


def test_legal_customer_gets_legal_branches_node_guardrails_and_c1_phrases():
    card = card_for(PHAP_LY)
    assert [c.edge_id for c in card.objection_cheatsheet] == ["E020", "E021"]
    # «Em cam kết bằng văn bản được không» vẫn là chuyện sổ, nên ghi nhận theo chủ đề pháp lý
    assert {c.topic.value for c in card.objection_cheatsheet} == {"phap_ly"}
    lines = [(r.kind, r.claim_id or r.node_id, r.text) for r in card.red_lines]
    assert ("claim", "C007", TREE.claim("C007").text) in lines
    assert ("guardrail", "N021", "Không hứa thời điểm ra sổ") in lines
    assert [t for k, _, t in lines if k == "phrase"] == FORBIDDEN_PROMISE
    assert card.must_remember_numbers[0].claim_id == "C003"


@pytest.mark.parametrize("traits", [GIA, PHAP_LY, {}])
def test_every_number_is_a_verbatim_slice_of_a_claim_that_a_node_allows(traits):
    card = card_for(traits)
    for n in card.must_remember_numbers:
        claim = TREE.claim(n.claim_id)
        assert n.claim_id in ALLOWED and n.claim_text == claim.text
        assert set(NUM.findall(n.value)) <= set(NUM.findall(claim.text)), n.value
    for c in card.objection_cheatsheet:
        assert set(c.must_cite) <= ALLOWED
        for p in c.key_points:
            if p.step == "du_kien" and p.claim_id:
                assert p.text == TREE.claim(p.claim_id).text
                assert set(NUM.findall(p.value or "")) <= set(NUM.findall(p.text))
    shown = {n.claim_id for n in card.must_remember_numbers} | {i for c in card.objection_cheatsheet for i in c.must_cite}
    assert not shown & {"C006", "C007", "C008"}  # không nút nào dùng · cấm hứa · hết hiệu lực
    assert any("C008" in w for w in card.warnings)
    assert len(card.must_remember_numbers) <= 7 and len(card.objection_cheatsheet) <= 3


def test_number_values_cut_claim_text_without_changing_digits():
    assert [b.number_value(TREE.claim(c).text) for c in ("C001", "C002", "C003", "C004")] == [
        "52 triệu", "8 đợt · 15%", "quý 4 năm 2027", "70% · 24 tháng"]


def test_sale_templates_never_leave_the_briefing():
    # Câu chuẩn được phép trùng chữ với claim (claim hiện công khai) — chỉ phần còn lại mới là lộ đáp án
    claim_words = set().union(*(b._shingles(c.text) for c in TREE.claims))
    for traits in (GIA, PHAP_LY):
        dump = card_for(traits).model_dump_json()
        assert "utterance_template" not in dump
        texts = b._shingles(json.loads(dump).__repr__())
        for node in TREE.nodes:
            assert not (b._shingles(node.utterance_template) - claim_words) & texts, node.id


def test_llm_words_are_kept_only_without_numbers_ids_promises_or_template_copies():
    copied = " ".join(TREE.node("N011").utterance_template.replace("{{C001}}", "").split()[:9])
    fake = FakeLLM({
        "radar": {"tinh_cach": "Khách nói nhanh, hay cắt lời khi bị vòng vo",
                  "diem_dau": "Sợ tổng tiền vượt 15 tỷ",
                  "meo_ung_xu": "Bên em cam kết giá tốt nhất khu vực"},
        "core_tactic": copied,
        "labels": {"C004": "Vay tối đa", "C001": "Giá [C001]"},
        "cards": {"E010": {"ghi_nhan": "Ghi nhận khách thấy đắt, đừng cãi ngay",
                           "hoi_ro": "Hỏi ngân sách 3 tỷ hay 5 tỷ",
                           "chot_lai": "Mời khách xem bảng chi phí chi tiết"}},
    })
    code = card_for(GIA)
    card = b.build_battlecard(TREE, persona(GIA), on=ON, client=fake)
    r = card.customer_radar
    assert card.generated_by == "llm"
    assert r.personality == "Khách nói nhanh, hay cắt lời khi bị vòng vo"
    assert r.pain_point == code.customer_radar.pain_point          # có chữ số
    assert r.tactic_tip == code.customer_radar.tactic_tip          # hứa vượt thẩm quyền
    assert r.core_tactic == code.customer_radar.core_tactic        # chép câu chuẩn của nút
    labels = {n.claim_id: n.label for n in card.must_remember_numbers}
    assert labels["C004"] == "Vay tối đa" and labels["C001"] == "Giá"  # mã claim trong nhãn bị loại
    steps = {p.step: p.text for p in card.objection_cheatsheet[0].key_points}
    assert steps["ghi_nhan"] == "Ghi nhận khách thấy đắt, đừng cãi ngay"
    assert steps["hoi_ro"] == "Hỏi khách đang so với mức giá hay ngân sách nào."
    assert steps["chot_lai"] == "Mời khách xem bảng chi phí chi tiết"
    assert any("Đã loại 5 ý" in w for w in card.warnings)
    # Số không bao giờ đổi theo lời model
    assert [n.model_dump() | {"label": ""} for n in card.must_remember_numbers] == \
        [n.model_dump() | {"label": ""} for n in code.must_remember_numbers]
    # Model không thấy câu chuẩn, cũng không thấy tên riêng của persona ma trận
    sent = fake.calls[0]["messages"][1]["content"]
    assert "Chị Hà" not in sent and not any(b._shingles(n.utterance_template) & b._shingles(sent) for n in TREE.nodes)


VALID = {"radar": {"tinh_cach": "Nói nhanh, ghét vòng vo", "diem_dau": "Sợ tổng tiền quá sức",
                   "meo_ung_xu": "Trả lời thẳng, có số ngay"}, "core_tactic": "Ghi nhận rồi đưa số ngay"}


def test_cache_key_is_objection_and_style_while_name_and_readiness_stay_per_persona():
    fake = FakeLLM(VALID)
    first = b.build_battlecard(TREE, persona(GIA, "p1", "Chị Hà"), on=ON, client=fake, cache_scope=("T1", "v1"))
    ready = {**GIA, "buying_intent": "Sẵn sàng chốt: đã có ngân sách"}
    second = b.build_battlecard(TREE, persona(ready, "p2", "Anh Minh"), on=ON, client=fake, cache_scope=("T1", "v1"))
    assert len(fake.calls) == 1
    assert (first.customer_radar.name, first.customer_radar.buy_readiness) == ("Chị Hà", 0.5)
    assert (second.customer_radar.name, second.customer_radar.buy_readiness) == ("Anh Minh", 0.85)
    second.customer_radar.personality = "đổi bản trả về"
    third = b.build_battlecard(TREE, persona(GIA), on=ON, client=fake, cache_scope=("T1", "v1"))
    assert third.customer_radar.personality == "Nói nhanh, ghét vòng vo"  # bản trong cache không bị sửa theo
    b.build_battlecard(TREE, persona(PHAP_LY), on=ON, client=fake, cache_scope=("T1", "v1"))
    b.build_battlecard(TREE, persona(GIA), on=date(2026, 10, 16), client=fake, cache_scope=("T1", "v1"))
    b.build_battlecard(TREE, persona(GIA), on=ON, client=fake, cache_scope=("T2", "v1"))
    assert len(fake.calls) == 4


def test_llm_failure_keeps_the_code_card_and_is_not_cached():
    fake = FakeLLM(RuntimeError("model down"))
    card = b.build_battlecard(TREE, persona(GIA), on=ON, client=fake)
    assert card.generated_by == "code" and card.must_remember_numbers and card.objection_cheatsheet
    assert any("Chưa viết lời bằng AI" in w for w in card.warnings)
    b.build_battlecard(TREE, persona(GIA), on=ON, client=fake)
    assert len(fake.calls) == 2
    assert b.build_battlecard(TREE, persona(GIA), on=ON, client=FakeLLM("không phải JSON")).generated_by == "code"


def test_persona_codes_from_matrix_labels_or_free_text_guesses():
    assert b.persona_codes(GIA) == ({"behavior_style": "nong_tinh", "buying_intent": "dang_so_sanh",
                                     "primary_objection": "gia"}, True)
    assert b.persona_codes({"primary_objection": "Giá vượt ngân sách",
                            "behavior_style": "Chậm rãi, hỏi lại nhiều lần"}) == (
        {"primary_objection": "gia", "behavior_style": "de_dat"}, False)
    assert b.persona_codes({"primary_objection": "Tỷ suất cho thuê thấp hơn lãi tiết kiệm"})[0] == {
        "primary_objection": "dong_tien"}
    assert b.persona_codes({"primary_objection": "Sợ chậm bàn giao, chưa thấy pháp lý"})[0] == {
        "primary_objection": "phap_ly"}
    assert b.persona_codes({"primary_objection": "Gia đình đông người"})[0] == {}
    unknown = b.PersonaBrief(id="p9", name="Khách lạ", traits={"primary_objection": "Hai người muốn hai thứ khác nhau"})
    assert b.persona_key(unknown).startswith("persona:p9:")
    card = b.build_battlecard(TREE, unknown, on=ON, use_llm=False)
    assert any("Chưa nhận ra mối quan tâm chính" in w for w in card.warnings)
    assert card.customer_radar.buy_readiness is None
