"""Client OpenAI giả cho test agent kịch bản — không gọi mạng, trả lời theo vai của lời gọi."""

import json
import re
from types import SimpleNamespace


class FakeCompletion:
    def __init__(self, payload: str, finish_reason: str = "stop"):
        message = SimpleNamespace(content=payload)
        self.choices = [SimpleNamespace(message=message, finish_reason=finish_reason)]
        self.usage = None


class ScriptedClient:
    """Nhận diện lời gọi qua system prompt: khách · router · chấm điểm.

    `grades` / `routes` là hàng đợi kết quả theo từng lượt; hết hàng đợi thì dùng phần tử cuối.
    `router_error` = True thì router ném lỗi để kiểm đường dự phòng bằng từ khoá.
    """

    def __init__(self, grades=("dat",), routes=None, router_error=False):
        self.grades = list(grades)
        self.routes = list(routes or [{"chu_de": [], "dan_sang": None, "chot": False}])
        self.router_error = router_error
        self.calls: list[str] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    @staticmethod
    def _next(queue: list):
        return queue.pop(0) if len(queue) > 1 else queue[0]

    def _create(self, **kw):
        system = kw["messages"][0]["content"]
        user = kw["messages"][1]["content"]
        if system.startswith("Bạn ĐÓNG VAI KHÁCH"):
            self.calls.append("customer")
            ids = re.findall(r"^(E\d+) ·", user, flags=re.M)
            payload = {"edge_id": ids[0], "confidence": 0.9, "cau_khach": "Khách hỏi tiếp em ơi", "cam_xuc": "nghi_ngo"}
        elif system.startswith("Bạn phân loại"):
            self.calls.append("router")
            if self.router_error:
                raise RuntimeError("router timeout")
            payload = self._next(self.routes)
        elif system.startswith("Bạn là huấn luyện viên"):
            self.calls.append("grader")
            payload = {"ket_qua": self._next(self.grades), "giong_dieu": "trung_tinh", "thieu": [], "nhan_xet": "ok"}
        else:
            raise AssertionError(f"lời gọi lạ: {system[:40]}")
        return FakeCompletion(json.dumps(payload, ensure_ascii=False))


class ReplayClient:
    """Trả lần lượt các completion đã chuẩn bị, ghi lại mọi lời gọi để kiểm prompt."""

    def __init__(self, completions):
        self.completions = list(completions)
        self.requests: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.requests.append(kw)
        item = self.completions.pop(0) if len(self.completions) > 1 else self.completions[0]
        return item(kw) if callable(item) else item
