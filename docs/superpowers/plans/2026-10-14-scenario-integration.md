# Kế hoạch tích hợp Coaching Engine vào phòng luyện tập

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay thế LLM prompt đơn giản trong phòng luyện tập (PracticeRoom + CallRoom) bằng coaching engine LangGraph (`src/scenario/coach.py`) để AI khách hàng đi theo cây kịch bản đã được lead duyệt — có chấm điểm từng lượt, định tuyến theo chủ đề, và chọn nhánh từ cây thay vì nói tự do.

**Architecture:** Hiện tại phòng luyện dùng `practice_chat.py` gọi LLM với scenario_context là chuỗi JSON đổ vào prompt — AI khách "đọc" cây nhưng không bắt buộc đi theo. Kế hoạch này tạo một adapter `coached_chat.py` song song với `practice_chat.py`, dùng `coach.start_session()` / `run_turn()` cho phiên có cây đã duyệt. Phiên không có cây (hoặc mode `solo`) vẫn giữ logic cũ. Frontend nhận thêm dữ liệu chấm điểm và trạng thái coaching từ response mở rộng.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, LangGraph, Next.js 15 App Router, React 19, TypeScript strict

**Spec:** `docs/INTEGRATION_MAP.md` (mục 4: contract tại các mối nối), `docs/ARCH_ScenarioTree.md`, `docs/AGENT_ScenarioBuilder.md`

## Tình trạng hiện tại (Baseline)

### Đã có — không cần xây lại
| Thành phần | Vị trí | Ghi chú |
|---|---|---|
| `ScenarioTree` Pydantic model | `src/scenario/schema.py:211` | Có `Node`, `Edge`, `Claim`, lookup methods |
| Coaching engine (LangGraph) | `src/scenario/coach.py` | `start_session(tree, profile)`, `run_turn(tree, profile, state, sale_text)` |
| Semantic router | `src/scenario/coach.py:261` | Phân loại câu sale theo 9 chủ đề |
| Policy engine | `src/scenario/policy.py` | Quyết định customer behavior theo profile + history |
| Persona matrix | `src/scenario/personas.py` | 4 behavior × 3 intent × 3 objection = 36 tổ hợp |
| Publication pipeline | `src/backend/services/scenario_publication.py` | Tree JSON → `ScenarioVersion.artifact` JSONB + `TreeNode`/`TreeEdge`/`ScenarioClaim` rows |
| `scenario_context()` helper | `src/backend/services/practice_chat.py:67` | Trích `title`/`name`/`nodes`/`edges` từ artifact |
| Scenario context in LLM prompt | `practice_chat.py:303-306, 312-314, 419-421` | Đã truyền vào opening và mỗi turn — **nhưng AI không cấu trúc theo cây** |

### Khoảng trống chính
1. **Coaching engine không được dùng**: practice rooms gọi `generate_customer_opening/turn()` (LLM tự do) thay vì `coach.start_session/run_turn()` (LangGraph có grading + routing + edge selection).
2. **Không chấm từng lượt theo câu chuẩn**: Coach.py cho điểm câu sale so với `Node.utterance_template`; practice_chat.py không làm điều này.
3. **Persona không ánh xạ**: DB `CustomerPersona` (UUID, name, traits dict) ≠ AI `CustomerProfile` (mã ma trận, objections, xung_ho). INTEGRATION_MAP dòng 70 xác nhận.
4. **Coach state không được lưu**: `PERSISTED_KEYS` (topic, expected_node, history, path, objections…) cần persist giữa các turn nhưng chưa có chỗ trong `PracticeSession.settings`.

## Global Constraints

