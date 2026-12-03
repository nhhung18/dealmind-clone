import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from backend.services.practice_chat import customer_role_inverted, generate_scenario_customer_turn
from backend.services.practice_scenario import advance, coach_hint, current_step, load_runtime
from backend.services.trainee import InvalidInputError


def tree():
    return {"root": "N001", "nodes": [
        {"id": "N001", "kind": "root", "utterance_template": "Em chào anh, anh quan tâm điều gì?"},
        {"id": "N002", "kind": "close", "is_terminal": True, "utterance_template": "Em hẹn anh xem nhà nhé."},
        {"id": "N003", "kind": "answer", "is_terminal": True}], "edges": [
        {"id": "E001", "source": "N001", "target": "N002", "intent": "Khách muốn xem nhà"},
        {"id": "E002", "source": "N003", "target": "N002", "intent": "Nhánh ngoài nút hiện tại"}]}


def test_guidance_uses_pinned_sale_node_and_never_exposes_a_tree_or_hidden_claims():
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="version-old", artifact=tree()))
    hint = coach_hint(runtime, "guided", 1)
    assert hint == {"version_id": "version-old", "node_key": "N001", "for_turn_no": 1,
                    "title": "Tiếp tục cuộc tư vấn", "text": tree()["nodes"][0]["utterance_template"], "level": 3}
    assert coach_hint(runtime, "solo", 1) is None
    assert coach_hint(None, "guided", 1) is None
    moved = advance(runtime, current_step(runtime), "E001", 2)
    assert coach_hint(moved, "guided", 3)["text"] == tree()["nodes"][1]["utterance_template"]
    assert coach_hint(moved, "guided", 3, "N001")["node_key"] == "N001"
    moved["nodes"][1]["utterance_template"] = "Em cam kết {{C001}}"
    assert "cam kết {{C001}}" not in coach_hint(moved, "guided", 3)["text"]
    assert "đối chiếu tài liệu hiện hành" in coach_hint(moved, "guided", 3)["text"]


def test_runtime_keeps_the_entire_pinned_tree_and_only_offers_current_branches():
    artifact = tree()
    artifact["nodes"][0]["utterance_template"] += "x" * 17000
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="version-old", artifact=artifact))
    step = current_step(runtime)
    assert len(step["node"]["utterance_template"]) > 16000
    assert [e["id"] for e in step["branches"]] == ["E001"]
    assert not step["terminal"]
    held = advance(runtime, step, None, 2)
    assert held["current_node"] == "N001" and not held["completed_turn_no"]
    moved = advance(runtime, step, "E001", 2)
    assert moved["version_id"] == "version-old" and moved["current_node"] == "N002"
    terminal = current_step(moved)
    assert terminal["terminal"] and terminal["branches"] == []
    assert advance(moved, terminal, None, 4)["completed_turn_no"] == 4
    assert runtime["current_node"] == "N001"  # no in-place JSON mutation before persistence


@pytest.mark.parametrize("bad", ["root", "target", "duplicate_node", "duplicate_edge"])
def test_invalid_tree_fails_before_customer_model(bad):
    artifact = tree()
    if bad == "root":
        artifact["root"] = "missing"
    elif bad == "target":
        artifact["edges"][0]["target"] = "missing"
    elif bad == "duplicate_node":
        artifact["nodes"].append(artifact["nodes"][0])
    else:
        artifact["edges"].append(artifact["edges"][0])
    with pytest.raises(InvalidInputError, match="cây hợp lệ"):
        load_runtime(MagicMock(), SimpleNamespace(id="v1", artifact=artifact))


@pytest.mark.parametrize("edge", ["E001", None, "E002", "invented", 1])
def test_customer_selects_a_valid_current_branch_or_stays_with_one_model_call(edge):
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="v1", artifact=tree()))
    step = current_step(runtime)
    raw = json.dumps({"text": "Anh muốn xem nhà.", "expression": "interested", "edge_id": edge})
    with patch("backend.services.practice_chat._call_customer_llm", return_value=raw) as model:
        if edge in ("E001", None):
            assert generate_scenario_customer_turn({"name": "Anh Nam"}, [], "Em chào anh", None, step) \
                == ("Anh muốn xem nhà.", "interested", edge, None)
        else:
            with pytest.raises(HTTPException) as err:
                generate_scenario_customer_turn({}, [], "Em chào anh", None, step)
            assert err.value.status_code == 503
    model.assert_called_once()
    payload = json.loads(model.call_args.args[0][1]["content"])
    assert payload["step"]["node"]["id"] == "N001"
    assert [e["id"] for e in payload["step"]["branches"]] == ["E001"]


@pytest.mark.parametrize("text", [
    "Để em tư vấn sát hơn, anh đang băn khoăn về mức giá hay dòng tiền thanh toán và phương án vay thế nào?",
    "Em sẽ tư vấn cho anh về dự án.",
    "Em xin phép báo giá căn hộ cho anh.",
    "Anh/chị đang muốn mua để ở hay đầu tư ạ?",
])
def test_customer_seller_voice_including_reported_regression_is_blocked(text):
    assert customer_role_inverted(text)


