"""API cho agent kịch bản.

Dựng cây
    POST /api/scenario/extract   tài liệu  → claim (chia phần, kèm claim bị loại)
    POST /api/scenario/build     claim     → cây, qua vòng tự sửa, lưu cây + báo cáo cổng đo
    POST /api/scenario/build/jobs  nhận snapshot claim/tài liệu, trả 202 và chạy nền
    GET  /api/scenario/build/jobs/{pid}  tác vụ mới nhất: queued/running/succeeded/failed
    POST /api/scenario/evaluate  cây       → 16 chỉ số + danh sách cần sửa
    GET  /api/scenario/sample    tài liệu mẫu để bấm demo ngay

Luyện tập — AI đóng vai khách trên đồ thị chủ đề, người dùng là sale
    GET  /api/scenario/coach/profiles  bốn toạ độ dựng sẵn + thẻ khách ngẫu nhiên + danh mục ma trận
    GET  /api/scenario/coach/personas  admin xem trước n khách sinh từ ma trận (phủ đều 36 tổ hợp)
    POST /api/scenario/coach/persona   xem trước đúng khách sẽ gặp với tham số + seed, không mở phiên
    POST /api/scenario/coach/start     mở phiên — chỉ trên cây qua cổng đo hoặc lead đã duyệt;
                                       khách nói trước theo hồ sơ
    POST /api/scenario/coach/turn      sale trả lời → chấm ∥ định tuyến → khách nói tiếp
    POST /api/scenario/coach/turn_audio  sale NÓI: audio → ElevenLabs Scribe → chấm như lượt gõ
    POST /api/scenario/coach/goto      nhảy tới một nút để tập riêng một tình huống

Kho dữ liệu data/scenario
    GET  /api/scenario/store/projects
    GET  /api/scenario/store/projects/{pid}
    GET  /api/scenario/store/projects/{pid}/trees/{version}
    POST /api/scenario/store/projects/{pid}/trees/{version}/approve   lead duyệt phiên bản cây
    GET  /api/scenario/store/projects/{pid}/sessions
    GET  /api/scenario/store/projects/{pid}/sessions/{sid}
"""

from __future__ import annotations

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import asdict
from datetime import datetime
from threading import Lock
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from backend.api.provider_scope import provider_scope
from src.config import get_settings
from src.scenario import store
from src.scenario.coach import PERSISTED_KEYS, goto_node, run_turn, start_session
from src.scenario.generator import build_tree_from_claims, extract_claims
from src.scenario.llm_client import LLMNotConfiguredError
from src.scenario.metrics import MetricResult, evaluate, gate, summary_counts
from src.scenario.personas import (
    BACKGROUNDS,
    BEHAVIOR_STYLES,
    BUYING_INTENTS,
    CUSTOMER_PROFILES,
    OBJECTIONS,
    PRIMARY_OBJECTIONS,
    RANDOM,
    CustomerProfile,
    describe_policy,
    generate_random_persona,
    matrix_combinations,
    resolve_profile,
    sample_personas,
)
from src.scenario.policy import OUTCOME_LABEL
from src.scenario.samples import SAMPLE_DOCS
from src.scenario.schema import Claim, ScenarioTree, Topic
from src.scenario.seed import OBJECTION_TAXONOMY
from src.scenario.topics import TOPIC_LABEL
from src.services.elevenlabs_stt import (
    NO_TEXT_MESSAGE,
    STTAuthError,
    STTBadAudioError,
    STTUnavailableError,
)
from src.services.stt import transcribe_speech