- Không commit hoặc push code (CLAUDE.md §1)
- Không hard-code màu — dùng CSS variables/design tokens (CLAUDE.md §3)
- Không thêm dependency mới nếu code hiện có đủ (CLAUDE.md §3)
- Không đưa server key vào `NEXT_PUBLIC_*` (CLAUDE.md §3)
- `ScenarioTree` là Pydantic model, serialize/deserialize qua `model_dump(mode="json")` / `model_validate()`
- Coaching engine cần OpenAI-compatible LLM client từ `src/scenario/llm_client.py`
- `PERSISTED_KEYS` trong `coach.py:713` là source of truth cho state cần lưu
- Phiên DB (`PracticeSession`) phải tồn tại song song — scoring pipeline hiện tại (`evaluation.py`) vẫn chạy trên session rows

## Review Focus

1. **Phiên không có cây đã duyệt**: Trainee chọn persona nhưng scenario không có `artifact` hoặc artifact rỗng — fallback về logic cũ, không crash.
2. **Coach state quá lớn cho JSONB**: History dài (40 lượt × ~200 ký tự) có thể vượt giới hạn thực tế — cần truncate history theo `HISTORY_KEPT`.
3. **Race condition giữa 2 turn cùng lúc**: `practice_chat_turn()` đã có `with_for_update()` trên session — coached path phải giữ nguyên lock này.
4. **Grading từ coach trả kết quả khác format evaluation pipeline**: Coach grade (dat/thieu_can_cu/hua_qua/lech_huong) ≠ rubric 4 trục — không ghi đè rubric score, chỉ lưu bổ sung.
5. **Profile objections rỗng khi CustomerPersona không có đủ traits**: `new_agenda(profile.objections)` sẽ trả agenda rỗng → policy chọn chủ đề mặc định thay vì crash.

---

### Task 1: Adapter `persona_to_profile` — Ánh xạ CustomerPersona (DB) sang CustomerProfile (AI)

**Files:**
- Create: `src/backend/services/persona_bridge.py`
- Test: `tests/test_persona_bridge.py`

**Interfaces:**
- Consumes: `CustomerPersona` model (`src/backend/db/models/personas.py`), `CustomerProfile` dataclass (`src/scenario/personas.py`)
- Produces: `persona_to_profile(persona: CustomerPersona) -> CustomerProfile` — Task 2, 3 dùng hàm này

- [ ] **Step 1: Write the failing test**

```python
from src.backend.services.persona_bridge import persona_to_profile

def test_basic_mapping():
    """Persona DB với traits đầy đủ → profile AI có đủ xưng hô, hành vi, objections."""
    persona = make_persona(name="Anh Minh", difficulty=3, traits={
        "xung_ho": "anh",
        "behavior_style": "kho_tinh",
        "primary_objection": "gia_cao",
        "buying_intent": "co_y_dinh",
        "background": "Doanh nhân 40 tuổi",
    })
    profile = persona_to_profile(persona)
    assert profile.xung_ho == "anh"
    assert profile.ten == "Anh Minh"
    assert any(o.intent == "gia_cao" for o in profile.objections)

def test_missing_traits_fallback():
    """Persona chỉ có name/difficulty → profile dùng defaults, không crash."""
    persona = make_persona(name="Khách mẫu", difficulty=2, traits={})
    profile = persona_to_profile(persona)
    assert profile.xung_ho in ("anh", "chị")
    assert len(profile.objections) >= 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_persona_bridge.py -v`
Expected: FAIL with "cannot import name 'persona_to_profile'"

- [ ] **Step 3: Implement `persona_to_profile(persona: CustomerPersona) -> CustomerProfile` in `src/backend/services/persona_bridge.py`**

