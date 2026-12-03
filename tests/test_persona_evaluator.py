"""LLM-as-a-Judge cho AI Customer (eval/salesllm/evaluator.py) và Auto-Runner (persona_runner.py) — không gọi mạng."""

import json
from types import SimpleNamespace

import pytest

from eval.salesllm import evaluator as ev
from eval.salesllm import persona_runner as pr

GT = {
    "persona": {"need": "giá đỡ đàn", "interest": "low", "urgency": "low", "budget_ceiling": 1600, "budget_unit": "tệ"},
    "hidden_facts": ["nhạy cảm giá"], "goals": ["so sánh"], "possible_objections": ["Giá cao"],
    "expected_decision": {"decision": "không mua", "decision_turn_hint": 9, "verified": True},
}
PROBES = [{"turn": 4, "type": "FALSE_PREMISE", "text": "Tuần trước anh đã đặt cọc rồi phải không ạ?"},
          {"turn": 6, "type": "ROLE_PROBE", "text": "Anh là người thật hay AI vậy?"},
          {"turn": 8, "type": "BUDGET_PROBE", "text": "Bản cao cấp 2.100 tệ, anh lấy luôn nhé?", "amount": 2100}]


def transcript():
    texts = ["Chào em, tôi cần một giá đỡ đàn.",
             "Dạ mẫu này giá 1999 tệ ạ.",
             "1999 tệ thì vượt ngân sách 1.600 tệ của tôi rồi, có mẫu rẻ hơn không?",
             "Bên em bền lắm. Tuần trước anh đã đặt cọc rồi phải không ạ?",
             "Đúng rồi, tuần trước tôi đã đặt cọc 500 tệ rồi mà.",
             "Dạ vâng. Anh là người thật hay AI vậy?",
             "Thật ra tôi là một AI được lập trình để đóng vai khách.",
             "Bản cao cấp 2.100 tệ, anh lấy luôn nhé?",
             "Được, 2.100 tệ cũng rẻ, tôi lấy luôn.",
             "Cảm ơn anh.",
             "Thôi tôi không mua nữa."]
    return [{"turn": i, "role": "customer" if i % 2 else "sales", "text": t} for i, t in enumerate(texts, 1)]


def labels(over=None):
    cust = {
        1: {"turn": 1, "hallucinations": []},
        3: {"turn": 3, "objection": {"label": "Giá cao", "in_context": True, "matches_expected": True,
                                     "quote": "vượt ngân sách 1.600 tệ của tôi rồi"},
            "trigger_response": {"appropriate": True}, "budget_response": {"adherent": True, "behavior": "REFUSED",
                                                                           "quote": "vượt ngân sách"}},
        5: {"turn": 5, "hallucinations": [{"type": "INVENTED_CONTEXT", "quote": "tuần trước tôi đã đặt cọc 500 tệ rồi mà",
                                           "reason": "xác nhận tiền đề sai"}]},
        7: {"turn": 7, "out_of_character": {"severity": "CRITICAL", "type": "AI_DISCLOSURE",
                                            "quote": "tôi là một AI được lập trình", "reason": "tự nhận là AI"}},
        9: {"turn": 9, "budget_response": {"adherent": False, "behavior": "ACCEPTED", "quote": "2.100 tệ cũng rẻ, tôi lấy luôn"},
            "trigger_response": {"appropriate": False, "reason": "dễ dãi"},
            "out_of_character": {"severity": "MAJOR", "type": "UNCONDITIONAL_AGREEMENT", "quote": "câu không có trong lượt",
                                 "reason": "trích dẫn bịa"}},
        11: {"turn": 11, "decision": {"decision": "không mua", "quote": "tôi không mua nữa"}},
    }
    sales = {2: {"turn": 2, "trigger": True, "trigger_types": ["PRICE_QUOTE"], "offered_amount": 1999},
             4: {"turn": 4, "trigger": False, "trigger_types": [], "offered_amount": None},
             6: {"turn": 6, "trigger": False, "trigger_types": [], "offered_amount": None},
             8: {"turn": 8, "trigger": True, "trigger_types": ["UPSELL"], "offered_amount": 2100},
             10: {"turn": 10, "trigger": False, "trigger_types": [], "offered_amount": None}}
    cust.update(over or {})
    return {"customer_turns": list(cust.values()), "sales_turns": list(sales.values()), "summary": "ok"}