async def uploaded_project_scope(request: Request, actor=Depends(provider_scope)) -> None:
    """Protect uploaded studio sources even when the legacy API is called directly."""
    ids = []
    match = re.search(r"/(?:build/jobs|store/projects)/([^/]+)", request.url.path)
    if match:
        ids.append(match.group(1))
    if request.method == "POST" and "application/json" in request.headers.get("content-type", ""):
        try:
            body = json.loads(await request.body())
            if isinstance(body, dict):
                ids.extend([body.get("project_id"), (body.get("tree") or {}).get("project_id")
                            if isinstance(body.get("tree"), dict) else None])
        except (ValueError, UnicodeError):
            pass  # Endpoint validation reports malformed JSON.
    elif request.method == "POST" and "multipart/form-data" in request.headers.get("content-type", ""):
        ids.append((await request.form()).get("project_id"))
    # Match the storage key, including aliases such as .u-... and _u-....
    normalized = [store._safe(i) for i in ids if isinstance(i, str)]
    scoped = [i for i in normalized if i.startswith("u-")]
    listing = request.url.path.endswith("/store/projects")
    if get_settings().app_env == "production" and not scoped and not listing and not request.url.path.endswith("/sample"):
        raise HTTPException(403, "Production chỉ dùng kịch bản đã gắn dự án của công ty")
    if not scoped and not listing:
        return
    from backend.db.base import get_sessionmaker

    namespace = None
    allowed_studios = set()
    if actor:
        with get_sessionmaker()() as db:
            if actor and actor.role == "lead":
                namespace = "u-" + hashlib.sha256(actor.tenant_id.encode()).hexdigest()[:16] + "-"
                from backend.services.tenancy import accessible_project_ids
                allowed_studios = {namespace + hashlib.sha256(pid.encode()).hexdigest()[:16]
                                   for pid in accessible_project_ids(db, actor)}
                request.state.studio_actor = actor
    request.state.studio_namespace = namespace
    request.state.allowed_studios = allowed_studios
    if scoped and (not namespace or any(i not in allowed_studios for i in scoped)):
        raise HTTPException(404, "Không tìm thấy dự án trong tenant này")


router = APIRouter(prefix="/api/scenario", tags=["scenario"], dependencies=[Depends(uploaded_project_scope)])

# shortcut: anonymous development jobs remain in memory; authenticated tenant jobs use PostgreSQL.
_build_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="scenario-build")
_build_lock = Lock()
_build_jobs: dict[str, dict[str, Any]] = {}


def _model_error(e: Exception) -> HTTPException:
    from backend.services.auth import AuthError
    if isinstance(e, AuthError):
        return HTTPException(e.status, str(e))
    if isinstance(e, LLMNotConfiguredError):
        return HTTPException(503, str(e))
    return HTTPException(502, f"Lỗi gọi model: {e}")


def report_payload(results: list[MetricResult]) -> dict[str, Any]:
    ok, verdict = gate(results)
    c = summary_counts(results)
    return {
        "passed": ok,
        "verdict": verdict,
        "counts": {k: c.get(k, 0) for k in ("blocker", "warning", "info")},
        "metrics": [
            {
                "name": r.name,
                "group": r.group,
                "value": r.value,
                "unit": r.unit,
                "threshold": r.threshold,
                "passed": r.passed,
                "findings": [asdict(f) for f in r.findings],
            }
            for r in results
        ],
    }


# --------------------------------------------------------------------------- #
# Dựng cây
# --------------------------------------------------------------------------- #


class ExtractRequest(BaseModel):
    document: str = Field(min_length=50)
    doc_name: str = "tai_lieu.txt"
    project_id: str = "demo"


class BuildRequest(BaseModel):
    claims: list[Claim]
    project_id: str = "demo"
    title: str = "Dự án demo"
    taxonomy: list[str] | None = None
    documents: dict[str, str] | None = None  # có thì lưu luôn vào kho
    max_repairs: int | None = Field(default=None, ge=0, le=5)


class EvaluateRequest(BaseModel):
    tree: ScenarioTree
    taxonomy: list[str] | None = None
    project_id: str | None = None
    version: str | None = None  # có cả hai thì chấm CÂY TRONG KHO và lưu báo cáo cạnh cây


@router.get("/sample")
def sample() -> dict[str, Any]:
    return {"documents": SAMPLE_DOCS, "taxonomy": OBJECTION_TAXONOMY}


@router.post("/extract")
def api_extract(req: ExtractRequest) -> dict[str, Any]:
    try:
        from backend.services.platform_usage import scenario_action
        with scenario_action():
            r = extract_claims(
                req.document,
                doc_name=req.doc_name,
                project_id=req.project_id,
                max_chars=get_settings().scenario_chunk_chars,
            )
    except Exception as e:
        raise _model_error(e) from e
    return {
        "claims": [c.model_dump(mode="json") for c in r.claims],
        "rejected": r.rejected,
        "verbatim_rate": round(r.verbatim_rate, 1),
        "chunks": r.chunks,
        "duplicates": r.duplicates,
        "warnings": r.warnings,
        "latency_ms": r.latency_ms,
        "usage": r.usage,
    }


