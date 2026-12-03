"""Tests for persona_bridge — mapping CustomerPersona (DB) → CustomerProfile (AI)."""

from unittest.mock import MagicMock
from uuid import uuid4


def make_persona(name: str, difficulty: int, traits: dict):
    """Build a mock CustomerPersona with the given attributes."""
    p = MagicMock()
    p.id = uuid4()
    p.name = name
    p.description = f"Mô tả của {name}"
    p.difficulty = difficulty
    p.traits = traits
    p.hidden_goal = None
    return p


class TestPersonaToProfile:
    def test_basic_mapping_full_traits(self):
        """Persona DB với traits đầy đủ → profile AI có đủ xưng hô, hành vi, objections."""
        from backend.services.persona_bridge import persona_to_profile

        persona = make_persona("Anh Minh", difficulty=3, traits={
            "xung_ho": "anh",
            "behavior_style": "de_dat",
            "primary_objection": "gia",
            "buying_intent": "dang_so_sanh",
            "background": "nha_dau_tu",
        })
        profile = persona_to_profile(persona)

        assert profile.xung_ho == "anh"
        assert "Minh" in profile.ten or "anh" in profile.ten.lower()
        assert profile.behavior_style == "de_dat"
        assert profile.buying_intent == "dang_so_sanh"
        assert profile.primary_objection == "gia"
        assert len(profile.objections) >= 1

    def test_missing_traits_fallback(self):
        """Persona chỉ có name/difficulty → profile dùng defaults, không crash."""
        from backend.services.persona_bridge import persona_to_profile

        persona = make_persona("Khách mẫu", difficulty=2, traits={})
        profile = persona_to_profile(persona)

        assert profile.xung_ho in ("anh", "chị")
        assert len(profile.objections) >= 1
        assert profile.behavior_style in ("de_dat", "nong_tinh", "phan_tich", "ca_tin")
        assert profile.buying_intent in ("tham_do", "dang_so_sanh", "san_sang_chot")

    def test_difficulty_maps_to_behavior_style(self):
        """Difficulty 1 maps to lenient style, difficulty 3 to harder style."""
        from backend.services.persona_bridge import persona_to_profile

        easy_persona = make_persona("Dễ tính", difficulty=1, traits={})
        hard_persona = make_persona("Khó tính", difficulty=3, traits={})

        easy_profile = persona_to_profile(easy_persona)
        hard_profile = persona_to_profile(hard_persona)

        # difficulty=1 → ca_tin (lenient), difficulty=3 → nong_tinh or phan_tich
        assert easy_profile.behavior_style == "ca_tin"
        assert hard_profile.behavior_style in ("nong_tinh", "phan_tich", "de_dat")

    def test_xung_ho_from_traits(self):
        """xung_ho from traits propagates to profile."""
        from backend.services.persona_bridge import persona_to_profile

        persona = make_persona("Chị Hà", difficulty=2, traits={"xung_ho": "chị"})
        profile = persona_to_profile(persona)

        assert profile.xung_ho == "chị"

    def test_invalid_behavior_style_falls_back(self):
        """Invalid behavior_style in traits → fallback to default, no crash."""
        from backend.services.persona_bridge import persona_to_profile

        persona = make_persona("Khách lạ", difficulty=2, traits={
            "behavior_style": "khong_ton_tai",
            "primary_objection": "gia",
        })
        profile = persona_to_profile(persona)
        # should not raise, just fallback
        assert profile.behavior_style in ("de_dat", "nong_tinh", "phan_tich", "ca_tin")
