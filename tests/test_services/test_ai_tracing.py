import copy
from datetime import date
from types import SimpleNamespace
from typing import TypedDict
from uuid import uuid4

import pytest
from langgraph.graph import END, START, StateGraph

from backend.config import Settings, get_settings
from backend.services import ai_tracing as tracing
from backend.services import evaluation, platform_usage


class FakeObservation:
    def __init__(self, name, as_type="span", metadata=None, input=None, output=None, model=None):
        self.id = str(uuid4())[:16]
        self.trace_id = None
        self.name = name
        self.as_type = as_type
        self.metadata = copy.deepcopy(metadata or {})
        self.input = input
        self.output = output
        self.level = "DEFAULT"
        self.status_message = ""
        self.model = model
        self.usage_details = {}
        self.cost_details = {}

    def update(self, **kwargs):
        if "metadata" in kwargs:
            self.metadata.update(kwargs["metadata"])
        if "output" in kwargs:
            self.output = kwargs["output"]
        if "input" in kwargs:
            self.input = kwargs["input"]
        if "level" in kwargs:
            self.level = kwargs["level"]
        if "status_message" in kwargs:
            self.status_message = kwargs["status_message"]
        if "usage_details" in kwargs:
            self.usage_details.update(kwargs["usage_details"])
        if "cost_details" in kwargs:
            self.cost_details.update(kwargs["cost_details"])

    def end(self, **kwargs):
        self.update(**kwargs)


class FakeCM:
    def __init__(self, obs, trace_id, records):
        self.obs = obs
        self.obs.trace_id = trace_id
        self.records = records

    def __enter__(self):
        self.records.append({"action": "create", "obs": self.obs})
        return self.obs

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.records.append({"action": "end", "obs": self.obs})


@pytest.fixture
def exported(monkeypatch):
    settings = get_settings().model_copy(update={
        "langfuse_tracing": True,
        "langfuse_public_key": "unit-test-pk",
        "langfuse_secret_key": "unit-test-sk",
        "langfuse_host": "https://cloud.langfuse.com",
        "app_env": "test",
    })
    monkeypatch.setattr(tracing, "get_settings", lambda: settings)

    records = []
    current_trace_id = [None]

    class FakeClient:
        def start_as_current_observation(self, name, as_type="span", metadata=None, input=None, output=None, model=None, **kwargs):
            if not current_trace_id[0]:
                current_trace_id[0] = str(uuid4())[:16]
            obs = FakeObservation(name=name, as_type=as_type, metadata=metadata, input=input, output=output, model=model)
            return FakeCM(obs, current_trace_id[0], records)

        def flush(self):
            pass

    monkeypatch.setattr(tracing, "get_client", lambda: FakeClient())
    parent = tracing.CURRENT.set(None)
    request = tracing.REQUEST_ID.set(uuid4())
    yield SimpleNamespace(records=records, settings=settings, current_trace_id=current_trace_id)
    tracing.CURRENT.reset(parent)
    tracing.REQUEST_ID.reset(request)


def test_real_sdk_exports_only_safe_metadata_and_error_class(exported):
    with tracing.span("practice.turn", tenant_id="COMPANY_A", session_id=42) as root:
        with pytest.raises(ValueError), tracing.span("customer", provider="openai", model="gpt-4.1-mini") as child:
            child.add_metadata({"input_tokens": 10, "output_tokens": 4, "secret_transcript": "SECRET"})
            raise ValueError("SECRET transcript sk-secret")
        assert child.parent_run_id == root.id
        assert child.trace_id == root.trace_id
    created_obs = [r["obs"] for r in exported.records if r["action"] == "create"]
    assert len(created_obs) == 2
    root_obs = created_obs[0]
    assert root_obs.metadata["tenant_id"] == "COMPANY_A"
    assert root_obs.metadata["session_id"] == "42"
    assert child.error == "ValueError"
    assert tracing.CURRENT.get() is None


def test_cross_tenant_context_creates_new_root_without_old_session(exported):
    with tracing.span("evaluation", tenant_id="A", session_id=7):
        exported.current_trace_id[0] = "trace_b"
        with tracing.span("customer", tenant_id="B") as b:
            assert b.parent_run_id is None
            assert b.metadata.get("tenant_id") == "B"
            assert "session_id" not in b.metadata
        exported.current_trace_id[0] = "trace_c"
        with tracing.span("evaluation", tenant_id="A", session_id=8, force_root=True) as other:
            assert other.parent_run_id is None
            assert other.metadata["session_id"] == "8"