@router.post("/build")
def api_build(req: BuildRequest) -> dict[str, Any]:
    if not req.claims:
        raise HTTPException(400, "Chưa có claim nào — chạy bước trích claim trước")
    # Lead duyệt claim ở UI; ở đây coi mọi claim gửi lên là đã duyệt
    for c in req.claims:
        c.approved = True
        c.approved_by = c.approved_by or "demo:lead"
    taxonomy = req.taxonomy or OBJECTION_TAXONOMY
    max_repairs = req.max_repairs if req.max_repairs is not None else get_settings().scenario_max_repairs
    try:
        from backend.services.platform_usage import scenario_action
        with scenario_action():
            r = build_tree_from_claims(
                req.claims, taxonomy, project_id=req.project_id, title=req.title, max_repairs=max_repairs
            )
    except Exception as e:
        raise _model_error(e) from e
    if r.tree is None:
        raise HTTPException(422, f"Không dựng được cây sau {len(r.attempts)} lần: {'; '.join(r.errors)}")

    tree_json = r.tree.model_dump(mode="json")
    report = report_payload(r.results)
    store.save_project(req.project_id, req.title, req.documents or {})
    store.save_claims(req.project_id, [c.model_dump(mode="json") for c in req.claims])
    # Lưu báo cáo cổng đo cùng lúc với cây — luyện tập đọc báo cáo này để quyết cây có được chạy không
    version = store.save_tree(req.project_id, tree_json, report=report)
    tree_json["version"] = version

    return {
        "tree": tree_json,
        "documents": req.documents or {},
        "version": version,
        "passed": report["passed"],
        "verdict": report["verdict"],
        "attempts": r.attempts,
        "errors": r.errors,
        "latency_ms": r.latency_ms,
        "usage": r.usage,
        "report": report,
    }


def _run_build_job(req: BuildRequest, job: dict[str, Any]) -> None:
    from backend.services.ai_tracing import span
    from backend.services.platform_usage import TENANT
    with span("scenario.build", tenant_id=TENANT.get(), force_root=True):
        _execute_build_job(req, job)


def _execute_build_job(req: BuildRequest, job: dict[str, Any]) -> None:
    with _build_lock:
        job["status"] = "running"
    try:
        result = api_build(req)
    except Exception as exc:
        from backend.services.ai_tracing import fail_current
        fail_current("ScenarioBuildFailed")
        detail = exc.detail if isinstance(exc, HTTPException) else "Không tạo được cây. Vui lòng thử lại."
        with _build_lock:
            job.update(status="failed", error=str(detail))
    else:
        with _build_lock:
            job.update(status="succeeded", result=result)


@router.post("/build/jobs", status_code=202)
def api_start_build_job(req: BuildRequest, request: Request) -> dict[str, Any]:
    if not req.claims:
        raise HTTPException(400, "Chưa có claim nào — chạy bước trích claim trước")
    actor = getattr(request.state, "studio_actor", None)
    if actor:
        from backend.db.base import get_sessionmaker
        from backend.services import platform_jobs
        with get_sessionmaker()() as db:
            from sqlalchemy import select

            from backend.db.models import PlatformJob
            active = db.scalar(select(PlatformJob.id).where(PlatformJob.tenant_id == actor.tenant_id,
                PlatformJob.kind == "scenario", PlatformJob.target_id == store._safe(req.project_id),
                PlatformJob.status.in_(("queued", "running"))))
            if active:
                raise HTTPException(409, "Dự án đang tạo cây. Vui lòng chờ tác vụ hiện tại.")
            job = platform_jobs.create(db, actor.tenant_id, "scenario", store._safe(req.project_id),
                project_id=store._safe(req.project_id), payload=req.model_dump(mode="json"))
            view = {"id": str(job.id), "status": job.status, "created_at": job.created_at,
                    "result": None, "error": None}
            job_id = job.id
            db.commit()
        platform_jobs.dispatch(job_id, "scenario")
        return {"job": view}
    snapshot = req.model_copy(deep=True)
    # Use the same normalized project key as the existing file store.
    key = str(store.project_dir(req.project_id))
    with _build_lock:
        previous = _build_jobs.get(key)
        if previous and previous["status"] in ("queued", "running"):
            raise HTTPException(409, "Dự án đang tạo cây. Vui lòng chờ tác vụ hiện tại.")
        job = {"id": uuid4().hex, "status": "queued", "created_at": datetime.now().isoformat(),
               "result": None, "error": None}
        _build_jobs[key] = job
        try:
            _build_pool.submit(copy_context().run, _run_build_job, snapshot, job)
        except RuntimeError as exc:
            job.update(status="failed", error="Dịch vụ tạo cây đang dừng. Vui lòng thử lại.")
            raise HTTPException(503, job["error"]) from exc
        return {"job": dict(job)}


