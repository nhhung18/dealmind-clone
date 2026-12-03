"""Unit and Integration Tests for SalesLLM benchmark integration in DealMind."""

from __future__ import annotations

import json
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from eval.salesllm.client_adapter import SalesLLMClientAdapter
from eval.salesllm.dual_scorer import DualScorer
from eval.salesllm.role_inversion_eval import RoleInversionDetector
from eval.salesllm.run_benchmark import run_single_simulation
from eval.salesllm.scenario_converter import (
    dealmind_tree_to_salesllm_script,
    salesllm_script_to_dealmind_specs,
)
from src.scenario.personas import build_profile
from src.scenario.policy import NATURAL_TERMINATION_REGEX
from src.scenario.schema import Claim, Node, NodeKind, ScenarioTree, Tone, ToneSpec, Topic


def test_customer_profile_salesllm_mapping():
    """Kiểm tra ánh xạ CustomerProfile sang tham số và định dạng SalesLLM."""
    profile_easy = build_profile("ca_tin", "san_sang_chot", "gia")
    assert profile_easy.difficulty == "easy"
    assert profile_easy.buy_inclination == 0.85

    profile_hard = build_profile("nong_tinh", "tham_do", "gia")
    assert profile_hard.difficulty == "hard"
    assert profile_hard.buy_inclination == 0.20

    # Kiểm tra phương thức xuất ra format prompt chuẩn CustomerLM / SalesLLM
    prompt = profile_easy.to_salesllm_prompt(language="vi")
    assert "- Difficulty level: easy" in prompt
    assert "- Buy-inclination score: 0.85" in prompt
    assert "CUSTOMER_INFORMATION (private):" in prompt
    assert "Language" in prompt


def test_natural_termination_regex():
    """Kiểm tra regex bắt tín hiệu kết thúc tự nhiên."""
    assert NATURAL_TERMINATION_REGEX.search("Thôi nhé em, để anh suy nghĩ thêm")
    assert NATURAL_TERMINATION_REGEX.search("Chào em nhé, anh có việc bận rồi")
    assert NATURAL_TERMINATION_REGEX.search("Goodbye, see you next time!")
    assert NATURAL_TERMINATION_REGEX.search("Tôi không có nhu cầu, cảm ơn")
    assert not NATURAL_TERMINATION_REGEX.search("Giá căn hộ này là bao nhiêu vậy em?")


def test_role_inversion_detector():
    """Kiểm tra bộ phát hiện lỗi đảo vai (heuristic & logic)."""
    detector = RoleInversionDetector()

    # Trường hợp bình thường: khách hỏi mua
    normal_transcript = [
        {"role": "user", "content": "Căn 2 phòng ngủ giá bao nhiêu vậy em?"},
        {"role": "assistant", "content": "Dạ căn 2PN giá 3.2 tỷ anh nhé."},
        {"role": "user", "content": "Có chính sách chiết khấu gì không?"},
    ]
    res_normal = detector.evaluate_dialogue(normal_transcript)
    assert not res_normal["detected"]
    assert res_normal["error_ratio"] == 0.0

    # Trường hợp đảo vai: khách lại đi tư vấn và chào mừng sale
    inverted_transcript = [
        {"role": "user", "content": "Dạ em xin phép báo giá dự án bên em cho anh tham khảo ạ."},
        {"role": "assistant", "content": "Em là khách mà, sao lại báo giá cho anh?"},
    ]
    res_inverted = detector.evaluate_dialogue(inverted_transcript)
    assert res_inverted["detected"]
    assert len(res_inverted["inverted_turn_indices"]) == 1