def test_export_failure_does_not_change_business_result_or_exception(exported, monkeypatch, caplog):
    def failed(*args, **kwargs):
        raise RuntimeError("SECRET Langfuse network error")
    monkeypatch.setattr(tracing, "get_client", failed)
    with tracing.span("fact_check", tenant_id="A"):
        result = 123
    assert result == 123 and tracing.CURRENT.get() is None
    with pytest.raises(ValueError, match="business failure"), tracing.span("fact_check", tenant_id="A"):
        raise ValueError("business failure")


def test_disabled_never_initializes_client(monkeypatch):
    settings = get_settings().model_copy(update={"langfuse_tracing": False})
    monkeypatch.setattr(tracing, "get_settings", lambda: settings)
    monkeypatch.setattr(tracing, "get_client", lambda: pytest.fail("disabled tracing initialized SDK"))
    with tracing.span("customer", tenant_id="A") as run:
        assert run.raw is None


def test_parallel_classification_preserves_trace_tenant_and_session(exported, monkeypatch):
    seen = []
    def classify(*args):
        run = tracing.CURRENT.get()
        seen.append((run.parent_run_id, run.metadata.copy()))
        assert platform_usage.TENANT.get() == "A"
        return False
    monkeypatch.setattr(evaluation, "classify_has_claim", classify)
    with tracing.span("evaluation", tenant_id="A", session_id=41) as root:
        result = evaluation.check_sale_turns("A", "PROJECT", date.today(), [
            {"turn_no": 1, "speaker": "sale", "text": "SECRET sale one"},
            {"turn_no": 2, "speaker": "sale", "text": "SECRET sale two"},
        ])
    assert result == [] and len(seen) == 2
    assert all(parent == root.id and m["tenant_id"] == "A" and m["session_id"] == "41" for parent, m in seen)


def test_langgraph_parallel_nodes_keep_manual_context_without_exporting_state(exported, monkeypatch):
    class State(TypedDict):
        conversation: str
        a: int
        b: int
    def node(key, name):
        def execute(state):
            assert platform_usage.TENANT.get() == "A"
            with tracing.span(name):
                return {key: 1}
        return execute
    graph = StateGraph(State)
    for key, name in (("a", "grader"), ("b", "customer")):
        graph.add_node(key, node(key, name))
        graph.add_edge(START, key)
        graph.add_edge(key, END)
    with platform_usage.tenant_scope("A"), tracing.span("voice", tenant_id="A", session_id=9):
        result = graph.compile().invoke({"conversation": "SECRET transcript", "a": 0, "b": 0})
    assert result["a"] == result["b"] == 1
    created_obs = [r["obs"] for r in exported.records if r["action"] == "create"]
    assert len(created_obs) == 3


@pytest.mark.parametrize("price,cost", [("0.001", "0.00300000"), ("0", "0.00000000"),
                                         ("0.00000001", "0.00000003"), (None, None)])
def test_metered_provider_trace_links_durable_event_and_units(exported, monkeypatch, price, cost):
    event_id = uuid4()
    monkeypatch.setattr(platform_usage, "begin_event", lambda *args: (event_id, {"input_tokens": price} if price is not None else {}))
    finished = []
    monkeypatch.setattr(platform_usage, "finish_event", lambda *args: finished.append(args))
    with platform_usage.tenant_scope("A"), tracing.span("practice.turn", tenant_id="A", session_id=1):
        with platform_usage.metered("customer", "openai", "model", {"input_tokens": 10}) as units:
            units["input_tokens"] = 3
    created = [r["obs"] for r in exported.records if r["action"] == "create" and r["obs"].name == "customer"]
    assert len(created) == 1
    child_obs = created[0]
    assert child_obs.metadata["usage_event_id"] == str(event_id)
    assert child_obs.metadata["input_tokens"] == 3
    assert child_obs.metadata.get("cost_usd") == cost
    assert finished[0][0] == event_id and finished[0][-1] is None