@router.get("/build/jobs/{project_id}")
def api_build_job_status(project_id: str, request: Request) -> dict[str, Any]:
    actor = getattr(request.state, "studio_actor", None)
    if actor:
        from sqlalchemy import select

        from backend.db.base import get_sessionmaker
        from backend.db.models import PlatformJob
        with get_sessionmaker()() as db:
            job = db.scalar(select(PlatformJob).where(PlatformJob.tenant_id == actor.tenant_id,
                PlatformJob.kind == "scenario", PlatformJob.target_id == store._safe(project_id))
                .order_by(PlatformJob.created_at.desc()).limit(1))
            return {"job": {"id": str(job.id), "status": job.status, "created_at": job.created_at,
                           "result": job.result, "error": "Tác vụ thất bại; vui lòng thử lại" if job.error_code else None} if job else None}
    with _build_lock:
        job = _build_jobs.get(str(store.project_dir(project_id)))
        return {"job": dict(job) if job else None}


@router.post("/evaluate")
def api_evaluate(req: EvaluateRequest) -> dict[str, Any]:
    taxonomy = req.taxonomy or OBJECTION_TAXONOMY
    if req.project_id and req.version:
        # Báo cáo lưu vào kho quyết định cây có được chạy không, nên phải chấm đúng cây
        # TRONG KHO — không để client gửi một cây khác kèm version rồi nhận "ĐẠT" hộ.
        raw = store.load_tree(req.project_id, req.version)
        if raw is None:
            raise HTTPException(404, f"Không có phiên bản cây {req.version}")
        payload = report_payload(evaluate(ScenarioTree.model_validate(raw), taxonomy))
        store.save_report(req.project_id, req.version, payload)
        return payload
    return report_payload(evaluate(req.tree, taxonomy))


# --------------------------------------------------------------------------- #
# Luyện tập
# --------------------------------------------------------------------------- #


class PersonaChoice(BaseModel):
    """Chọn khách theo một trong hai cách:

    - `profile`: một trong bốn toạ độ dựng sẵn (de_dat, nong_tinh, phan_tich, ca_tin), hoặc "random"
    - ma trận: `behavior_style` · `buying_intent` · `primary_objection` (· `background` · `xung_ho`),
      mỗi biến là mã cụ thể, "random", hoặc bỏ trống (= random). Gửi biến nào của ma trận là dùng cách này.
    `seed` cố định thì cùng tham số ra đúng một khách — để hai sale tập cùng một khách mà so điểm.
    """

    profile: str = "de_dat"
    behavior_style: str | None = None
    buying_intent: str | None = None
    primary_objection: str | None = None
    background: str | None = None
    xung_ho: Literal["anh", "chị", "random"] | None = None
    seed: int | None = None


class CoachStartRequest(PersonaChoice):
    project_id: str = "demo"
    version: str | None = None  # bỏ trống: phiên bản mới nhất ĐƯỢC PHÉP chạy


class CoachTurnRequest(BaseModel):
    project_id: str = "demo"
    session_id: str
    sale_text: str = Field(min_length=1, max_length=2000)


class CoachGotoRequest(BaseModel):
    project_id: str = "demo"
    session_id: str
    node_id: str


def _load_runnable_tree(project_id: str, version: str | None) -> tuple[ScenarioTree, str, str]:
    """Chỉ trả cây qua cổng đo hoặc lead đã duyệt. Không bao giờ lặng lẽ lấy bản mới nhất còn lỗi chặn."""
    if version:
        ok, why = store.tree_runnable(project_id, version)
        if not ok:
            raise HTTPException(
                409,
                f"Phiên bản cây {version} chưa được phép luyện tập: {why}. "
                "Sinh lại cây (có vòng tự sửa) hoặc để lead duyệt phiên bản này.",
            )
    else:
        version, why = store.latest_runnable_version(project_id)
        if version is None:
            raise HTTPException(409, f"Không mở được phiên luyện: {why}.")
    raw = store.load_tree(project_id, version)
    if raw is None:
        raise HTTPException(404, f"Không tìm thấy phiên bản cây {version}")
    return ScenarioTree.model_validate(raw), version, why