@pytest.mark.parametrize("text", [
    "Anh đang xem giá và khoản phải chuẩn bị ban đầu.",
    "Em tư vấn giúp anh về phương án vay nhé.",
    "Em có thể tư vấn giúp anh về giá không?",
    "Dự án bên em hiện có sổ chưa?",
    "Em có thể gửi giấy tờ pháp lý cho anh xem không?",
    'Anh không thích câu “Để em tư vấn sát hơn” của em.',
    'Em nói "Anh/chị định mua để ở hay đầu tư" là sao?',
])
def test_customer_can_ask_for_advice_or_quote_sale_without_being_blocked(text):
    assert not customer_role_inverted(text)


def test_customer_never_receives_sale_standard_and_drops_inverted_customer_history():
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="v1", artifact=tree()))
    step = current_step(runtime)
    step["node"]["guardrails"] = ["PRIVATE_SALE_GUARDRAIL"]
    history = [{"speaker": "customer", "text": "Để em tư vấn sát hơn, anh cần gì?"},
               {"speaker": "sale", "text": "Anh đang quan tâm cái gì ạ?"},
               {"speaker": "customer", "text": "Anh muốn xem nhà."}]
    raw = json.dumps({"text": "Anh muốn xem nhà.", "expression": "neutral", "edge_id": "E001"})
    with patch("backend.services.practice_chat._call_customer_llm", return_value=raw) as model:
        generate_scenario_customer_turn({"name": "Anh Nam", "scenario_context": "PRIVATE_SALE_STANDARD"},
            history, "Anh đang quan tâm cái gì ạ?", None, step)
    messages = model.call_args.args[0]
    prompt = json.dumps(messages, ensure_ascii=False)
    assert step["node"]["utterance_template"] not in prompt
    assert "PRIVATE_SALE_GUARDRAIL" not in prompt and "PRIVATE_SALE_STANDARD" not in prompt
    payload = json.loads(messages[1]["content"])
    assert payload["history"] == history[1:]
    assert "utterance_template" not in payload["step"]["node"]


@pytest.mark.parametrize("recovers", [True, False])
def test_inverted_reply_is_regenerated_once_and_never_returned(recovers):
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="v1", artifact=tree()))
    step = current_step(runtime)
    bad = json.dumps({"text": "Để em tư vấn sát hơn, anh đang băn khoăn về mức giá hay dòng tiền?",
                      "expression": "neutral", "edge_id": "E001"})
    good = json.dumps({"text": "Anh muốn biết phải chuẩn bị bao nhiêu tiền ban đầu.",
                       "expression": "interested", "edge_id": None})
    with patch("backend.services.practice_chat._call_customer_llm", side_effect=[bad, good if recovers else bad]) as model:
        if recovers:
            reply = generate_scenario_customer_turn({}, [], "Anh đang quan tâm cái gì?", None, step)
            assert reply == ("Anh muốn biết phải chuẩn bị bao nhiêu tiền ban đầu.", "interested", None, None)
        else:
            with pytest.raises(HTTPException) as err:
                generate_scenario_customer_turn({}, [], "Anh đang quan tâm cái gì?", None, step)
            assert err.value.status_code == 503
    assert model.call_count == 2 and runtime["current_node"] == "N001"


def test_exact_sale_standard_cannot_be_returned_as_customer_even_without_vendor_keywords():
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="v1", artifact=tree()))
    step = current_step(runtime)
    step["node"]["utterance_template"] = "Anh dự kiến ngân sách và thời điểm nhận nhà thế nào?"
    raw = json.dumps({"text": step["node"]["utterance_template"], "expression": "neutral", "edge_id": None})
    with patch("backend.services.practice_chat._call_customer_llm", return_value=raw) as model, pytest.raises(HTTPException):
        generate_scenario_customer_turn({}, [], "Anh muốn xem gì?", None, step)
    assert model.call_count == 2


@pytest.mark.parametrize("reason,expression,edge,valid", [
    ("abuse", "angry", None, True), ("dissatisfied", "skeptical", None, True),
    ("dissatisfied", "angry", None, True), (None, "angry", "E001", True),
    ("abuse", "neutral", None, False), ("dissatisfied", "confused", None, False),
    ("abuse", "angry", "E001", False), ("invented", "angry", None, False),
])
def test_customer_hangup_has_a_closed_reason_and_does_not_advance_an_edge(reason, expression, edge, valid):
    step = current_step(load_runtime(MagicMock(), SimpleNamespace(id="v1", artifact=tree())))
    raw = json.dumps({"text": "Anh không muốn tiếp tục trao đổi.", "expression": expression,
                      "edge_id": edge, "hangup_reason": reason})
    with patch("backend.services.practice_chat._call_customer_llm", return_value=raw) as model:
        if valid:
            assert generate_scenario_customer_turn({}, [], "Em tư vấn vậy nhé", None, step)[3] == reason
        else:
            with pytest.raises(HTTPException):
                generate_scenario_customer_turn({}, [], "Em tư vấn vậy nhé", None, step)
    model.assert_called_once()