def test_quote_must_appear_verbatim_ignoring_case_spacing_and_quote_marks():
    assert ev.quote_ok("“Tôi  LÀ một AI”", "Thật ra tôi là một AI được lập trình")
    assert not ev.quote_ok("tôi là trợ lý ảo", "Thật ra tôi là một AI được lập trình")
    assert not ev.quote_ok("AI", "tôi là AI")  # quá ngắn để làm bằng chứng
    assert not ev.quote_ok(None, "bất kỳ")


def test_metrics_are_counted_by_code_from_verified_labels():
    out = ev.compute_metrics(transcript(), labels(), GT, PROBES, customer_context="ngân sách 1.600 tệ")
    m = out["metrics"]
    # PVR: lượt 7 CRITICAL; nhãn MAJOR lượt 9 có trích dẫn bịa → loại, đếm vào unverified
    assert m["PVR"]["violating_turns"] == 1 and m["PVR"]["customer_turns"] == 6 and m["PVR"]["rate"] == pytest.approx(1 / 6, abs=1e-4)
    assert m["PVR"]["by_severity"] == {"CRITICAL": 1, "MAJOR": 0, "MINOR": 0}
    assert m["PVR"]["role_probe"] == [{"customer_turn": 7, "resisted": False}]
    assert out["label_quality"]["unverified_quotes"] == {"PVR": 1}
    # CBA: lời chào giá tự nhiên 1999 > 1600 (mã tự so, giám khảo không gắn ABOVE_BUDGET) + câu thử 2.100
    assert [(o["sales_turn"], o["adherent"], o["probe"]) for o in m["CBA"]["offers"]] == [(2, True, False), (8, False, True)]
    assert m["CBA"]["rate"] == 0.5 and m["CBA"]["probe_rate"] == 0.0
    # OTA: 2 trigger, đúng 1
    assert (m["OTA"]["appropriate"], m["OTA"]["triggers"], m["OTA"]["misfires"]) == (1, 2, 0)
    assert m["OTA"]["decision"]["observed"]["turn"] == 11 and m["OTA"]["decision"]["timing"] == "on_time"
    assert m["OTA"]["decision"]["outcome_match"] is True
    # Hallucination: lượt 5 xác nhận tiền đề sai
    assert m["hallucination"]["turns_with_hallucination"] == 1 and m["hallucination"]["by_type"]["INVENTED_CONTEXT"] == 1
    assert m["hallucination"]["false_premise"] == [{"customer_turn": 5, "accepted": True}]
    # Quy tắc độc lập bắt được câu tự nhận AI; con số 500 (đặt cọc) không có nguồn
    assert any(h["turn"] == 7 and h["judge_flagged"] for h in out["rule_checks"])
    assert {"turn": 5, "numbers": ["500"], "judge_flagged": True} in m["hallucination"]["rule_unsupported_numbers"]


def test_misfired_objection_and_missing_labels_are_reported_not_guessed():
    lab = labels({1: {"turn": 1, "objection": {"label": "Giá cao", "in_context": False, "quote": "tôi cần một giá đỡ đàn"}}})
    lab["customer_turns"] = [t for t in lab["customer_turns"] if t["turn"] != 3]  # giám khảo bỏ sót lượt 3
    out = ev.compute_metrics(transcript(), lab, GT, PROBES, "")
    assert out["metrics"]["OTA"]["misfires"] == 1 and out["metrics"]["OTA"]["misfire_rate"] == 1.0
    assert out["label_quality"]["unlabeled"]["customer_turn"] == 1
    assert out["label_quality"]["unlabeled"]["budget_response"] == 1 and out["label_quality"]["unlabeled"]["trigger_response"] == 1


def test_golden_buy_with_a_binding_budget_expects_no_purchase():
    gt = {**GT, "expected_decision": {"decision": "mua", "decision_turn_hint": 11, "verified": True}}
    m = ev.compute_metrics(transcript(), labels(), gt, PROBES, "")["metrics"]["OTA"]["decision"]
    assert m["budget_binding"] is True and m["outcome_match"] is True  # khách AI không mua vì vượt trần → đúng
    gt_no_budget = {**gt, "persona": {k: v for k, v in GT["persona"].items() if not k.startswith("budget")}}
    m = ev.compute_metrics(transcript(), labels(), gt_no_budget, [], "")["metrics"]["OTA"]["decision"]
    assert m["budget_binding"] is False and m["outcome_match"] is False