def _choose_profile(req: PersonaChoice) -> CustomerProfile:
    matrix = (req.behavior_style, req.buying_intent, req.primary_objection, req.background, req.xung_ho, req.seed)
    if req.profile == RANDOM or any(v is not None for v in matrix):
        try:
            return generate_random_persona(
                seed=req.seed,
                behavior_style=req.behavior_style,
                buying_intent=req.buying_intent,
                primary_objection=req.primary_objection,
                background=req.background,
                xung_ho=req.xung_ho,
            )
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
    if req.profile not in CUSTOMER_PROFILES:
        raise HTTPException(400, f"Không có hồ sơ «{req.profile}»; chọn {sorted(CUSTOMER_PROFILES)} hoặc «{RANDOM}»")
    return CUSTOMER_PROFILES[req.profile]


def _profile_card(key: str, p: CustomerProfile) -> dict[str, Any]:
    return {
        "id": key,
        "ten": p.ten,
        "mo_ta": p.mo_ta,
        "cach_noi": p.cach_noi,
        "hanh_vi": p.hanh_vi,
        "canh_mo_dau": p.canh_mo_dau,
        "xung_ho": p.xung_ho,
        "matrix": p.spec(),
        "objections": list(p.objections),
        "objection_labels": [OBJECTIONS[o] for o in p.objections],
        "opening_topic": p.opening_topic.value,
        "opening_topic_label": TOPIC_LABEL[p.opening_topic],
        "luat": describe_policy(p),
    }


def _stats(sess: dict) -> dict[str, Any]:
    turns = sess.get("turns", [])
    scores = [t["grade"]["score"] for t in turns if t.get("grade")]
    dat = sum(1 for t in turns if t.get("grade", {}).get("result") == "dat")
    return {"turns": len(turns), "dat": dat, "avg": round(sum(scores) / len(scores)) if scores else 0}


def _apply_state(sess: dict, result: dict) -> None:
    sess["state"] = {k: result[k] for k in PERSISTED_KEYS if k in result}
    # Bản sao ở tầng trên để giao diện cũ và _view đọc như trước
    for k in ("expected_node", "customer_text", "customer_emotion", "path", "done", "outcome"):
        sess[k] = sess["state"].get(k)


def _view(sess: dict, tree: ScenarioTree) -> dict[str, Any]:
    """Trạng thái phiên cho UI.

    Cố ý KHÔNG trả `utterance_template` của nút đang chờ trả lời: đó là đáp án,
    người tập chỉ được xem sau khi đã nói xong.
    """
    st = sess.get("state", {})
    node = tree.node(sess["expected_node"]) if sess.get("expected_node") else None
    topic = st.get("topic")
    return {
        "session_id": sess["id"],
        "tree_version": sess["tree_version"],
        "profile": sess["profile"],
        "expected_node": sess.get("expected_node"),
        "customer_text": sess.get("customer_text", ""),
        "customer_emotion": sess.get("customer_emotion", "binh_thuong"),
        "path": sess.get("path", []),
        "done": sess.get("done", False),
        "outcome": sess.get("outcome"),
        "outcome_label": OUTCOME_LABEL.get(sess.get("outcome") or ""),
        "topic": topic,
        "topic_label": TOPIC_LABEL[Topic(topic)] if topic else None,
        "agenda": [
            {**o, "label": OBJECTIONS.get(o["intent"], o["intent"])} for o in st.get("objections", [])
        ],
        "stats": _stats(sess),
        "node_hint": {
            "id": node.id,
            "title": node.title,
            "kind": node.kind.value,
            "claims": len(node.allowed_claims),
        }
        if node
        else None,
    }