Map `traits["behavior_style"]` → `BEHAVIOR_STYLES` lookup, `traits["primary_objection"]` → `PRIMARY_OBJECTIONS` entry, `traits["buying_intent"]` → `BUYING_INTENTS` lookup. Fallback: difficulty 1-2 → `"binh_thuong"`, 3 → `"kho_tinh"`. Build `objections` list from `traits["primary_objection"]` + random secondary từ `OBJECTION_TAXONOMY` tương ứng difficulty. Dùng `resolve_profile()` từ `src/scenario/personas.py` nếu khớp được preset, ngược lại build thủ công.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_persona_bridge.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/backend/services/persona_bridge.py tests/test_persona_bridge.py
git commit -m "feat: persona_to_profile adapter bridges DB persona to AI profile"
```

---

### Task 2: `coached_turn()` — Wrapper gọi coaching engine từ practice session

**Files:**
- Create: `src/backend/services/coached_chat.py`
- Modify: `src/backend/services/practice_chat.py` (import + dispatch)
- Test: `tests/test_coached_chat.py`

**Interfaces:**
- Consumes: `persona_to_profile()` (Task 1), `coach.start_session()` / `coach.run_turn()` (`src/scenario/coach.py`), `ScenarioTree.model_validate()` (`src/scenario/schema.py`)
- Produces:
  - `coached_opening(tree: ScenarioTree, profile: CustomerProfile, max_turns: int) -> CoachResult`
  - `coached_turn(tree: ScenarioTree, profile: CustomerProfile, coach_state: dict, sale_text: str, max_turns: int) -> CoachResult`
  - `CoachResult` dataclass: `text: str`, `expression: str`, `coach_state: dict`, `grade: dict | None`, `done: bool`, `outcome: str | None`

- [ ] **Step 1: Write the failing test**

```python
from src.backend.services.coached_chat import coached_opening, coached_turn, CoachResult

def test_coached_opening_returns_customer_text(sample_tree, sample_profile):
    result = coached_opening(sample_tree, sample_profile, max_turns=14)
    assert isinstance(result, CoachResult)
    assert result.text  # khách nói trước
    assert result.grade is None  # lượt mở không chấm
    assert not result.done
    assert "topic" in result.coach_state

def test_coached_turn_grades_sale(sample_tree, sample_profile):
    opening = coached_opening(sample_tree, sample_profile, max_turns=14)
    result = coached_turn(sample_tree, sample_profile, opening.coach_state,
                          "Dạ chào anh, dự án này...", max_turns=14)
    assert result.grade is not None
    assert "result" in result.grade  # dat/thieu_can_cu/...
    assert isinstance(result.grade.get("score"), int)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_coached_chat.py -v`
Expected: FAIL with "cannot import name 'coached_opening'"

- [ ] **Step 3: Implement `coached_opening` và `coached_turn` in `src/backend/services/coached_chat.py`**

`coached_opening`: gọi `coach.start_session(tree, profile, max_turns=max_turns)`, trích `customer_text`, `customer_emotion`, lọc state qua `PERSISTED_KEYS`, map emotion sang `CustomerExpression` (`binh_thuong→neutral`, `lo_lang→confused`, `nghi_ngo→skeptical`, `sot_ruot→angry`, `kho_tinh→skeptical`, `hao_huc→interested`). Return `CoachResult`.

`coached_turn`: gọi `coach.run_turn(tree, profile, coach_state, sale_text, max_turns=max_turns)`, trích grade (`result`, `score`, `expected_text`, `forbidden`, `missing_claims`), lọc state, return `CoachResult`.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_coached_chat.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/backend/services/coached_chat.py tests/test_coached_chat.py
git commit -m "feat: coached_chat wrapper bridges coaching engine to practice sessions"
```

---

### Task 3: Dispatch coached path trong `start_practice_chat` và `practice_chat_turn`

**Files:**
- Modify: `src/backend/services/practice_chat.py:254-340` (start function) và `practice_chat.py:355-434` (turn function)
- Test: `tests/test_practice_coached_dispatch.py`

**Interfaces:**
- Consumes: `coached_opening()` / `coached_turn()` (Task 2), `persona_to_profile()` (Task 1), `ScenarioTree.model_validate()` (`src/scenario/schema.py`)
- Produces: `PracticeChatStartResponse` và `PracticeChatTurnResponse` (existing types) bổ sung optional `coach_grade: dict | None`

- [ ] **Step 1: Write the failing test — start with coached tree**