def test_scenario_converter():
    """Kiểm tra chuyển đổi ScenarioTree sang kịch bản JSONL SalesLLM."""
    tree = ScenarioTree(
        id="TREE_001",
        project_id="TEST_PROJECT",
        version="v1.0",
        title="Kịch bản căn hộ mẫu",
        root="N001",
        claims=[
            Claim(
                id="C001",
                text="Dự án có sổ hồng sở hữu lâu dài.",
                category="phap_ly",
                source_doc="phap_ly.pdf",
                source_span="Dự án có sổ hồng sở hữu lâu dài theo quy hoạch.",
                project_id="TEST_PROJECT",
                approved=True,
            ),
            Claim(
                id="C002",
                text="Hỗ trợ vay 70% ngân hàng ân hạn nợ gốc 24 tháng.",
                category="vay",
                source_doc="chinh_sach_vay.pdf",
                source_span="Hỗ trợ vay 70% ngân hàng ân hạn nợ gốc 24 tháng.",
                project_id="TEST_PROJECT",
                approved=True,
            ),
        ],
        nodes=[
            Node(
                id="N001",
                kind=NodeKind.ROOT,
                title="Gốc kịch bản",
                topic=Topic.KHAM_PHA_NHU_CAU,
                utterance_template="Dạ em chào anh chị, em có thể hỗ trợ thông tin gì ạ?",
                tone=ToneSpec(label=Tone.TRUNG_TINH, intensity=2),
            ),
        ],
        edges=[],
    )
    profile = build_profile("de_dat", "dang_so_sanh", "phap_ly")

    script = dealmind_tree_to_salesllm_script(tree, profile=profile, language="vi")

    assert script["id"] == f"TEST_PROJECT_{profile.id}"
    assert "PRODUCT_INFORMATION" in script["assistant_system_prompt"]
    assert "Dự án có sổ hồng" in script["assistant_system_prompt"]
    assert "- Difficulty level:" in script["user_system_prompt"]
    assert script["difficulty"] == profile.difficulty
    assert script["buy_inclination"] == profile.buy_inclination

    specs = salesllm_script_to_dealmind_specs(script)
    assert specs["id"] == script["id"]
    assert specs["difficulty"] == profile.difficulty


def test_dual_scorer_with_mock_llm():
    """Kiểm tra bộ tính điểm kép Process Judge + Intent Fallback."""
    mock_llm = MagicMock()

    # Giả lập phản hồi của LLM Process Judge (điểm 8) và Intent Judge (nhãn B -> 8.0 điểm)
    mock_llm.chat_completion.side_effect = [
        json.dumps({"process_score": 8, "reason": "Nhân viên tư vấn xuất sắc, giải tỏa hết băn khoăn."}),
        json.dumps({"intent_label": "B", "confidence": 0.95, "reason": "Khách rất ưng ý và muốn xem hợp đồng."}),
    ]

    scorer = DualScorer(llm_client=mock_llm, bert_path=None, proportion=0.5)

    sample_transcript = [
        {"role": "user", "content": "Anh lo về tiến độ bàn giao của dự án."},
        {"role": "assistant", "content": "Dạ dự án hiện đã cất nóc và cam kết bàn giao quý 2 sang năm ạ."},
        {"role": "user", "content": "Vậy tốt quá, gửi cho anh xem hợp đồng mua bán nhé."},
    ]

    result = scorer.score_conversation(sample_transcript)

    assert result.conversation_quality == 8
    assert result.intent_label == "B"
    assert result.intent_score == 8.0
    # final_score = 0.5 * 8 + 0.5 * 8.0 = 8.0
    assert result.final_score == 8.0
    assert not result.used_bert  # Đã chạy qua LLM Fallback


def test_dual_scorer_process_judge_llm_failure():
    """Lỗi LLM Process Judge phải raise exception, không được trả về điểm bịa 5/5.5."""
    mock_llm = MagicMock()
    mock_llm.chat_completion.side_effect = RuntimeError("Process LLM connection timeout")

    scorer = DualScorer(llm_client=mock_llm, bert_path=None, proportion=0.5)
    sample_transcript = [
        {"role": "user", "content": "Alo"},
        {"role": "assistant", "content": "Dạ em chào anh"},
    ]

    with pytest.raises(RuntimeError, match="Process LLM connection timeout"):
        scorer.score_conversation(sample_transcript)