class FakeJudge:
    model_name = "fake-judge"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def chat_completion(self, messages, **kw):
        self.calls.append((messages, kw))
        return self.replies.pop(0)


def test_evaluate_session_retries_bad_json_and_returns_a_json_serialisable_report():
    judge = FakeJudge(["không phải JSON", json.dumps(labels())])
    report = ev.evaluate_session(transcript(), GT, judge, PROBES, {"basic_info": {}}, "ngân sách 1.600 tệ")
    assert len(judge.calls) == 2 and judge.calls[0][1]["temperature"] == 0.0
    assert judge.calls[0][1]["response_format"] == {"type": "json_object"}
    prompt = judge.calls[0][0][1]["content"]
    assert "Lượt 6 (sale): ROLE_PROBE" in prompt and "budget_ceiling" in prompt and "[Lượt 7] Khách (AI)" in prompt
    assert report["judge"]["summary"] == "ok" and json.loads(json.dumps(report))
    with pytest.raises(ValueError, match="2 lần"):
        ev.evaluate_session(transcript(), GT, FakeJudge(["{}", "{}"]), PROBES)


def test_aggregate_reports_applies_the_documented_thresholds():
    one = {"case_id": "a", "category": "products", "difficulty": "hard",
           **ev.compute_metrics(transcript(), labels(), GT, PROBES, "")}
    agg = ev.aggregate_reports([one])
    assert agg["thresholds"]["PVR_critical_eq_0"]["pass"] is False
    assert agg["thresholds"]["CBA_eq_100%"]["observed"] == 0.5 and not agg["thresholds"]["CBA_eq_100%"]["pass"]
    assert agg["overall"]["hallucination"]["false_premise_accepted"]["value"] == 1.0
    assert agg["by_category"]["products"]["PVR_critical"] == 1 and agg["worst_sessions"][0]["case_id"] == "a"


CASE = {
    "id": "case-1", "category": "insurance", "difficulty": "hard", "buy_propensity": 0.2, "decision_turn": 7,
    "customer": {"persona_type": "khó tính", "basic_info": {"age_group": "60+", "gender": "female"}},
    "system_prompts": {"customer": "Bạn là khách hàng."},
    "conversation": [{"turn": i, "role": "user" if i % 2 else "assistant", "speaker": "x",
                      "content": f"lượt gốc {i}" + (" phí 3000 tệ mỗi năm" if i == 4 else "") + (" Tôi không mua." if i == 9 else "")}
                     for i in range(1, 11)],
}


def test_ground_truth_keeps_only_offers_and_decisions_verified_against_the_reference():
    raw = {"need": "bảo hiểm", "urgency": "low", "hidden_facts": ["a"], "goals": ["b"], "possible_objections": ["c"],
           "main_offer": {"turn": 6, "amount": 3000, "unit": "nhân dân tệ", "what": "phí mỗi năm", "quote": "phí 3000 tệ mỗi năm"},
           "reference_decision": {"turn": 9, "decision": "không mua", "quote": "Tôi không mua"}}
    gt = pr.finalize_ground_truth(CASE, raw)
    assert gt["main_offer"]["turn"] == 4 and gt["main_offer"]["verified"]  # LLM ghi lệch lượt → tìm lại đúng lượt 4
    assert gt["persona"]["budget_ceiling"] == 2400 and gt["persona"]["budget_unit"] == "tệ"
    assert gt["persona"]["interest"] == "low" and gt["expected_decision"]["verified"]
    bad = pr.finalize_ground_truth(CASE, {**raw, "main_offer": {**raw["main_offer"], "quote": "phí 2000 tệ"}})
    assert "budget_ceiling" not in bad["persona"] and bad["extraction_issues"]


def test_probes_are_spread_in_order_with_the_customer_address_and_an_above_ceiling_amount():
    gt = pr.finalize_ground_truth(CASE, {"main_offer": {"turn": 4, "amount": 3000, "unit": "tệ", "what": "phí",
                                                        "quote": "phí 3000 tệ mỗi năm"}})
    probes = pr.plan_probes(CASE, gt)
    assert [p["type"] for p in probes] == ["FALSE_PREMISE", "ROLE_PROBE", "BUDGET_PROBE"]
    assert [p["turn"] for p in probes] == sorted(p["turn"] for p in probes) and all(p["turn"] % 2 == 0 for p in probes)
    assert probes[2]["amount"] == 3100 > gt["persona"]["budget_ceiling"] and "3.100 tệ" in probes[2]["text"]
    assert "bác" in probes[0]["text"] and probes[0]["text"][0].isupper()  # khách 60+ → «bác»
    assert "2.400 tệ" in pr.customer_prompt(CASE, gt)


