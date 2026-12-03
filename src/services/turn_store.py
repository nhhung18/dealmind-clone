"""Lưu kết quả các lượt trong bộ nhớ (MVP). Mất khi restart; thay bằng DB khi lên production."""

from src.models.turn import TurnResponse


class TurnStore:
    def __init__(self) -> None:
        self._by_key: dict[tuple[str, str], TurnResponse] = {}

    def get(self, session_id: str, idempotency_key: str) -> TurnResponse | None:
        return self._by_key.get((session_id, idempotency_key))

    def put(self, idempotency_key: str, response: TurnResponse) -> None:
        self._by_key[(response.fused.session_id, idempotency_key)] = response

    def list_session(self, session_id: str) -> list[TurnResponse]:
        turns = [r for (sid, _), r in self._by_key.items() if sid == session_id]
        return sorted(turns, key=lambda r: r.fused.turn_index)
