"""Adapter: maps CustomerPersona (DB) → CustomerProfile (AI coaching engine).

CustomerPersona.traits JSONB may contain:
  behavior_style, buying_intent, primary_objection, background, xung_ho, ten_goi

If a trait is missing or invalid, this module falls back to defaults derived
from persona.difficulty so practice rooms always get a usable profile.
"""
from __future__ import annotations

try:
    from scenario.personas import (
        BEHAVIOR_STYLES,
        BUYING_INTENTS,
        PRIMARY_OBJECTIONS,
        CustomerProfile,
        build_profile,
    )
except ImportError:
    from src.scenario.personas import (
        BEHAVIOR_STYLES,
        BUYING_INTENTS,
        PRIMARY_OBJECTIONS,
        CustomerProfile,
        build_profile,
    )

# Fallback mapping from DB difficulty (1-3) to coaching engine behavior style
_DIFFICULTY_TO_STYLE = {
    1: "ca_tin",
    2: "de_dat",
    3: "nong_tinh",
}

_DEFAULT_BUYING_INTENT = "dang_so_sanh"
_DEFAULT_PRIMARY_OBJECTION = "gia"
_DEFAULT_BACKGROUND = "nha_dau_tu"


def _valid(value: str | None, lookup: dict) -> str | None:
    """Return value if it exists in lookup, else None."""
    return value if value in lookup else None


def persona_to_profile(persona) -> CustomerProfile:
    """Map a CustomerPersona DB model to a CustomerProfile for the coaching engine.

    Falls back gracefully when traits are missing or invalid so sessions never crash.
    """
    traits = persona.traits or {}
    difficulty = getattr(persona, "difficulty", 2) or 2

    behavior_style = (
        _valid(traits.get("behavior_style"), BEHAVIOR_STYLES)
        or _DIFFICULTY_TO_STYLE.get(difficulty, "de_dat")
    )
    buying_intent = (
        _valid(traits.get("buying_intent"), BUYING_INTENTS)
        or _DEFAULT_BUYING_INTENT
    )
    primary_objection = (
        _valid(traits.get("primary_objection"), PRIMARY_OBJECTIONS)
        or _DEFAULT_PRIMARY_OBJECTION
    )

    # background and xung_ho are optional — build_profile accepts None and picks defaults
    background = traits.get("background") or None
    xung_ho = traits.get("xung_ho") or "anh"
    ten_goi = traits.get("ten_goi") or None

    # build_profile validates all fields and computes objections, opening topic, difficulty, etc.
    profile = build_profile(
        behavior_style=behavior_style,
        buying_intent=buying_intent,
        primary_objection=primary_objection,
        background=background,
        xung_ho=xung_ho,
        ten_goi=ten_goi,
    )
    return profile
