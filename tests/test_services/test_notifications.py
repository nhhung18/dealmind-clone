from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from backend.services import notifications


@pytest.mark.parametrize("path", ["https://foreign.test", "//foreign.test", "/\\foreign.test", "/trainee\n"])
def test_dispatcher_rejects_unsafe_navigation_without_touching_caller(path):
    db = MagicMock()
    assert notifications.NotificationDispatcher.create_notification(db, "T", uuid4(), "feedback", "T", "B", path) is None
    db.get_bind.assert_not_called()
    db.commit.assert_not_called()
    db.rollback.assert_not_called()


def test_network_failure_is_logged_without_rolling_back_business(monkeypatch, caplog):
    db = MagicMock()
    session = MagicMock()
    session.__enter__.return_value.commit.side_effect = ConnectionError("private network detail")
    monkeypatch.setattr(notifications, "Session", MagicMock(return_value=session))
    assert notifications.NotificationDispatcher.create_notification(db, "T", uuid4(), "scoring", "T", "B", None) is None
    db.commit.assert_not_called()
    db.rollback.assert_not_called()
    assert "ConnectionError" in caplog.text and "private network detail" not in caplog.text
