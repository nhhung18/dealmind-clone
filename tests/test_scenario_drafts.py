"""Draft persistence and scope enforcement, isolated from PostgreSQL and AI providers."""

import hashlib
from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import FastAPI, Request
from httpx import ASGITransport, AsyncClient

from src.api import scenario as api
from src.scenario import store
from src.scenario.seed import build_tree


@pytest_asyncio.fixture
async def draft_client(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "PROJECTS", tmp_path / "projects")

    @contextmanager
    def session():
        yield None

    monkeypatch.setattr("backend.db.base.get_sessionmaker", lambda: session)
    monkeypatch.setattr("backend.services.tenancy.accessible_project_ids", lambda db, actor: ["P1"])
    test_app = FastAPI()
    test_app.include_router(api.router)

    async def actor(request: Request):
        name = request.headers.get("x-test-actor")
        yield SimpleNamespace(role="trainee" if name == "trainee" else "lead",
                              tenant_id="other" if name == "outsider" else "own") if name else None

    test_app.dependency_overrides[api.provider_scope] = actor
    async with AsyncClient(transport=ASGITransport(app=test_app), base_url="http://test") as client:
        yield client


def draft():
    pid = "u-" + hashlib.sha256(b"own").hexdigest()[:16] + "-" + hashlib.sha256(b"P1").hexdigest()[:16]
    tree = build_tree().model_dump(mode="json")
    tree.update(project_id=pid, status="approved", approval={"by": "spoofed"})
    for claim in tree["claims"]:
        claim["project_id"] = pid
    tree["editor_positions"] = {tree["root"]: {"x": 123.5, "y": 456}}
    return pid, tree


@pytest.mark.asyncio
async def test_draft_roundtrip_preserves_positions_history_and_approved_snapshots(draft_client):
    pid, tree = draft()
    path = f"/api/scenario/store/projects/{pid}"
    headers = {"x-test-actor": "lead"}
    first = await draft_client.post(path + "/trees", headers=headers, json={"tree": tree})
    assert first.status_code == 201, first.text
    saved = first.json()
    assert saved["tree"]["status"] == "draft" and "approval" not in saved["tree"]
    assert saved["tree"]["editor_positions"] == tree["editor_positions"]
    store.approve_tree(pid, saved["version"], "Original reviewer")
    original = store.load_tree(pid, saved["version"])
    tree["title"] = "Kịch bản mới đã chỉnh sửa"
    second = await draft_client.post(path + "/trees", headers=headers, json={"tree": tree})
    assert second.status_code == 201
    assert second.json()["version"] > saved["version"]
    assert store.load_tree(pid, saved["version"]) == original
    reopened = await draft_client.get(path + f"/trees/{second.json()['version']}", headers=headers)
    assert reopened.json()["tree"]["title"] == tree["title"]
    listing = (await draft_client.get(path, headers=headers)).json()
    assert listing["trees"][0] == second.json()["version"]
    assert len(listing["tree_summaries"]) == 2
    for actor in (None, "trainee", "outsider"):
        denied = await draft_client.post(path + "/trees", headers={"x-test-actor": actor} if actor else {}, json={"tree": tree})
        assert denied.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize("invalid", ["duplicate", "dangling", "root", "claim", "position", "title", "examples"])
async def test_invalid_drafts_never_write_files(draft_client, invalid):
    pid, original = draft()
    tree = deepcopy(original)
    if invalid == "duplicate":
        tree["nodes"].append(deepcopy(tree["nodes"][0]))
    elif invalid == "dangling":
        tree["edges"][0]["target"] = "N999999"
    elif invalid == "root":
        tree["root"] = "N999999"
    elif invalid == "claim":
        tree["claims"][0]["project_id"] = "other-project"
    elif invalid == "position":
        tree["editor_positions"] = {tree["root"]: {"x": -1, "y": 2}}
    elif invalid == "examples":
        tree["edges"][0]["examples"] = ["   ", "   "]
    else:
        tree["title"] = "   "
    response = await draft_client.post(f"/api/scenario/store/projects/{pid}/trees", headers={"x-test-actor": "lead"}, json={"tree": tree})
    assert response.status_code == 422, response.text
    assert store.load_project(pid) is None