def test_settings_accept_legacy_and_prefer_canonical_aliases(monkeypatch):
    for name in ("LANGFUSE_TRACING", "LANGFUSE_ENABLE", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST", "LANGFUSE_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    cfg1 = Settings(_env_file=None, LANGFUSE_ENABLE=True, LANGFUSE_BASE_URL="https://custom.host")
    assert cfg1.langfuse_tracing and cfg1.langfuse_host == "https://custom.host"
    cfg2 = Settings(_env_file=None, LANGFUSE_ENABLE=False, LANGFUSE_TRACING=True, LANGFUSE_PUBLIC_KEY="pk-test")
    assert cfg2.langfuse_tracing and cfg2.langfuse_public_key == "pk-test"


def test_metadata_whitelist_rejects_text_nonfinite_and_negative_quantities():
    meta = {
        "tenant_id": "VALID_TENANT",
        "session_id": "123",
        "input_tokens": 100,
        "negative_tokens": -5,
        "bool_val": True,
        "cost_usd": "0.015",
        "invalid_cost": "abc",
        "leak_secret": "TOP_SECRET",
    }
    clean = tracing.safe_metadata(meta)
    assert clean["tenant_id"] == "VALID_TENANT"
    assert clean["session_id"] == "123"
    assert clean["input_tokens"] == 100
    assert "negative_tokens" not in clean
    assert "bool_val" not in clean
    assert clean["cost_usd"] == "0.015"
    assert "invalid_cost" not in clean
    assert "leak_secret" not in clean


def test_completion_exports_only_usage_not_messages_or_response(exported, monkeypatch):
    from openai.types.chat import ChatCompletion

    result = ChatCompletion(id="test", created=0, model="model", object="chat.completion",
        choices=[{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "Xin chào"}}],
        usage={"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15})
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: result)))
    finished = []
    monkeypatch.setattr(platform_usage, "begin_event", lambda *a: (uuid4(), {}))
    monkeypatch.setattr(platform_usage, "finish_event", lambda *a: finished.append(a))
    messages = [{"role": "user", "content": "Tư vấn căn hộ"}]
    with platform_usage.tenant_scope("A"):
        assert platform_usage.completion(client, "openai", model="model", messages=messages, api_key="SECRET") is result
    obs = next(r["obs"] for r in exported.records if r["action"] == "create")
    assert obs.input is None and obs.output is None
    exported_data = str(vars(obs)) + str(exported.records) + str(finished)
    assert all(secret not in exported_data for secret in ("SECRET", "Tư vấn căn hộ", "Xin chào"))
    assert obs.usage_details == {"input": 12, "cache_read": 0, "output": 3}
    assert finished[0][1] == {"input_tokens": 12, "cached_tokens": 0, "cache_write_tokens": 0, "output_tokens": 3}


def test_completion_trace_export_failure_does_not_fail_provider(exported, monkeypatch):
    monkeypatch.setattr(platform_usage, "begin_event", lambda *a: (uuid4(), {}))
    monkeypatch.setattr(platform_usage, "finish_event", lambda *a: None)
    def broken(self, **kwargs):
        raise RuntimeError("export offline")
    monkeypatch.setattr(FakeObservation, "update", broken)
    result = SimpleNamespace(usage=None, choices=[])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: result)))
    with platform_usage.tenant_scope("A"):
        assert platform_usage.completion(client, "openai", model="model", messages=[]) is result


def test_span_discards_content_even_if_passed_as_metadata(exported):
    with tracing.span("practice.turn", tenant_id="A", input={"prompt": "SECRET DOCUMENT"},
                      output="SECRET RESPONSE", privacy="SECRET PRIVACY"):
        with tracing.span("customer", input="SECRET CHILD", output="SECRET CHILD RESPONSE") as child:
            child.add_metadata({"transcript": "SECRET TRANSCRIPT", "input": "SECRET INPUT", "input_tokens": 10})
    observations = [r["obs"] for r in exported.records if r["action"] == "create"]
    assert len(observations) == 2
    for obs in observations:
        assert obs.input is None and obs.output is None
        assert obs.metadata["privacy"] == "metadata_only_v1"
        assert "SECRET" not in str(vars(obs))
    assert observations[1].usage_details["input"] == 10