```python
def test_start_with_artifact_uses_coaching(db, trainee, project, persona, scenario_with_tree):
    """Scenario có artifact chứa cây đầy đủ → coached opening, coach_state lưu vào settings."""
    resp = start_practice_chat(db, trainee, PracticeChatStartRequest(
        project_id=project.id, persona_id=persona.id, channel="chat", mode="guided",
        session_date=date.today()))
    session = db.get(PracticeSession, resp.session_id)
    assert session.settings.get("coached") is True
    assert "coach_state" in session.settings

def test_start_without_artifact_falls_back(db, trainee, project, persona, scenario_no_tree):
    """Scenario không có artifact → logic cũ, không crash."""
    resp = start_practice_chat(db, trainee, PracticeChatStartRequest(
        project_id=project.id, persona_id=persona.id, channel="chat", mode="guided",
        session_date=date.today()))
    session = db.get(PracticeSession, resp.session_id)
    assert session.settings.get("coached") is not True
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_practice_coached_dispatch.py -v`
Expected: FAIL — coached flag not set

- [ ] **Step 3: Add coaching dispatch to `start_practice_chat()` in `practice_chat.py`**

After line 306 (where `scenario_context` is stored), add:
```python
coached = False
if version and version.artifact and version.artifact.get("nodes"):
    try:
        tree = ScenarioTree.model_validate(version.artifact)
        profile = persona_to_profile(persona)
        coach_result = coached_opening(tree, profile, max_turns=...)
        opening_text = coach_result.text
        session.settings = {**session.settings,
            "coached": True,
            "coach_state": coach_result.coach_state,
        }
        coached = True
    except (ValidationError, LLMNotConfiguredError):
        pass  # fallback to existing logic
```

If `coached` is False, existing `generate_customer_opening()` logic runs unchanged.

- [ ] **Step 4: Add coaching dispatch to `practice_chat_turn()` in `practice_chat.py`**

Before the existing `generate_customer_turn()` call (line 419), check `settings.get("coached")`:
```python
if settings.get("coached") and settings.get("coach_state"):
    tree = ScenarioTree.model_validate(version_artifact)
    profile = persona_to_profile(...)
    coach_result = coached_turn(tree, profile, settings["coach_state"], req.sale_text, ...)
    customer_text, expression = coach_result.text, map_expression(coach_result.expression)
    session.settings = {**settings, "coach_state": coach_result.coach_state, ...}
else:
    # existing generate_customer_turn() logic
```

Need to load `version.artifact` at turn time — read from session settings (stored at start) or re-query `ScenarioVersion`.

- [ ] **Step 5: Run test to verify it passes**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_practice_coached_dispatch.py -v`
Expected: PASS

- [ ] **Step 6: Run full test suite to check no regressions**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/ -v --timeout=60`
Expected: All existing tests PASS

- [ ] **Step 7: Commit**

```bash
git add src/backend/services/practice_chat.py tests/test_practice_coached_dispatch.py
git commit -m "feat: dispatch coaching engine for practice sessions with approved tree"
```

---

### Task 4: Mở rộng API response với coaching data

**Files:**
- Modify: `src/backend/models/schemas.py` — Thêm optional fields vào `PracticeChatStartResponse` và `PracticeChatTurnResponse`
- Modify: `src/frontend/lib/trainee.ts` — Thêm TypeScript types tương ứng
- Test: `tests/test_practice_coached_dispatch.py` (bổ sung assertion cho response shape)

**Interfaces:**
- Consumes: `CoachResult.grade` (Task 2)
- Produces:
  - `PracticeChatTurnResponse.coach_grade`: `{ result: string, score: int, expected_text: string | null, feedback: string[] }` — Task 5 dùng trên frontend
  - `PracticeChatStartResponse.coached`: `bool` — frontend biết phiên này có coaching hay không

- [ ] **Step 1: Write the failing test — response includes coach_grade**

