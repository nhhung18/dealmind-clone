"""Wrapper: bridges the LangGraph coaching engine (src/scenario/coach.py)
into the practice session request/response model.

Practice rooms call coached_opening() on session start and coached_turn()
on each subsequent turn when the session has a coached=True flag.
The raw coaching engine is imported here and its state (PERSISTED_KEYS)
is filtered to what needs to persist between turns in session.settings.
"""
from __future__ import annotations

from dataclasses import dataclass

try:
    from scenario.coach import PERSISTED_KEYS, run_turn, start_session
    from scenario.personas import CustomerProfile
    from scenario.schema import ScenarioTree
except ImportError:
    from src.scenario.coach import PERSISTED_KEYS, run_turn, start_session
    from src.scenario.personas import CustomerProfile
    from src.scenario.schema import ScenarioTree

# Emotion codes from coach.py → CustomerExpression strings used in practice rooms
_EMOTION_MAP: dict[str, str] = {
    "binh_thuong": "neutral",
    "lo_lang": "confused",
    "nghi_ngo": "skeptical",
    "sot_ruot": "angry",
    "kho_tinh": "skeptical",
    "hao_huc": "interested",
}

_VALID_EXPRESSIONS = frozenset({"neutral", "interested", "confused", "skeptical", "angry"})


def _map_expression(emotion: str) -> str:
    return _EMOTION_MAP.get(emotion, "neutral")


def _filter_state(state: dict) -> dict:
    """Keep only the keys that must persist between turns."""
    return {k: state[k] for k in PERSISTED_KEYS if k in state}


def _coach_start_session(tree: ScenarioTree, profile: CustomerProfile, max_turns: int) -> dict:
    """Thin wrapper so tests can patch this."""
    return start_session(tree, profile, max_turns=max_turns)


def _coach_run_turn(tree: ScenarioTree, profile: CustomerProfile, state: dict,
                    sale_text: str, max_turns: int) -> dict:
    """Thin wrapper so tests can patch this."""
    return run_turn(tree, profile, state, sale_text, max_turns=max_turns)


@dataclass
class CoachResult:
    """Result from a single coached opening or turn."""
    text: str
    expression: str  # CustomerExpression: neutral | interested | confused | skeptical | angry
    coach_state: dict  # filtered PERSISTED_KEYS to store in session.settings
    grade: dict | None  # grade dict from GradeResult (asdict) or None for opening
    done: bool
    outcome: str | None


def coached_opening(tree: ScenarioTree, profile: CustomerProfile, *,
                    max_turns: int = 14) -> CoachResult:
    """Start a coached session — customer speaks first, no grade on opening."""
    state = _coach_start_session(tree, profile, max_turns)
    text = state.get("customer_text", "")
    emotion = state.get("customer_emotion", "binh_thuong")
    return CoachResult(
        text=text,
        expression=_map_expression(emotion),
        coach_state=_filter_state(state),
        grade=None,
        done=bool(state.get("done")),
        outcome=state.get("outcome"),
    )


def coached_turn(tree: ScenarioTree, profile: CustomerProfile, coach_state: dict,
                 sale_text: str, *, max_turns: int = 14) -> CoachResult:
    """Run one coached turn — grades sale reply, then customer responds."""
    state = _coach_run_turn(tree, profile, coach_state, sale_text, max_turns)
    text = state.get("customer_text", "")
    emotion = state.get("customer_emotion", "binh_thuong")
    raw_grade = state.get("grade")  # dict from asdict(GradeResult) or None
    # Normalise grade to the keys consumers expect
    grade = None
    if raw_grade:
        grade = {
            "result": raw_grade.get("result", "lech_huong"),
            "score": raw_grade.get("score", 0),
            "expected_text": raw_grade.get("reference"),
            "feedback": (raw_grade.get("missing") or []) + (raw_grade.get("forbidden") or []),
            "comment": raw_grade.get("comment", ""),
            "label": raw_grade.get("label", ""),
        }
    return CoachResult(
        text=text,
        expression=_map_expression(emotion),
        coach_state=_filter_state(state),
        grade=grade,
        done=bool(state.get("done")),
        outcome=state.get("outcome"),
    )
