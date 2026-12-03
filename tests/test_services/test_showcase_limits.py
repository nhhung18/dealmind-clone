from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import delete

from backend import client_ip
from backend.db import models as m
from backend.services import platform_usage as usage
from backend.services.platform_events import activity
from tests.test_services.test_platform_usage import live_tenant as live_tenant


def test_client_ip_trusts_forwarded_header_only_from_internal_proxy():
    assert client_ip.resolve("172.18.0.5", "203.0.113.9, 10.0.0.2") == "203.0.113.9"
    assert client_ip.resolve("127.0.0.1", "garbage") == "127.0.0.1"
    assert client_ip.resolve("198.51.100.7", "203.0.113.9") == "198.51.100.7"  # client tự gửi header: bỏ qua
    assert client_ip.resolve(None, "203.0.113.9") is None


@pytest.fixture
def accounts(live_tenant, monkeypatch):
    tenant, factory = live_tenant
    monkeypatch.setattr(usage, "get_settings", lambda: SimpleNamespace(showcase_ip_daily_tokens=100))
    with factory() as db:
        tester = m.User(tenant_id=tenant, email=f"test_{uuid4().hex[:8]}@dealmind.vn", full_name="Thử",
                        role="trainee", is_test_account=True)
        staff = m.User(tenant_id=tenant, email=f"staff_{uuid4().hex[:8]}@dealmind.vn", full_name="Nội bộ", role="trainee")
        db.add_all([tester, staff])
        db.get(m.CompanyProfile, tenant).limits = {}
        db.commit()
    yield tenant, factory, tester, staff
    with factory() as db:
        db.execute(delete(m.UsageEvent).where(m.UsageEvent.tenant_id == tenant))
        db.execute(delete(m.User).where(m.User.tenant_id == tenant))
        db.commit()


def _call(tenant, actor, ip, tokens):
    token = client_ip.CLIENT_IP.set(ip)
    try:
        with activity(actor):
            event, prices = usage.begin_event(tenant, "customer", "openai", "gpt-4.1-mini", {"input_tokens": tokens})
        usage.finish_event(event, {"input_tokens": tokens, "output_tokens": 10}, prices, 0.1, None)
        return event
    finally:
        client_ip.CLIENT_IP.reset(token)


def test_test_accounts_share_a_token_budget_per_ip(accounts):
    tenant, factory, tester, staff = accounts
    event = _call(tenant, tester, "203.0.113.9", 60)  # thực dùng 70 token
    with pytest.raises(usage.QuotaError, match="IP này"):
        _call(tenant, tester, "203.0.113.9", 40)
    _call(tenant, tester, "198.51.100.7", 40)  # IP khác có hạn mức riêng
    _call(tenant, staff, "203.0.113.9", 500)  # tài khoản thường không bị giới hạn theo IP
    _call(tenant, tester, "203.0.113.9", 20)  # 70 + 20 ≤ 100; lượt của tài khoản thường không tính vào
    with factory() as db:
        assert db.get(m.UsageEvent, event).client_ip == "203.0.113.9"
        assert usage.ip_tokens_used(db, "203.0.113.9", db.get(m.UsageEvent, event).created_at) == 100


def test_background_work_without_ip_is_not_blocked(accounts):
    tenant, _, tester, _ = accounts
    _call(tenant, tester, None, 500)
