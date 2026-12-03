"""Công cụ dịch SalesLLM-10k sang tiếng Việt (eval/translate_selling_vi.py) — phần kiểm tra, không gọi API."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("translate_selling_vi", ROOT / "eval" / "translate_selling_vi.py")
tv = importlib.util.module_from_spec(spec)
sys.modules["translate_selling_vi"] = tv
spec.loader.exec_module(tv)

PERSON = ('basic_info\n{"age_group": "45-55", "gender": "male", "location": "Shanghai", "occupation": "teacher"}\n'
          "motivations\n想长期储蓄\n pain_points\n担心风险\n决策因素\n看重安全\ncommunication_preferences\n喜欢面对面\nlanguage\nchinese")


def test_person_parser_accepts_the_header_variants_found_in_the_source():
    sections = tv.parse_person(PERSON)
    assert list(sections) == ["basic_info", "motivations", "pain_points", "decision_factors", "communication_preferences",
                              "language"]
    assert sections["decision_factors"] == "看重安全" and tv.basic_info(sections)["gender"] == "male"
    assert tv.parse_person("loại hồ sơ khác\nkhông có mục nào") is None and tv.parse_person(None) is None


def test_truncated_basic_info_is_read_by_regex_instead_of_being_lost():
    sections = {"basic_info": '{"age_group": "35-44", "gender": "female", "location": "上海", "occupation": "senior manager，业余爱好者'}
    assert tv.basic_info(sections) == {"age_group": "35-44", "gender": "female", "location": "上海"}


@pytest.mark.parametrize(("age", "gender", "customer", "sale_calls_customer"), [
    ("25-35", "male", "tôi", "'anh'"), ("25-35", "female", "tôi", "'chị'"),
    ("55-64", "male", "'chú'", "'chú'"), ("55-64", "female", "'cô'", "'cô'"), ("65+", "male", "'bác'", "'bác'"),
])
def test_address_rule_follows_age_and_gender(age, gender, customer, sale_calls_customer):
    rule = tv.address_rule(age, gender)
    assert customer in rule and sale_calls_customer in rule


def test_window_check_catches_dropped_repeats_missing_keys_and_leftover_chinese():
    src = {"1": "关于24小时退款，24小时内全额退款。", "2": "您好呀，请问有什么可以帮您的吗？"}
    assert tv.check_window(src, {"messages": {"1": "Hoàn tiền trong 24h, 24 giờ là xong.", "2": "Chào anh, cần em giúp gì ạ?"}}) == []
    assert any("numbers missing" in e for e in tv.check_window(src, {"messages": {"1": "Hoàn tiền trong 24h.", "2": "Chào anh, cần giúp gì ạ?"}}))
    assert any("keys must be exactly" in e for e in tv.check_window(src, {"messages": {"1": "Hoàn tiền 24h, 24 giờ."}}))
    assert any("Chinese characters" in e for e in tv.check_window(src, {"messages": {"1": "24h 24 giờ 你好", "2": "Chào anh ạ, cần giúp gì ạ?"}}))
    assert tv.check_window(src, {"oops": 1}) == ["messages: expected an object keyed by message number"]


def test_numbers_ignore_separators_and_skip_checks_for_wan_yi_expansion():
    assert tv.check_window({"1": "利率是2.5%，存500,000元"}, {"messages": {"1": "Lãi suất là 2,5%, gửi 500.000 tệ ạ"}}) == []
    assert tv.check_window({"1": "存50万元"}, {"messages": {"1": "Gửi 500.000 tệ nhé các bạn"}}) == []  # 万 được khai triển


def test_customer_must_not_call_self_em_but_questions_to_the_salesperson_are_fine():
    src = {"1": "我刚看了条款。"}
    wrong = {"messages": {"1": "Em vừa xem lại điều khoản, chỉ thấy ghi là xử lý sớm nhất có thể."}}
    assert any("refers to self as 'em'" in e for e in tv.check_window(src, wrong, {"1": "user"}))
    assert tv.check_window(src, wrong, {"1": "assistant"}) == []  # sale tự xưng «em» là đúng
    for fine in ("Em xem lại giúp anh phần phí nhé, em ơi.", "Tôi vừa xem điều khoản, em giải thích giúp tôi."):
        assert tv.check_window(src, {"messages": {"1": fine}}, {"1": "user"}) == []


def _record(person=PERSON):
    return {"id": "abc_7", "difficulty": "hard", "buy_propensity": 0.2, "soft_user_made_decision_turn": 7,
            "user_persona": next(iter(tv.GLOSSARY["personas"])), "scenario": {"person_info": person},
            "product": {"product_info": "产品名称: 测试"}}


def test_english_templates_rebuild_slots_without_touching_braces_in_the_data():
    r = _record(person='basic_info\n{"age_group": "25-35"}')
    prompt = tv.fill(tv.TEMPLATES["user_en"], tv.english_slots(r))
    assert 'By around the 7th turn' in prompt and '{"age_group": "25-35"}' in prompt and "hash code (hidden): abc_7" in prompt
    assert "{N}" not in prompt and "{PERSON}" not in prompt


def test_vietnamese_templates_carry_every_slot_and_the_vietnamese_only_rule():
    slots = {"N": "7", "DIFF": "khó", "BUY": "0.2", "PERSONA": "Người mua", "PERSON": "<hồ sơ>", "ID": "abc_7", "PRODUCT": "<sản phẩm>"}
    user, sale = tv.fill(tv.TEMPLATES["user_vi"], slots), tv.fill(tv.TEMPLATES["sale_vi"], slots)
    assert "lượt thứ 7" in user and "Mức độ khó: khó" in user and "<hồ sơ>" in user and "abc_7" in user
    assert "<sản phẩm>" in sale and "abc_7" in sale
    for text in (user, sale):
        assert "Chỉ nói bằng tiếng Việt." in text and not tv.HAN.search(text)
        assert not any(f"{{{slot}}}" in text for slot in slots)  # không còn ô điền nào chưa được thay


def test_every_english_source_persona_has_a_vietnamese_rendering_in_the_glossary():
    personas = tv.GLOSSARY["personas"]
    assert len(personas) == 5 and all(not tv.HAN.search(v) and v for v in personas.values())
    assert set(tv.GLOSSARY["difficulty_vi"]) == {"easy", "medium", "hard", "very_hard", "adversarial"}


def test_glossary_json_is_well_formed_and_has_no_empty_entries():
    for domain, entries in tv.GLOSSARY.items():
        if domain.startswith("_"):
            continue
        assert entries and all(isinstance(k, str) and k and isinstance(v, str) and v for k, v in entries.items()), domain
    json.dumps(tv.GLOSSARY, ensure_ascii=False)


def test_quota_errors_are_fatal_other_errors_are_not():
    quota = RuntimeError("Error code: 429 - {'error': {'code': 'credit_balance_exhausted'}}")
    assert isinstance(tv.fatal_api_error(quota), tv.QuotaExhaustedError)
    assert tv.fatal_api_error(RuntimeError("Error code: 429 - rate limit reached, retry later")) is None
    assert tv.fatal_api_error(TimeoutError("timed out")) is None


def test_selected_cases_cover_every_difficulty_and_category_with_unique_products():
    selected = ROOT / "eval" / "datasets" / "selling_skill_vi" / "selected_100.json"
    data = json.loads(selected.read_text(encoding="utf-8"))
    assert len(data["ids"]) == len(set(data["ids"])) == 100
    stats = data["stats"]
    assert set(stats["difficulty"]) == {"easy", "medium", "hard", "very_hard", "adversarial"}
    assert set(stats["category"]) >= {"products", "bank_deposits", "insurance"} and stats["distinct_products"] == 100
