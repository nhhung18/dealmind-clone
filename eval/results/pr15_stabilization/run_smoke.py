"""Manual PR15 acceptance: real model calls, isolated store, complete two-turn session."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from eval.salesllm.scenario_converter import export_project_to_salesllm_dataset
from src.api import scenario as api
from src.config import get_settings
from src.scenario import coach, store
from src.scenario.llm_client import chat_client, usage_of

OUT = Path(__file__).parent
PID = "demo"
VERSION = "20260930-133049-fbc1"


def main():
    source = store.project_dir(PID)
    tree_hash = hashlib.sha256((source / "trees" / f"{VERSION}.json").read_bytes()).hexdigest()
    calls = []
    real_client = chat_client()
    get_settings().scenario_max_turns = 2
    # Bound this manual check without changing application retry settings.
    if hasattr(real_client, "_inner"):
        real_client._inner = real_client._inner.with_options(timeout=45, max_retries=0)
    else:
        real_client = real_client.with_options(timeout=45, max_retries=0)

    def create(**kwargs):
        response = real_client.chat.completions.create(**kwargs)
        calls.append({"model": response.model, "usage": usage_of(response)})
        return response

    coach.chat_client = lambda: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    app = FastAPI()
    app.include_router(api.router)
    with tempfile.TemporaryDirectory(prefix="dealmind-pr15-") as folder:
        store.ROOT = Path(folder)
        store.PROJECTS = store.ROOT / "projects"
        for relative in ("project.json", "claims.json", f"trees/{VERSION}.json", f"reports/{VERSION}.json"):
            src = source / relative
            if src.exists():
                dst = store.project_dir(PID) / relative
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dst)
        with TestClient(app) as http:
            opening = http.post("/api/scenario/coach/start", json={"project_id": PID, "version": VERSION, "profile": "de_dat"})
            assert opening.status_code == 200, opening.text
            first = opening.json()
            assert first["opening"] and not first["opening"]["picked_by_code"], first
            assert not first["done"], first
            reply = http.post("/api/scenario/coach/turn", json={
                "project_id": PID, "session_id": first["session_id"],
                "sale_text": "Em hiểu anh/chị muốn cân nhắc kỹ. Anh/chị dự định mua để ở hay đầu tư, và khoảng ngân sách phù hợp là bao nhiêu ạ?",
            })
            assert reply.status_code == 200, reply.text
            result = reply.json()
            assert result["trace"]["grade"]["usage"], result
            assert not result["trace"]["routing"]["by_code"], result
            assert result["trace"]["customer"] and not result["trace"]["customer"]["picked_by_code"], result
            ending = http.post("/api/scenario/coach/turn", json={
                "project_id": PID, "session_id": first["session_id"],
                "sale_text": "Em sẽ cùng anh/chị đối chiếu nhu cầu với thông tin đã được xác nhận trong tài liệu dự án trước khi quyết định bước tiếp theo ạ.",
            })
            assert ending.status_code == 200, ending.text
            last = ending.json()
            assert last["done"] and last["outcome"] == "het_luot", last
            assert last["trace"]["grade"]["usage"] and not last["trace"]["routing"]["by_code"], last
            saved = store.load_session(PID, first["session_id"])
            assert saved["tree_version"] == VERSION and len(saved["turns"]) == 2 and saved["done"]
            assert len(calls) == 6, calls
            blocked = http.post("/api/scenario/coach/turn", json={"project_id": PID, "session_id": first["session_id"], "sale_text": "Xin tiếp tục"})
            assert blocked.status_code == 409 and len(calls) == 6
            export_project_to_salesllm_dataset(PID, str(OUT / "dataset_demo_vi.jsonl"), num_personas=1, tree_version=VERSION)
            evidence = {"status": "passed", "provider": get_settings().llm_provider,
                        "tree_version": VERSION, "tree_sha256": tree_hash,
                        "model_calls": calls, "opening": first, "turn": result, "ending": last, "persisted_session": saved}
            (OUT / "text_session.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps({"status": "passed", "model_calls": len(calls), "tree_version": VERSION}))


if __name__ == "__main__":
    main()