```python
def test_turn_response_has_coach_grade(db, trainee, coached_session):
    resp = practice_chat_turn(db, trainee, coached_session.id, PracticeChatTurnRequest(
        sale_text="Dạ anh ơi dự án này...", expected_turn_no=2))
    assert resp.coach_grade is not None
    assert resp.coach_grade["result"] in ("dat", "thieu_can_cu", "thieu_ghi_nhan", "hua_qua", "lech_huong")
    assert 0 <= resp.coach_grade["score"] <= 100
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_practice_coached_dispatch.py::test_turn_response_has_coach_grade -v`
Expected: FAIL — `coach_grade` attribute doesn't exist

- [ ] **Step 3: Add `coach_grade` field to `PracticeChatTurnResponse` schema**

In `src/backend/models/schemas.py`, add `coach_grade: dict | None = None` to `PracticeChatTurnResponse`. Add `coached: bool = False` to `PracticeChatStartResponse`. Wire the coached_turn result's grade dict into the response in `practice_chat.py`.

- [ ] **Step 4: Add TypeScript types in `src/frontend/lib/trainee.ts`**

```typescript
export type CoachGrade = {
  result: "dat" | "thieu_can_cu" | "thieu_ghi_nhan" | "hua_qua" | "lech_huong";
  score: number;
  expected_text: string | null;
  feedback: string[];
};
// Add to PracticeChatTurnResponse:
coach_grade?: CoachGrade;
// Add to PracticeChatStartResponse:
coached?: boolean;
```

- [ ] **Step 5: Run test to verify it passes**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_practice_coached_dispatch.py -v`
Expected: PASS

- [ ] **Step 6: Run frontend typecheck**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add src/backend/models/schemas.py src/frontend/lib/trainee.ts tests/test_practice_coached_dispatch.py
git commit -m "feat: extend API response with coaching grade data"
```

---

### Task 5: Frontend hiển thị coaching feedback trong PracticeRoom và CallRoom

**Files:**
- Create: `src/frontend/components/app/trainee/CoachFeedback.tsx`
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx` — hiển thị grade sau mỗi turn
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx` — hiển thị grade sau mỗi turn
- Test: Manual — start dev server, chạy 1 phiên coached, kiểm tra grade hiển thị đúng

**Interfaces:**
- Consumes: `CoachGrade` type (Task 4), `PracticeChatTurnResponse.coach_grade`
- Produces: `<CoachFeedback grade={grade} />` component — hiển thị inline dưới mỗi lượt customer

- [ ] **Step 1: Create `CoachFeedback.tsx` component**

Nhận prop `grade: CoachGrade | undefined`. Nếu `undefined` thì render `null`. Nếu có grade:
- Badge màu theo result: `dat` → `bg-ok`, `thieu_can_cu` → `bg-gold`, `hua_qua/lech_huong` → `bg-flag`
- Thanh điểm `score/100`
- `expected_text` hiển thị dưới dạng collapsible "Xem câu chuẩn"
- `feedback[]` hiển thị dưới dạng bullet list

Dùng CSS variables từ `globals.css` (ok, gold, flag), không hard-code màu.

- [ ] **Step 2: Integrate into PracticeRoom chat flow**

Trong `PracticeRoom.tsx`, sau khi nhận response từ turn API, nếu `response.coach_grade` tồn tại, render `<CoachFeedback grade={response.coach_grade} />` dưới bubble customer.

- [ ] **Step 3: Integrate into CallRoom chat flow**

Tương tự PracticeRoom. CallRoom hiển thị transcript dạng danh sách — thêm `<CoachFeedback>` dưới mỗi lượt customer có grade.

- [ ] **Step 4: Run typecheck**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: PASS

- [ ] **Step 5: Manual testing — start dev server and run a coached session**

Run: `./dev.sh`
1. Đăng nhập trainee → chọn dự án có kịch bản đã duyệt (có artifact)
2. Vào PracticeRoom → gửi 2-3 lượt → xác nhận coach grade hiển thị
3. Vào CallRoom → nói 2-3 lượt → xác nhận coach grade hiển thị
4. Thử dự án không có kịch bản → xác nhận fallback logic cũ, không crash

