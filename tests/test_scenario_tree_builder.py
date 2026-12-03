"""The real gate and immutable topology, including partial/malformed/timeout model output."""
import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from openai import APITimeoutError

from backend.services.platform_usage import TENANT, tenant_scope
from backend.services.practice_scenario import advance, current_step, load_runtime
from src.scenario.metrics import evaluate, gate, shortest_depths
from src.scenario.schema import Claim, ClaimCategory, ScenarioTree
from src.scenario.seed import OBJECTION_TAXONOMY
from src.scenario.tree_builder import build_outline, build_tree_from_claims
from tests.scenario_fakes import FakeCompletion, ReplayClient


def facts(count=18):
    categories = ["gia", "thanh_toan", "vay", "phap_ly", "tien_do", "san_pham", "chinh_sach"]
    return [Claim(id=f"C{i + 1:03d}", text="Thông tin được công bố trong tài liệu nguồn.",
                  source_span="Thông tin được công bố trong tài liệu nguồn.", source_doc="source.txt",
                  project_id="P1", approved=True, category=categories[i % len(categories)]) for i in range(count)]


def dialogue_response(kw):
    rows = json.loads(kw["messages"][1]["content"])
    return FakeCompletion(json.dumps({"dialogues": [
        {"intent": r["intent"], "question": f"Về {r['subject']}, anh/chị muốn đối chiếu phần nào trước?",
         "examples": [f"Nói rõ hơn phần {r['subject']}.", f"Tôi vẫn cần làm rõ {r['subject']}."]} for r in rows
    ]}, ensure_ascii=False))


@pytest.mark.parametrize("count", [1, 3, 18, 41])
def test_outline_passes_real_gate_and_has_no_broken_paths(count):
    tree = build_outline(facts(count), OBJECTION_TAXONOMY, "P1", "Project")
    assert gate(evaluate(tree, OBJECTION_TAXONOMY))[0]
    assert len(tree.nodes) == len(tree.reachable())
    assert 2 <= len(tree.children(tree.root)) <= 4
    depths = shortest_depths(tree)
    assert all(4 <= depths[n.id] <= 8 for n in tree.nodes if n.is_terminal)
    assert all(tree.children(n.id) for n in tree.nodes if not n.is_terminal)
    assert all(n.allowed_claims for n in tree.nodes if n.kind == "answer")
    assert all(tree.node(e.source) and tree.node(e.target) for e in tree.edges)


def test_small_input_limits_factual_topics_without_losing_declared_coverage():
    claims = [facts(1)[0].model_copy(update={"category": ClaimCategory.TIEN_DO})]
    tree = build_outline(claims, OBJECTION_TAXONOMY, "P1", "Project")
    assert "tien_do_ban_giao" in tree.taxonomy
    assert "phap_ly" not in tree.taxonomy and "tai_chinh_vay" not in tree.taxonomy
    assert len(tree.nodes) < len(build_outline(facts(), OBJECTION_TAXONOMY, "P1", "Project").nodes)
    # The saved scope survives serialization and is still enforced after edits/evaluation.
    loaded = ScenarioTree.model_validate_json(tree.model_dump_json())
    assert gate(evaluate(loaded, OBJECTION_TAXONOMY))[0]
    loaded.edges = [e for e in loaded.edges if e.intent != "tien_do_ban_giao"]
    assert not gate(evaluate(loaded, OBJECTION_TAXONOMY))[0]


def test_custom_single_intent_still_has_valid_verification_and_terminal_paths():
    tree = build_outline(facts(1), ["hoi_bao_hanh"], "P1", "Project")
    assert gate(evaluate(tree, ["hoi_bao_hanh"]))[0]


@pytest.mark.parametrize("mutation", ["duplicate", "wrong_project", "unapproved", "expired", "forbidden"])
def test_ineligible_claims_cannot_be_used(mutation):
    claims = facts(1)
    if mutation == "duplicate":
        claims += claims
    else:
        patch = {"wrong_project": {"project_id": "OTHER"}, "unapproved": {"approved": False},
                 "expired": {"valid_until": datetime.now() - timedelta(days=1)},
                 "forbidden": {"is_forbidden_to_promise": True}}[mutation]
        claims = [claims[0].model_copy(update=patch)]
    with pytest.raises(ValueError):
        build_outline(claims, OBJECTION_TAXONOMY, "P1", "Project")