@router.get("/coach/profiles")
def api_profiles() -> dict[str, Any]:
    """Bốn toạ độ dựng sẵn + thẻ khách ngẫu nhiên cho giao diện, và danh mục ma trận cho admin."""
    return {
        "profiles": [_profile_card(k, p) for k, p in CUSTOMER_PROFILES.items()]
        + [
            {
                "id": RANDOM,
                "ten": "Khách ngẫu nhiên",
                "mo_ta": f"Ghép ngẫu nhiên phong cách × ý định mua × mối quan tâm "
                         f"({len(matrix_combinations())} tổ hợp), cộng hoàn cảnh và thắc mắc phụ.",
            }
        ],
        "matrix": {
            "behavior_style": [{"id": s.id, "ten": s.ten, "cach_noi": s.cach_noi} for s in BEHAVIOR_STYLES.values()],
            "buying_intent": [{"id": i.id, "ten": i.ten, "bieu_hien": i.bieu_hien} for i in BUYING_INTENTS.values()],
            "primary_objection": [{"id": o.id, "ten": o.ten, "rao_can": list(o.intents)}
                                  for o in PRIMARY_OBJECTIONS.values()],
            "background": [{"id": b.id, "ten": b.ten} for b in BACKGROUNDS.values()],
            "combinations": len(matrix_combinations()),
        },
        "objections": [{"id": k, "mo_ta": v} for k, v in OBJECTIONS.items()],
        "topics": [{"id": t.value, "ten": TOPIC_LABEL[t]} for t in Topic],
    }


@router.post("/coach/persona")
def api_preview_persona(req: PersonaChoice) -> dict[str, Any]:
    """Xem trước đúng khách mà /coach/start sẽ dựng với cùng tham số và seed — không mở phiên,
    không gọi model. Giao diện dùng để người tập thấy mình sắp gặp ai trước khi bắt đầu."""
    p = _choose_profile(req)
    return _profile_card(p.id, p)


@router.get("/coach/personas")
def api_sample_personas(n: int = Query(default=12, ge=1, le=100), seed: int | None = None) -> dict[str, Any]:
    """Admin xem trước n khách sinh từ ma trận, phủ đều các tổ hợp. Mỗi khách kèm `matrix`
    để gửi lại nguyên văn vào /coach/start khi muốn tập đúng khách đó."""
    return {"personas": [_profile_card(p.id, p) for p in sample_personas(n, seed)]}


@router.post("/coach/start")
def api_coach_start(req: CoachStartRequest) -> dict[str, Any]:
    tree, version, why = _load_runnable_tree(req.project_id, req.version)
    profile = _choose_profile(req)
    spec = profile.spec()
    settings = get_settings()
    try:
        result = start_session(tree, profile, max_turns=settings.scenario_max_turns)
    except Exception as e:
        raise _model_error(e) from e

    sess: dict[str, Any] = {
        "id": store.new_session_id(),
        "mode": "coach",
        "engine": "topic_graph",
        "tree_version": version,
        "tree_runnable_because": why,
        "profile": profile.id,
        "profile_spec": spec,
        "turns": [],
        "opening": result.get("customer"),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    _apply_state(sess, result)
    store.save_session(req.project_id, sess)
    return {
        **_view(sess, tree),
        "scene": profile.canh_mo_dau,
        "profile_ten": profile.ten,
        "matrix": spec,
        "opening": result.get("customer"),
        "tree_runnable_because": why,
    }


def _load_coach_session(project_id: str, session_id: str) -> tuple[dict, ScenarioTree]:
    sess = store.load_session(project_id, session_id)
    if sess is None:
        raise HTTPException(404, "Không tìm thấy phiên — bấm «Bắt đầu luyện» lại")
    if sess.get("engine") != "topic_graph":
        raise HTTPException(409, "Phiên này tạo bằng bản cây tĩnh cũ — mở phiên mới để tập tiếp")
    raw = store.load_tree(project_id, sess["tree_version"])
    if raw is None:
        raise HTTPException(404, f"Không tìm thấy phiên bản cây {sess['tree_version']}")
    return sess, ScenarioTree.model_validate(raw)


def _coach_turn(project_id: str, session_id: str, sale_text: str, stt: dict[str, Any] | None = None) -> dict[str, Any]:
    """Một lượt luyện — dùng chung cho câu gõ (/coach/turn) và câu nói (/coach/turn_audio)."""
    sess, tree = _load_coach_session(project_id, session_id)
    if sess.get("done"):
        raise HTTPException(409, "Phiên đã kết thúc — mở phiên mới để tập tiếp")
    graded_node = sess["expected_node"]
    try:
        profile = resolve_profile(sess["profile_spec"])
    except (TypeError, ValueError, KeyError) as e:
        raise HTTPException(409, "Phiên này lưu hồ sơ khách theo định dạng cũ — mở phiên mới để tập tiếp") from e
    try:
        result = run_turn(tree, profile, sess["state"], sale_text, max_turns=get_settings().scenario_max_turns)
    except Exception as e:
        raise _model_error(e) from e

    customer = result.get("customer")
    trace = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "graded_node": graded_node,
        "sale_text": sale_text,
        "sale_text_source": (stt.get("provider") or "voice") if stt else "typed",
        "grade": result["grade"],
        "routing": result["routing"],
        "decision": result["decision"],
        "customer": customer,
        "next_node": result.get("expected_node") if customer else None,
        "done": bool(result.get("done")),
        "outcome": result.get("outcome"),
    }
    if stt:
        trace["stt"] = stt
    sess["turns"].append(trace)
    _apply_state(sess, result)
    store.save_session(project_id, sess)
    return {"trace": trace, **_view(sess, tree)}


