"""Tests for coached_chat — wrapper around coaching engine for practice sessions."""
from unittest.mock import patch

# Minimal sample tree JSON that validates as ScenarioTree
SAMPLE_TREE_JSON = {
    "id": "test-tree",
    "project_id": "proj-1",
    "version": "v1",
    "title": "Test Kịch bản",
    "root": "N001",
    "nodes": [
        {
            "id": "N001",
            "kind": "probe",
            "title": "Khai thác nhu cầu",
            "utterance_template": "Anh/chị quan tâm đến dự án vì lý do gì ạ?",
            "tone": {"label": "trung_tinh", "intensity": 2},
            "allowed_claims": [],
            "guardrails": [],
            "topic": "kham_pha_nhu_cau",
            "is_terminal": False,
            "review_status": "approved",
        },
        {
            "id": "N002",
            "kind": "answer",
            "title": "Trả lời về giá",
            "utterance_template": "Giá dự án dao động từ mức phù hợp với ngân sách của nhiều khách hàng.",
            "tone": {"label": "trung_tinh", "intensity": 2},
            "allowed_claims": [],
            "guardrails": [],
            "topic": "chinh_sach_gia",
            "is_terminal": False,
            "review_status": "approved",
        },
    ],
    "edges": [
        {
            "id": "E001",
            "source": "N001",
            "target": "N002",
            "intent": "hoi_gia",
            "condition": "Khách hỏi về giá",
            "examples": ["Dự án này giá bao nhiêu?", "Cho em hỏi giá căn hộ ạ?"],
            "priority": 0,
        }
    ],
    "claims": [],
    "status": "approved",
}


def make_mock_coach_result(customer_text="Dạ em chào anh, anh muốn tìm hiểu gì?",
                            emotion="binh_thuong", done=False, grade=None):
    """Build a fake coach state dict resembling output from coach.start_session / run_turn."""
    state = {
        "customer_text": customer_text,
        "customer_emotion": emotion,
        "topic": "kham_pha_nhu_cau",
        "expected_node": "N002",
        "last_edge": "E001",
        "objections": [],
        "asked": [],
        "history": [],
        "path": ["N001"],
        "soft_streak": 0,
        "closing_attempts": 0,
        "turn_no": 1,
        "done": done,
        "outcome": None,
        "grade": grade,
    }
    return state


class TestCoachedOpening:
    def test_coached_opening_returns_customer_text(self):
        """coached_opening returns CoachResult with non-empty text and no grade."""
        from backend.services.coached_chat import CoachResult, coached_opening

        try:
            from scenario.personas import build_profile
            from scenario.schema import ScenarioTree
        except ImportError:
            from src.scenario.personas import build_profile
            from src.scenario.schema import ScenarioTree

        tree = ScenarioTree.model_validate(SAMPLE_TREE_JSON)
        profile = build_profile("de_dat", "dang_so_sanh", "gia")

        mock_state = make_mock_coach_result("Anh muốn tìm hiểu về dự án này như thế nào?")

        with patch("backend.services.coached_chat._coach_start_session", return_value=mock_state):
            result = coached_opening(tree, profile, max_turns=14)

        assert isinstance(result, CoachResult)
        assert result.text == "Anh muốn tìm hiểu về dự án này như thế nào?"
        assert result.grade is None
        assert not result.done
        assert "topic" in result.coach_state

    def test_coached_opening_expression_mapping(self):
        """Emotion from coach maps to CustomerExpression string."""
        from backend.services.coached_chat import coached_opening

        try:
            from scenario.personas import build_profile
            from scenario.schema import ScenarioTree
        except ImportError:
            from src.scenario.personas import build_profile
            from src.scenario.schema import ScenarioTree

        tree = ScenarioTree.model_validate(SAMPLE_TREE_JSON)
        profile = build_profile("de_dat", "dang_so_sanh", "gia")
        mock_state = make_mock_coach_result("Xin chào.", emotion="nghi_ngo")

        with patch("backend.services.coached_chat._coach_start_session", return_value=mock_state):
            result = coached_opening(tree, profile, max_turns=14)

        # nghi_ngo → skeptical
        assert result.expression == "skeptical"


class TestCoachedTurn:
    def test_coached_turn_returns_grade(self):
        """coached_turn returns CoachResult with grade dict."""
        from backend.services.coached_chat import CoachResult, coached_turn

        try:
            from scenario.personas import build_profile
            from scenario.schema import ScenarioTree
        except ImportError:
            from src.scenario.personas import build_profile
            from src.scenario.schema import ScenarioTree

        tree = ScenarioTree.model_validate(SAMPLE_TREE_JSON)
        profile = build_profile("de_dat", "dang_so_sanh", "gia")

        initial_state = make_mock_coach_result("Anh hỏi về dự án này?")
        next_state = make_mock_coach_result(
            "Giá cao vậy anh ơi?",
            grade={
                "result": "dat",
                "label": "Đạt",
                "score": 80,
                "tone_expected": "trung_tinh",
                "tone_detected": "trung_tinh",
                "tone_ok": True,
                "missing": [],
                "missing_numbers": [],
                "forbidden": [],
                "comment": "Tốt, đúng hướng.",
                "reference": "Câu chuẩn",
                "latency_ms": 100,
                "usage": {},
            },
        )

        with patch("backend.services.coached_chat._coach_run_turn", return_value=next_state):
            result = coached_turn(tree, profile, initial_state, "Dạ anh ơi giá dự án...", max_turns=14)

        assert isinstance(result, CoachResult)
        assert result.grade is not None
        assert result.grade["result"] == "dat"
        assert result.grade["score"] == 80
        assert isinstance(result.coach_state, dict)
        assert "topic" in result.coach_state

    def test_coached_turn_done_flag(self):
        """coached_turn propagates done flag from coaching engine."""
        from backend.services.coached_chat import coached_turn

        try:
            from scenario.personas import build_profile
            from scenario.schema import ScenarioTree
        except ImportError:
            from src.scenario.personas import build_profile
            from src.scenario.schema import ScenarioTree

        tree = ScenarioTree.model_validate(SAMPLE_TREE_JSON)
        profile = build_profile("de_dat", "dang_so_sanh", "gia")
        initial_state = make_mock_coach_result()
        done_state = make_mock_coach_result(done=True)
        done_state["outcome"] = "het_noi_dung"

        with patch("backend.services.coached_chat._coach_run_turn", return_value=done_state):
            result = coached_turn(tree, profile, initial_state, "Ok tôi không mua nữa", max_turns=14)

        assert result.done is True
