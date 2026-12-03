"""IP thật của người dùng: Next (sau Caddy) chuyển tiếp qua X-Forwarded-For, backend chỉ tin header đó từ proxy nội bộ."""
from contextvars import ContextVar
from functools import lru_cache
from ipaddress import ip_address, ip_network

from backend.config import get_settings

CLIENT_IP = ContextVar("client_ip", default=None)


@lru_cache
def _trusted(cidrs: str):
    return tuple(ip_network(cidr.strip(), strict=False) for cidr in cidrs.split(",") if cidr.strip())


def _valid(value: str | None) -> str | None:
    try:
        return str(ip_address((value or "").strip()))
    except ValueError:
        return None


def resolve(peer: str | None, forwarded_for: str | None) -> str | None:
    """IP của peer; nếu peer là proxy tin cậy thì lấy IP đầu tiên trong X-Forwarded-For."""
    peer = _valid(peer)
    if peer and forwarded_for and any(ip_address(peer) in net for net in _trusted(get_settings().trusted_proxy_cidrs)):
        return _valid(forwarded_for.split(",")[0]) or peer
    return peer