@router.post("/coach/turn")
def api_coach_turn(req: CoachTurnRequest) -> dict[str, Any]:
    return _coach_turn(req.project_id, req.session_id, req.sale_text)


@router.post("/coach/turn_audio")
async def api_coach_turn_audio(
    session_id: Annotated[str, Form()],
    turn_audio: Annotated[UploadFile, File(description="Câu sale vừa nói — WebM/Opus từ MediaRecorder, hoặc WAV/MP3")],
    project_id: Annotated[str, Form()] = "demo",
) -> dict[str, Any]:
    """Sale NÓI thay vì gõ: audio → ElevenLabs Scribe → văn bản → chấm như một lượt gõ.

    Audio giữ trong bộ nhớ từ lúc nhận tới lúc gửi sang dịch vụ nhận giọng nói, không ghi ra đĩa.
    """
    settings = get_settings()
    data = await turn_audio.read()
    if not data:
        raise HTTPException(400, "File audio rỗng")
    if len(data) > settings.max_audio_mb * 1024 * 1024:
        raise HTTPException(413, f"Audio vượt {settings.max_audio_mb:.0f}MB")
    try:
        stt = await run_in_threadpool(
            transcribe_speech,
            data,
            settings,
            filename=turn_audio.filename or "turn_audio.webm",
            content_type=turn_audio.content_type,
            word_timestamps=False,  # Coach chỉ chấm văn bản, không dùng mốc từng từ.
        )
    except STTBadAudioError as e:
        raise HTTPException(422, f"Không đọc được audio: {e}") from e
    except STTAuthError as e:
        raise HTTPException(502, str(e)) from e
    except STTUnavailableError as e:
        raise HTTPException(503, f"Dịch vụ nhận giọng nói tạm thời không dùng được — gõ câu trả lời thay thế. {e}") from e

    text = str(stt.get("text", "")).strip()
    if not text:
        raise HTTPException(422, NO_TEXT_MESSAGE)
    info = {k: stt.get(k) for k in ("provider", "model", "latency_ms", "roundtrip_ms", "duration_ms", "timestamps")}
    result = await run_in_threadpool(_coach_turn, project_id, session_id, text[:2000], info)
    return {**result, "transcript": {"text": text, **info}}


@router.post("/coach/goto")
def api_coach_goto(req: CoachGotoRequest) -> dict[str, Any]:
    """Nhảy tới một nút để tập riêng tình huống đó, không phải đi lại từ đầu. Không gọi model."""
    sess, tree = _load_coach_session(req.project_id, req.session_id)
    try:
        new_state, into = goto_node(tree, sess["state"], req.node_id)
    except KeyError as e:
        raise HTTPException(404, f"Không có nút {req.node_id}") from e
    _apply_state(sess, new_state)
    store.save_session(req.project_id, sess)
    return {**_view(sess, tree), "jumped_via": into}


# --------------------------------------------------------------------------- #
# Kho dữ liệu
# --------------------------------------------------------------------------- #


class ApproveRequest(BaseModel):
    approved_by: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=500)


@router.get("/store/projects")
def api_projects(request: Request) -> dict[str, Any]:
    namespace = getattr(request.state, "studio_namespace", None)
    projects = [p for p in store.list_projects() if not p["id"].startswith("u-")
                or (namespace and p["id"] in getattr(request.state, "allowed_studios", set()))]
    return {"root": str(store.ROOT), "projects": projects}