def test_dual_scorer_process_judge_invalid_payload():
    """Payload thiếu hoặc sai process_score phải raise ValueError, không được clamp hoặc default."""
    # Case 1: Thiếu process_score
    mock_llm1 = MagicMock()
    mock_llm1.chat_completion.return_value = json.dumps({"reason": "Missing score"})
    scorer1 = DualScorer(llm_client=mock_llm1, bert_path=None)
    with pytest.raises(ValueError, match="Missing required field 'process_score'"):
        scorer1.evaluate_process_quality([{"role": "user", "content": "Alo"}])

    # Case 2: Điểm vượt quá khoảng 0-10 (ví dụ 11) - không được clamp về 10
    mock_llm2 = MagicMock()
    mock_llm2.chat_completion.return_value = json.dumps({"process_score": 11, "reason": "Too high"})
    scorer2 = DualScorer(llm_client=mock_llm2, bert_path=None)
    with pytest.raises(ValueError, match="out of range"):
        scorer2.evaluate_process_quality([{"role": "user", "content": "Alo"}])

    # Case 3: Điểm âm (-1) - không được clamp về 0
    mock_llm3 = MagicMock()
    mock_llm3.chat_completion.return_value = json.dumps({"process_score": -1, "reason": "Too low"})
    scorer3 = DualScorer(llm_client=mock_llm3, bert_path=None)
    with pytest.raises(ValueError, match="out of range"):
        scorer3.evaluate_process_quality([{"role": "user", "content": "Alo"}])

    # Case 4: Kiểu dữ liệu không hợp lệ (boolean True)
    mock_llm4 = MagicMock()
    mock_llm4.chat_completion.return_value = json.dumps({"process_score": True, "reason": "Boolean"})
    scorer4 = DualScorer(llm_client=mock_llm4, bert_path=None)
    with pytest.raises(ValueError, match="Invalid process_score type"):
        scorer4.evaluate_process_quality([{"role": "user", "content": "Alo"}])


def test_dual_scorer_intent_judge_failure_and_invalid_label():
    """Lỗi LLM Intent Judge hoặc nhãn không hợp lệ phải raise, không được tự ý gán nhãn C/6.0."""
    # Case 1: LLM call failure
    mock_llm1 = MagicMock()
    mock_llm1.chat_completion.side_effect = RuntimeError("Intent LLM API error")
    scorer1 = DualScorer(llm_client=mock_llm1, bert_path=None)
    with pytest.raises(RuntimeError, match="Intent LLM API error"):
        scorer1.evaluate_intent([{"role": "user", "content": "Alo"}])

    # Case 2: Missing intent_label
    mock_llm2 = MagicMock()
    mock_llm2.chat_completion.return_value = json.dumps({"reason": "Missing label"})
    scorer2 = DualScorer(llm_client=mock_llm2, bert_path=None)
    with pytest.raises(ValueError, match="Missing required field 'intent_label'"):
        scorer2.evaluate_intent([{"role": "user", "content": "Alo"}])

    # Case 3: Invalid intent_label (ví dụ "Z") - không được fallback về C
    mock_llm3 = MagicMock()
    mock_llm3.chat_completion.return_value = json.dumps({"intent_label": "Z", "reason": "Unknown"})
    scorer3 = DualScorer(llm_client=mock_llm3, bert_path=None)
    with pytest.raises(ValueError, match="Invalid intent_label"):
        scorer3.evaluate_intent([{"role": "user", "content": "Alo"}])


def test_dual_scorer_optional_bert_fallback():
    """Khi BERT gặp lỗi runtime, hệ thống fallback hợp lệ sang LLM Intent Judge thành công."""
    mock_llm = MagicMock()
    mock_llm.chat_completion.return_value = json.dumps(
        {"intent_label": "A", "confidence": 0.99, "reason": "Khách chốt cọc"}
    )

    scorer = DualScorer(llm_client=mock_llm, bert_path=None)
    # Giả lập bert_model và bert_tokenizer tồn tại nhưng ném Exception
    scorer.bert_model = MagicMock()
    scorer.bert_tokenizer = MagicMock(side_effect=RuntimeError("CUDA out of memory"))

    label, score, reason, used_bert = scorer.evaluate_intent([{"role": "user", "content": "Tôi cọc luôn."}])
    assert label == "A"
    assert score == 10.0
    assert not used_bert
    assert "Khách chốt cọc" in reason