- [ ] **Step 6: Commit**

```bash
git add src/frontend/components/app/trainee/CoachFeedback.tsx \
        src/frontend/components/app/trainee/PracticeRoom.tsx \
        src/frontend/components/app/trainee/CallRoom.tsx
git commit -m "feat: display coaching feedback in practice and call rooms"
```

---

### Task 6: Lưu coach grade vào session turn cho reporting

**Files:**
- Modify: `src/backend/services/practice_chat.py` — lưu grade metadata vào `SessionTurn`
- Modify: `src/backend/db/models/practice.py` — thêm `coach_grade` JSONB column vào `SessionTurn` (nếu chưa có) hoặc lưu vào `PracticeSession.settings`
- Create: DB migration — `alembic revision --autogenerate -m "add coach_grade to session_turns"`
- Test: `tests/test_coached_grade_persist.py`

**Interfaces:**
- Consumes: `CoachResult.grade` (Task 2), `SessionTurn` model
- Produces: `SessionTurn` rows có `coach_grade` dict — pipeline báo cáo và lead review dùng

- [ ] **Step 1: Evaluate storage approach**

Kiểm tra `SessionTurn` model hiện có field nào chứa metadata không. Nếu đã có JSONB field phù hợp, dùng nó. Nếu không, cân nhắc:
- Option A: Thêm `coach_grade: JSONB` column vào `SessionTurn` — clean nhưng cần migration
- Option B: Lưu grade dict vào `PracticeSession.settings["grades"][turn_no]` — không cần migration

Chọn Option B trước để giảm migration risk; Option A là enhancement sau.

- [ ] **Step 2: Write the failing test**

```python
def test_coach_grades_persisted_in_settings(db, trainee, coached_session):
    practice_chat_turn(db, trainee, coached_session.id, PracticeChatTurnRequest(
        sale_text="Dạ anh ơi...", expected_turn_no=2))
    session = db.get(PracticeSession, coached_session.id)
    grades = session.settings.get("coach_grades", {})
    assert "2" in grades  # sale turn_no as key
    assert grades["2"]["score"] >= 0
```

- [ ] **Step 3: Implement grade persistence in `practice_chat_turn()`**

After getting `coach_result` from `coached_turn()`, store grade in session settings:
```python
if coach_result and coach_result.grade:
    grades = settings.get("coach_grades", {})
    grades[str(sale_turn_no)] = coach_result.grade
    session.settings = {**settings, "coach_grades": grades, "coach_state": coach_result.coach_state}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_coached_grade_persist.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/backend/services/practice_chat.py tests/test_coached_grade_persist.py
git commit -m "feat: persist coaching grades in session settings for reporting"
```

---

### Task 7: Cập nhật STATUS.md và chạy kiểm tra tổng thể

**Files:**
- Modify: `docs/STATUS.md`

**Interfaces:**
- Consumes: kết quả test từ Task 1–6

- [ ] **Step 1: Run full backend test suite**

Run: `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/ -v --timeout=120`
Expected: All PASS

- [ ] **Step 2: Run frontend typecheck**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: PASS

- [ ] **Step 3: Run ruff linting**

Run: `ruff check src tests`
Expected: No new errors

- [ ] **Step 4: Update STATUS.md**

Thêm mục vào **Thay đổi gần đây**:
```
- 2026-10-xx: Tích hợp coaching engine vào phòng luyện — AI khách đi theo cây kịch bản, chấm điểm từng lượt. Backend test PASS, typecheck PASS.
```

Di chuyển "Phòng luyện tập" từ **Đang mô phỏng** sang **Đã hoạt động** (mục coaching).

- [ ] **Step 5: Commit**

```bash
git add docs/STATUS.md
git commit -m "docs: update STATUS.md with coaching engine integration"
```