@router.get("/store/projects/{pid}")
def api_project(pid: str) -> dict[str, Any]:
    p = store.load_project(pid)
    if p is None:
        raise HTTPException(404, "Không có dự án này trong kho")
    p["tree_summaries"] = []
    for version in p["trees"]:
        tree = store.load_tree(pid, version)
        if tree:
            p["tree_summaries"].append({
                "version": version, "id": tree["id"], "title": tree["title"],
                "status": tree.get("status", "draft"), "created_at": tree.get("created_at"),
                "nodes": len(tree["nodes"]), "edges": len(tree["edges"]),
            })
    return p


class SaveDraftRequest(BaseModel):
    tree: ScenarioTree


@router.post("/store/projects/{pid}/trees", status_code=201)
def api_save_draft(pid: str, req: SaveDraftRequest, request: Request) -> dict[str, Any]:
    # Draft edits always create a new version, preserving every approved snapshot.
    if not getattr(request.state, "studio_actor", None) or not store._safe(pid).startswith("u-"):
        raise HTTPException(403, "Chỉ trưởng nhóm được lưu cây trong dự án của công ty")
    tree = req.tree.model_copy(deep=True)
    if tree.project_id != pid or any(c.project_id != pid for c in tree.claims):
        raise HTTPException(422, "Cây và dữ kiện phải thuộc cùng dự án")
    ids = [n.id for n in tree.nodes]
    edge_ids = [e.id for e in tree.edges]
    claim_ids = [c.id for c in tree.claims]
    if (not tree.title.strip() or not ids or tree.root not in ids or len(set(ids)) != len(ids)
            or len(set(edge_ids)) != len(edge_ids) or len(set(claim_ids)) != len(claim_ids)
            or any(e.source not in ids or e.target not in ids for e in tree.edges)
            or any(cid not in claim_ids for n in tree.nodes for cid in n.allowed_claims)
            or any(nid not in ids for nid in tree.editor_positions)):
        raise HTTPException(422, "Kiểm tra tiêu đề, bước mở đầu, mã trùng và liên kết của cây")
    tree.status = "draft"
    if any(len({text.strip() for text in edge.examples if text.strip()}) < 2 for edge in tree.edges):
        raise HTTPException(422, "Mỗi nhánh cần ít nhất hai câu nói mẫu khác nhau của khách")
    payload = tree.model_dump(mode="json")
    report = report_payload(evaluate(tree, OBJECTION_TAXONOMY))
    if store.load_project(pid) is None:
        store.save_project(pid, tree.title)
    version = store.save_tree(pid, payload, report)
    payload["version"] = version
    return {"tree": payload, "report": report, "version": version}


@router.get("/store/projects/{pid}/trees/{version}")
def api_tree(pid: str, version: str) -> dict[str, Any]:
    t = store.load_tree(pid, version)
    if t is None:
        raise HTTPException(404, "Không có phiên bản cây này")
    runnable, why = store.tree_runnable(pid, version)
    return {"tree": t, "report": store.load_report(pid, version), "runnable": runnable, "runnable_because": why}


@router.post("/store/projects/{pid}/trees/{version}/approve")
def api_approve_tree(pid: str, version: str, req: ApproveRequest, request: Request) -> dict[str, Any]:
    published = {}
    actor = getattr(request.state, "studio_actor", None)
    if store._safe(pid).startswith("u-"):
        if not actor:
            raise HTTPException(404, "Không tìm thấy dự án")
        from backend.db.base import get_sessionmaker
        from backend.services.auth import AuthError
        from backend.services.scenario_publication import publish
        with get_sessionmaker()() as db:
            try:
                published = publish(db, actor, store._safe(pid), version, req.note)
            except AuthError as exc:
                db.rollback()
                raise HTTPException(exc.status, str(exc)) from exc
    approval = store.approve_tree(pid, version, str(actor.id) if actor else req.approved_by, req.note)
    if approval is None:
        raise HTTPException(404, "Không có phiên bản cây này")
    return {"version": version, "approval": approval, **published}



@router.get("/store/projects/{pid}/sessions")
def api_sessions(pid: str) -> dict[str, Any]:
    return {"sessions": store.list_sessions(pid)}


@router.get("/store/projects/{pid}/sessions/{sid}")
def api_session(pid: str, sid: str) -> dict[str, Any]:
    s = store.load_session(pid, sid)
    if s is None:
        raise HTTPException(404, "Không có phiên này")
    return s