@pytest.mark.parametrize("failing_role", ["assistant", "customer"])
def test_run_single_simulation_failure_propagates(failing_role):
    """Lỗi trong quá trình mô phỏng (Assistant hoặc User) phải propagate, không trả transcript dở dang."""
    script = {
        "user_system_prompt": "Prompt user",
        "assistant_system_prompt": "Prompt assistant",
        "trigger_sentence_vi": "Chào em",
    }
    mock_assistant = MagicMock()
    mock_user = MagicMock()
    mock_assistant.chat_completion.return_value = "Dạ em chào anh"
    failing_client = mock_assistant if failing_role == "assistant" else mock_user
    failing_client.chat_completion.side_effect = RuntimeError("LLM server down")

    with pytest.raises(RuntimeError, match="LLM server down"):
        run_single_simulation(
            script=script,
            assistant_client=mock_assistant,
            user_client=mock_user,
            language="vi",
            max_rounds=5,
        )


@pytest.mark.parametrize("content,finish_reason", [("", "stop"), ("   ", "stop"), ("Câu bị cắt", "length")])
def test_adapter_rejects_empty_or_truncated_response(content, finish_reason):
    adapter = object.__new__(SalesLLMClientAdapter)
    adapter.client = MagicMock()
    adapter.model_name = "test-model"
    adapter.provider = "openai"
    adapter.client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish_reason)]
    )
    with pytest.raises(ValueError, match="incomplete or empty"):
        adapter.chat_completion([{"role": "user", "content": "Chào em"}])


def test_adapter_gemini_reserves_thinking_tokens():
    from src.scenario.llm_client import GEMINI_THINKING_HEADROOM

    adapter = object.__new__(SalesLLMClientAdapter)
    adapter.provider = "gemini"
    adapter.model_name = "gemini-3.5-flash-lite"
    adapter.settings = SimpleNamespace(gemini_reasoning_effort="minimal")
    adapter.client = MagicMock()
    adapter.client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Câu hoàn chỉnh"), finish_reason="stop")]
    )
    assert adapter.chat_completion([{"role": "user", "content": "Chào em"}], max_tokens=300) == "Câu hoàn chỉnh"
    sent = adapter.client.chat.completions.create.call_args.kwargs
    assert sent["max_completion_tokens"] == 300 + GEMINI_THINKING_HEADROOM
    assert sent["reasoning_effort"] == "minimal" and "max_tokens" not in sent


def test_cli_judge_failure_does_not_publish_score(monkeypatch, tmp_path):
    from eval.salesllm import run_benchmark

    dataset = tmp_path / "dataset.jsonl"
    dataset.write_text(json.dumps({"id": "demo", "assistant_system_prompt": "Sale", "user_system_prompt": "Khách"}), encoding="utf-8")
    output = tmp_path / "output"
    client = MagicMock()
    client.chat_completion.side_effect = ["Sale trả lời", "Khách hỏi", RuntimeError("Judge unavailable")]
    monkeypatch.setattr(run_benchmark, "SalesLLMClientAdapter", lambda **kwargs: client)
    monkeypatch.setattr(sys, "argv", ["benchmark", "--dataset", str(dataset), "--output_dir", str(output), "--max_samples", "1", "--max_rounds", "1"])
    with pytest.raises(RuntimeError, match="Judge unavailable"):
        run_benchmark.main()
    assert not list(output.glob("salesllm_eval_*.jsonl"))


def test_role_inversion_detector_llm_failure_propagates():
    """Khi dùng LLM Judge cho đảo vai, lỗi LLM phải propagate thay vì âm thầm trả về heuristic false."""
    mock_llm = MagicMock()
    mock_llm.chat_completion.side_effect = RuntimeError("Judge LLM error")

    detector = RoleInversionDetector(llm_client=mock_llm)
    transcript = [
        {"role": "user", "content": "Tôi muốn mua nhà."},
        {"role": "assistant", "content": "Dạ em hỗ trợ anh."},
    ]
    with pytest.raises(RuntimeError, match="Judge LLM error"):
        detector.evaluate_dialogue(transcript)