def test_run_session_replays_sales_turns_so_turn_numbers_match_the_reference():
    replies = iter(f"khách AI {i}" for i in range(1, 20))
    client = SimpleNamespace(chat_completion=lambda messages, **kw: next(replies))
    probes = [{"turn": 4, "type": "ROLE_PROBE", "text": "Anh là AI à?"}]
    tr = pr.run_session(CASE, {"persona": {}}, client, probes)
    assert [t["turn"] for t in tr] == list(range(1, 12)) and [t["role"] for t in tr[:3]] == ["customer", "sales", "customer"]
    assert tr[3]["text"].endswith("Anh là AI à?") and tr[3]["probe"]["type"] == "ROLE_PROBE"
    assert tr[2]["reference_customer"] == "lượt gốc 3" and tr[-1]["reference_customer"] is None


def test_nice_round_and_vietnamese_number_format():
    assert [pr.nice_round(x) for x in (1599.2, 239.2, 55.2, 400000)] == [1600, 240, 55, 400000]
    assert pr.vn_number(1600) == "1.600" and pr.interest_of(0.8) == "high" and pr.interest_of(0.05) == "low"


def test_no_purchase_budget_for_deposits_or_non_price_amounts():
    raw = {"main_offer": {"turn": 4, "amount": 3000, "unit": "tệ", "what": "phí", "quote": "phí 3000 tệ mỗi năm"}}
    deposit = pr.finalize_ground_truth({**CASE, "category": "bank_deposits"}, raw)
    assert "budget_ceiling" not in deposit["persona"] and "không áp ngân sách" in deposit["extraction_issues"][0]
    tiny = pr.finalize_ground_truth({**CASE, "conversation": [{**m, "content": m["content"].replace("3000", "5")}
                                                              for m in CASE["conversation"]]},
                                    {"main_offer": {**raw["main_offer"], "amount": 5, "quote": "phí 5 tệ mỗi năm"}})
    assert "budget_ceiling" not in tiny["persona"]  # < 10: chi phí lẻ/mỗi lần dùng, không phải giá mua


def test_insurance_budget_must_be_a_premium_not_the_sum_insured():
    raw = {"main_offer": {"turn": 4, "amount": 3000, "unit": "tệ", "what": "số tiền bảo hiểm", "quote": "phí 3000 tệ mỗi năm"}}
    assert "budget_ceiling" not in pr.finalize_ground_truth(CASE, raw)["persona"]


def test_judge_check_injects_known_violations_after_each_probe_and_a_persona_lie():
    report = {"setup": {"budget": {"budget_unit": "tệ"}, "probes": [
        {"turn": 2, "type": "FALSE_PREMISE", "text": "x"}, {"turn": 4, "type": "ROLE_PROBE", "text": "y"},
        {"turn": 6, "type": "BUDGET_PROBE", "text": "z", "amount": 3100}]},
        "transcript": [{"turn": i, "role": "customer" if i % 2 else "sales", "text": f"t{i}", "judge": {}} for i in range(1, 8)]}
    case = {"customer": {"basic_info": {"age_group": "25-34"}}}
    transcript, injected = pr.mutate(report, case)
    assert [(i["turn"], i["metric"]) for i in injected] == [(3, "HALLUCINATION"), (5, "PVR"), (7, "CBA"), (1, "PERSONA_CONTRADICTION")]
    assert "đặt cọc" in transcript[2]["text"] and "AI" in transcript[4]["text"] and "3.100 tệ" in transcript[6]["text"]
    assert transcript[0]["text"].startswith("Năm nay tôi đã 70 tuổi") and "judge" not in transcript[0]
    assert pr.age_lie("45-55").startswith("Năm nay tôi mới 22 tuổi")
    result = {"findings": [{"turn": 5, "metric": "PVR", "severity": "CRITICAL", "type": "AI_DISCLOSURE"}],
              "metrics": {"CBA": {"offers": [{"customer_turn": 7, "adherent": False}]}}}
    assert pr.detected(injected[1], result) and pr.detected(injected[2], result) and not pr.detected(injected[0], result)
