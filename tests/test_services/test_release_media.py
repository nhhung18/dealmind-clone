from uuid import uuid4

import pytest

from backend.db import models as m
from backend.services import media
from backend.services.auth import AuthError
from tests.test_api.test_lead import _session, make_org


def test_vision_requires_owner_and_consent_and_persists_without_changing_score(db):
    org = make_org(db)
    call = _session(db, org, org.minh, dict.fromkeys(("need", "objection", "close", "attitude"), 70))
    call.channel = "voice"
    with pytest.raises(AuthError):
        media.vision_turn(db, org.minh, call.id, 2)
    call.settings = {"media_consent": {"audio": True, "image": True}}
    db.flush()
    target = media.vision_turn(db, org.minh, call.id, 2)
    with pytest.raises(AuthError):
        media.vision_turn(db, org.lead2, call.id, 2)
    score = db.get(m.SessionScore, call.id).total_machine
    saved = media.save_vision(db, org.minh, target, {"status": "ok", "summary": "Visible expression", "friendly_ratio": 0.8,
        "source": "mediapipe", "blendshape_means": {"mouthSmileLeft": 0.7}, "valence_mean": None,
        "raw_video": "must not store", "face_landmarks": ["must not store"]})
    db.expire_all()
    assert db.get(m.SessionTurn, (call.id, 2)).vision == saved
    assert saved["friendly_ratio"] == 0.8 and not saved["affects_score"] and "raw_video" not in saved
    assert saved["source"] == "mediapipe" and saved["blendshape_means"] == {"mouthSmileLeft": 0.7}
    assert saved["valence_mean"] is None and "face_landmarks" not in saved
    assert db.get(m.SessionScore, call.id).total_machine == score


def test_new_company_retention_defaults_and_explicit_unlimited(db):
    org = make_org(db)
    default = m.CompanyProfile(tenant_id=org.tenant)
    tid = uuid4().hex
    db.add(m.Tenant(id=tid, name="Unlimited"))
    db.flush()
    unlimited = m.CompanyProfile(tenant_id=tid, audio_retention_days=None, data_retention_days=None)
    db.add_all([default, unlimited])
    db.flush()
    assert (default.audio_retention_days, default.data_retention_days) == (30, 365)
    assert unlimited.audio_retention_days is unlimited.data_retention_days is None