def test_model_only_receives_small_dialogue_batches_and_cannot_change_links_or_facts(monkeypatch):
    monkeypatch.setattr("src.scenario.tree_builder.provider", lambda: "openai")
    claims = facts()
    outline = build_outline(claims, OBJECTION_TAXONOMY, "P1", "Project")
    client = ReplayClient([dialogue_response])
    result = build_tree_from_claims(claims, OBJECTION_TAXONOMY, project_id="P1", title="Project", client=client)
    assert result.passed and not result.errors
    assert [(n.id, n.kind, n.allowed_claims) for n in result.tree.nodes] == [(n.id, n.kind, n.allowed_claims) for n in outline.nodes]
    assert [(e.id, e.source, e.target, e.intent) for e in result.tree.edges] == [(e.id, e.source, e.target, e.intent) for e in outline.edges]
    assert result.tree.claims == claims
    assert all(len(json.loads(r["messages"][1]["content"])) <= 4 for r in client.requests)
    assert all(r["max_completion_tokens"] < 16000 for r in client.requests)
    for request in client.requests:
        schema = request["response_format"]["json_schema"]
        rows = json.loads(request["messages"][1]["content"])
        assert schema["strict"] is True
        dialogues = schema["schema"]["properties"]["dialogues"]
        assert dialogues["minItems"] == dialogues["maxItems"] == len(rows)
        assert dialogues["items"]["required"] == ["intent", "question", "examples"]
        assert dialogues["items"]["properties"]["intent"]["enum"] == [r["intent"] for r in rows]
    # Factual answers stay code-bound slots; model text is restricted to follow-up questions.
    assert [n.utterance_template for n in result.tree.nodes if n.kind == "answer"] == [n.utterance_template for n in outline.nodes if n.kind == "answer"]


def test_timeout_still_returns_complete_gate_passing_tree_with_explicit_standard_dialogue_note():
    def timeout(_):
        raise APITimeoutError(request=httpx.Request("POST", "https://api.openai.com/v1/chat/completions"))
    client = ReplayClient([timeout])
    result = build_tree_from_claims(facts(), OBJECTION_TAXONOMY, project_id="P1", title="Project", client=client)
    assert result.passed and result.errors
    assert len(client.requests) == 3  # one request per independent batch, no timeout retry loop
    assert gate(evaluate(result.tree, OBJECTION_TAXONOMY))[0]


@pytest.mark.parametrize("response", [FakeCompletion('{"dialogues": ['),
                                    FakeCompletion('{"dialogues": []}', finish_reason="length"),
                                    FakeCompletion('{"nodes": [{"id":"N999"}], "edges": []}')])
def test_bad_json_truncation_and_old_full_tree_format_do_not_corrupt_outline(response):
    result = build_tree_from_claims(facts(3), OBJECTION_TAXONOMY, project_id="P1", title="Project",
                                   client=ReplayClient([response]), max_repairs=1)
    assert result.passed and result.errors
    assert all(n.id != "N999" for n in result.tree.nodes)


def test_only_invalid_dialogues_are_retried_and_unsafe_text_never_reaches_tree():
    def respond(kw):
        r = dialogue_response(kw)
        payload = json.loads(r.choices[0].message.content)
        for row in payload["dialogues"]:
            if row["intent"] == "thoi_diem":
                row["question"] = "Anh muốn cam kết lợi nhuận 100000000 không?"
        return FakeCompletion(json.dumps(payload))
    client = ReplayClient([respond])
    result = build_tree_from_claims(facts(1), OBJECTION_TAXONOMY, project_id="P1", title="Project", client=client, max_repairs=1)
    retried = [intent for a in result.attempts if a["attempt"] == 1 for b in a["batches"] for intent in b["intents"]]
    assert retried == ["thoi_diem"]
    assert result.passed and result.errors
    assert all("100000000" not in n.utterance_template for n in result.tree.nodes)


def test_request_options_are_scoped_to_builder_client():
    client = ReplayClient([dialogue_response])
    options = []
    client.with_options = lambda **kw: options.append(kw) or client
    assert build_tree_from_claims(facts(1), OBJECTION_TAXONOMY, project_id="P1", title="Project", client=client).passed
    assert options == [{"timeout": 90, "max_retries": 0}]


def test_legacy_trees_keep_external_taxonomy_contract():
    tree = build_outline(facts(1), ["gia_cao"], "P1", "Project")
    tree.taxonomy = None
    assert not gate(evaluate(tree, OBJECTION_TAXONOMY))[0]


def test_parallel_batches_keep_tenant_context_for_usage_and_quota():
    def respond(kw):
        assert TENANT.get() == "test-company"
        return dialogue_response(kw)
    with tenant_scope("test-company"):
        assert build_tree_from_claims(facts(), OBJECTION_TAXONOMY, project_id="P1", title="Project",
                                      client=ReplayClient([respond])).passed


def test_generated_artifact_runs_through_trainee_pinned_graph_to_terminal():
    tree = build_outline(facts(), OBJECTION_TAXONOMY, "P1", "Project")
    runtime = load_runtime(MagicMock(), SimpleNamespace(id="new-version", artifact=tree.model_dump(mode="json")))
    visited = []
    for turn in range(1, 15):
        step = current_step(runtime)
        visited.append(step["node"]["id"])
        if step["terminal"]:
            break
        runtime = advance(runtime, step, step["branches"][0]["id"], turn * 2)
    assert step["terminal"] and len(visited) >= 5
    assert runtime["version_id"] == "new-version"
