# Bản đồ gộp bài DealMind

> Đối chiếu ngày 2026-10-01. Phạm vi: xác định bài đã có, phần đã gộp, mối nối còn
> thiếu và cách nghiệm thu sau merge PR #15. Task cập nhật bản đồ không sửa code nghiệp vụ.

## 1. Baseline và kết luận

- Checkout lúc chốt báo cáo: `feat/combine-all-the-feats`, HEAD
  `d180105cdeac7cdd651dc6f9db85e83b336f3cd3`; trùng tip `dev` và `origin/dev`.
  Đây là merge PR #15, ghép baseline `5e45253` với bài SalesLLM `c5c5e4c`.
- Dùng các Git ref có sẵn trên máy; chưa fetch nên không khẳng định đây là phiên bản
  mới nhất trên server. Đối chiếu lại ref trước khi gộp thực tế.
- Thay đổi có sẵn trước task: `.gitignore` đã sửa; bản đồ này và `external/` chưa track.
  Không đưa các thay đổi này vào bài gộp khi chưa xác định nguồn và mục đích.
- Repo ngoài `external/Benchmarking-LLM-Realistic-Selling-Skill` có Git riêng,
  HEAD `782c0d22db7c931166e05c163c964b925119376c`, working tree clean.

**SalesLLM đã gộp vào baseline; 68 test SalesLLM/scenario đạt với mock. Ưu tiên
tiếp theo là xử lý khoảng trống runtime đã xác định và nghiệm thu các mối nối.**
Ruff còn 71 lỗi; chưa chạy benchmark model thật hoặc nghiệm thu end-to-end.
Khoảng trống của luồng học viên
không đồng nghĩa còn một branch chứa sẵn toàn bộ phần đó: phải xác nhận bài bàn giao
trước khi nhận thành việc viết mới.

## 2. Nguồn bài và mức độ đã gộp

“Commit riêng” là số commit bên nguồn chưa nằm trong lịch sử `dev`, đo bằng
`git rev-list --left-right --count dev...<ref>`. Ancestor chứng minh lịch sử đã gộp;
code và test mới chứng minh hành vi còn hoạt động. Số commit riêng không đồng nghĩa
còn code chưa gộp: cần đối chiếu thêm tree/diff trực tiếp giữa hai tip.

| Nguồn / tip | Commit riêng | Kết quả đối chiếu | Hành động |
| --- | ---: | --- | --- |
| `feat/create-document-and-config-docker` / `3cb9cb6` | 0 | Ancestor của `dev`; Docker, tài liệu mẫu và cấu hình đã có. `dev.sh` hiện dùng Docker cho DB/Ollama, backend chạy `.venv`. | Giữ cách chạy hiện tại; kiểm tra môi trường, không đưa script cũ đè lên. |
| `feat/build-RAG-and-testing` / `1edd405` | 0 | Ancestor; RAG, fact-check và kiểm thử có trong `src/backend/services/` và `tests/test_rag.py`. | Không merge lại. |
| `feat/integrate-fact-check-into-api` / `f557015` | 0 | Ancestor; API fact-check và proxy frontend đã có. Remote cùng tên ở `c7f397f` cũng là ancestor. | Kiểm tra project/tenant/citation xuyên qua hai phía. |
| `Agent` / `3651c56` | 0 | Đã gộp qua `28ef85a`; chứa bài cây kịch bản, persona, voice và tích hợp backend chung. Code đầu tiên của cây/persona ở `ad401a9`. | Tái sử dụng `src/scenario/`, `src/api/`, `src/services/` đang có. |
| `feat/build-perona-engine` / `8742183` | 0 | Ref này đang trỏ vào baseline cũ, không phải nơi chứa bản Persona Engine mới. Engine hiện tại đến từ bài `Agent`. | Không lấy tên branch làm bằng chứng bàn giao persona. |
| `feat/integrate-voice-and-tree-generator-into-main-app` / `6e25c44` | 0 | Đã gộp qua `8a583e4`; xưởng lead và test proxy đã có. | Nghiệm thu luồng đang có, không dựng xưởng thứ hai. |
| `feat/apply-RAG-into-tree-generator` / `ab3a4b2` | 0 | Ancestor; tip là sửa script dev. API dựng cây hiện nhận văn bản/claim trực tiếp, không gọi `rag.search`. | Ghi mối nối RAG → nguồn văn bản của cây là chưa có, không suy ra đã nối từ tên branch. |
| `pr-5` / `905c83b` | 0 | Ancestor; phần trợ giúp hội thoại đã nằm trong lịch sử. Hai phòng trainee hiện vẫn sử dụng dữ liệu demo. | Đối chiếu UI hiện tại, không phục hồi nguyên màn cũ. |
| `origin/feat/use-Sale-LLM` / `c5c5e4c` | **0** | Đã gộp qua PR #15 (`d180105`); nguồn là ancestor của `dev`. 14 file đã có: 6 file `eval/salesllm/`, 4 file dữ liệu/kết quả, 3 file runtime và 1 file test. Payload SalesLLM trong HEAD không đổi so với nguồn. | Không merge lại; nghiệm thu runtime/eval và xử lý finding ở mục 5. |
| `feat/use-Sale-LLM` local / `a54335c` | 1 merge commit | `dev...feat/use-Sale-LLM` là `1/1`; commit riêng chỉ merge `dev` vào branch. `git diff dev feat/use-Sale-LLM` rỗng: hai tip có cùng nội dung file. | Không coi merge commit riêng là implementation còn thiếu. Triple-dot diff có nhiều merge-base và có thể hiển thị lại payload đã gộp; dùng direct diff và ancestry để kết luận. |
| `origin/feat/guarails` / `c607159` | 4 | Hai merge commit, một cập nhật WORKLOG và một sửa `.gitignore`. Diff từ merge-base chỉ có `.gitignore`, `WORKLOG.md`; không có implementation guardrail. | Yêu cầu nguồn bàn giao nếu guardrail là phần phải gộp; không ghi là tính năng đã triển khai. |
| `origin/main` / `37d067f` | 6 | `git cherry` cho thấy 4 patch tương đương đã có: RAG, schema DB, landing copy, từ điển dữ liệu. Hai patch còn lại là ping và script dev cũ; ping đã có cùng hành vi, script đã được thay bằng luồng mới. | Đối chiếu theo hành vi/diff; không merge toàn bộ chỉ vì thấy 6 commit khác SHA. `.dockerignore` hiện khớp. |
| `main` local / `8742183` | 0 | Local main cũ hơn remote main. | Không dùng local main để kết luận tình trạng server. |
| `fix/fix-codex-log` / `ba94cc3` | 0 | Ancestor; công cụ ghi log đã có. | Không phải phần nghiệp vụ cần ghép thêm. |

## 3. Module đang có và nơi sử dụng

| Phần bài | Nguồn code hiện tại | Đầu vào → đầu ra | Caller / nơi đã nối |
| --- | --- | --- | --- |
| RAG | [rag.py](../src/backend/services/rag.py), [rag_cli.py](../src/backend/rag_cli.py) | Markdown có front matter → chunk/embedding/pgvector; tìm theo tenant, project, ngày hiệu lực. | CLI ingest/search/eval và service fact-check. |
| Fact-check | [fact_check.py](../src/backend/services/fact_check.py), [routes.py](../src/backend/api/routes.py) | `project_id`, `session_date`, `claim`; tenant từ API key → verdict và citation của chunk đã truy xuất. | [Proxy frontend](../src/frontend/app/api/fact-check/route.ts) → [PracticeRoom](../src/frontend/components/app/trainee/PracticeRoom.tsx). Chưa ghi kết quả vào phiên DB. |
| Dựng/duyệt cây | [generator.py](../src/scenario/generator.py), [metrics.py](../src/scenario/metrics.py), [scenario.py](../src/api/scenario.py) | Văn bản → claim có `source_span` → `ScenarioTree`, báo cáo cổng đo, phiên bản. | `web/scenario/index.html`; lead mở qua [ScenarioStudio](../src/frontend/components/app/lead/ScenarioStudio.tsx) và proxy `/api/scenario-studio/`. |
| Persona và chấm lượt | [personas.py](../src/scenario/personas.py), [coach.py](../src/scenario/coach.py), [policy.py](../src/scenario/policy.py) | Cây được phép chạy + profile + câu sale → grade, routing, câu khách, state, kết quả phiên. | `/api/scenario/coach/start`, `/turn`, `/turn_audio`; lưu JSON bằng [store.py](../src/scenario/store.py). |
| Voice | [voice.py](../src/api/voice.py), [turns.py](../src/api/turns.py), [turn_pipeline.py](../src/services/turn_pipeline.py) | Audio → ASR; text → TTS; audio + `ClientMetrics` → `FusedTurnData`. | Xưởng gọi coach/turn_audio; phòng gọi trainee gọi proxy STT/TTS riêng. Pipeline fused-turn là một đường API khác. |
| Phiên học viên và quản lý | [trainee.py](../src/backend/services/trainee.py), [lead.py](../src/backend/services/lead.py), [model practice](../src/backend/db/models/practice.py) | Người đăng nhập + kịch bản DB → phiên/lượt; điểm đã có → báo cáo, duyệt, góp ý, chứng nhận. | Server action và các trang admin/lead/trainee. API lưu phiên đã có, hai phòng luyện chưa gọi. Điểm ban đầu từ `demo_practice`. |
| SalesLLM đã thích ứng cho DealMind | [converter](../eval/salesllm/scenario_converter.py), [adapter](../eval/salesllm/client_adapter.py), [runner](../eval/salesllm/run_benchmark.py), [dual scorer](../eval/salesllm/dual_scorer.py), [role detector](../eval/salesllm/role_inversion_eval.py), đã có trong HEAD. | Tree/profile → dataset JSONL → mô phỏng LLM sale/LLM khách → transcript, điểm kép, chỉ số đảo vai. | CLI eval riêng; chưa có caller từ API hoặc phòng trainee. Runtime persona thêm `difficulty`, `buy_inclination`, prompt xuất SalesLLM; coach thêm fallback chống đảo vai. |
| SalesLLM gốc | `external/Benchmarking-LLM-Realistic-Selling-Skill/salesllm/` | JSONL với prompt sale/khách → hội thoại và kết quả benchmark; CLI gốc hỗ trợ `zh`, `en`. | Repo tham khảo riêng. Các script chấm có tải model/thực thi ở mức module; không import trực tiếp vào FastAPI. |

## 4. Contract tại các mối nối

| Mối nối | Contract hiện có | Khoảng trống / quyết định cần chốt |
| --- | --- | --- |
| Tài liệu → cây | `/api/scenario/extract`: `document`, `doc_name`, `project_id`; `/build`: `claims`, `project_id`, `title`, `taxonomy`, `documents`, `max_repairs`. | Không có adapter lấy tài liệu từ kho RAG. Với bản gộp demo có thể dùng đúng văn bản đầu vào đã có; nếu bắt buộc lấy từ RAG thì cần xác định nguồn bài adapter. |
| Cây → persona | `/coach/start`: `project_id`, `version` tùy chọn, `profile` hoặc tham số ma trận/seed. Chỉ chạy bản qua cổng đo hoặc được lead duyệt. | Giữ nguyên version và profile trong suốt phiên; không lấy bản mới nhất chưa được phép chạy. |
| Sale → AI khách | `/coach/turn`: `project_id`, `session_id` dạng chuỗi, `sale_text`; phản hồi có `trace`, `customer_text`, `done`, `outcome`, `tree_version`. | Người thật là sale, AI là khách. `PracticeRoom` chưa gọi API này. Route proxy xưởng hiện dành cho lead; không mặc định cấp trainee quyền xưởng. |
| Persona JSON → phiên DB | Xưởng có session ID chuỗi và tree version dạng tên file. API `/api/v1/trainee/practice-sessions` trả ID số; `ScenarioVersion` DB dùng UUID. | Chưa có ánh xạ hai loại phiên/phiên bản. API mở phiên DB hiện tự chọn kịch bản live của project; không nhận scenario/version cụ thể. Phải bảo đảm phiên DB và AI dùng cùng một cây. |
| Profile → chân dung DB | Xưởng dùng `CustomerProfile.spec()` với các mã ma trận; API mở phiên DB nhận `persona_id` UUID từ `customer_personas`. | Chưa có ánh xạ UUID sang profile ma trận. Không coi hai trường này là cùng một định danh. |
| Transcript → lưu lượt | API DB nhận `speaker=customer\|sale`, `text`, `hint_level`, `started_ms`, `duration_ms`, `interrupted`; trả `turn_no`. | Xưởng dùng history `khach\|sale`; SalesLLM dùng `user\|assistant` với **user=khách**, **assistant=sale**. Chuẩn hóa vai rõ ràng. API lượt DB chưa nhận `node_key`/`edge_key` dù model có cột đó. |
| Fact-check → dữ liệu phiên | Backend trả `CORRECT`, `INCORRECT`, `NOT_FOUND`, `UNVERIFIABLE`; kết luận đúng/sai phải có chunk đã truy xuất. | Chưa có caller lưu `fact_checks` cho phiên thật. Không lấy verdict do browser gửi làm kết quả tin cậy. Proxy text đang cố định `AN_PHUC_RIVERSIDE`, xưởng dùng project riêng. |
| Chấm lượt → báo cáo 4 trục | Grade của xưởng là điểm một lượt 0–100 và nhận xét; báo cáo DB cần `rubric_id`, tổng, 4 trục `need/objection/close/attitude`, bằng chứng theo lượt. | Không có pipeline biến grade thành điểm 4 trục. Đây là phần thiếu bàn giao nếu nhiệm vụ chỉ gộp bài; không tự viết thuật toán quy đổi. |
| SalesLLM → eval | Runner đã merge hỗ trợ `vi/en/zh`, transcript `user/assistant`; `DualScorer` trả quality 0–10, intent `A/B/C/X/F`, điểm tổng và lý do. | Điểm kép không tương đương rubric 4 trục. Giữ kết quả benchmark trong eval; không nhân 10 rồi ghi thành điểm chính thức học viên. |
| Voice → coach | `/coach/turn_audio`: multipart audio + project/session → ElevenLabs → cùng `_coach_turn` của text. | `/api/sessions/{id}/turns` fused-turn và `/api/v1/trainee/practice-sessions/{id}/turns` là hai contract khác. Không thay URL cho nhau chỉ vì đều tên “turns”. |

## 5. SalesLLM: phần đã gộp và điểm phải kiểm tra

**Cập nhật sau ổn định PR #15:** thiếu `routing.raw`, điểm mặc định khi judge lỗi
và 71 lỗi Ruff ghi dưới đây là finding ở snapshot merge ban đầu; đã xử lý trong
working tree. Kết thúc đọc lời khách tại `_customer_node`, không đọc lời sale.
109 test đạt; Gemini thật đã chạy phiên text 2 lượt và benchmark 1 mẫu/2 vòng
trên cây `20260930-133049-fbc1`. Xem
[bằng chứng nghiệm thu](../eval/results/pr15_stabilization/REPORT.md).
Extract/build cây mới bằng model thật, voice và các mối nối trainee/DB/4 trục
vẫn nằm ngoài lần nghiệm thu này.

Nguồn đã merge là commit DealMind `c5c5e4c` qua PR #15, không phải toàn repo upstream.
Checkout hiện có converter, adapter cấu hình, runner, dual scorer, detector và test;
ba file runtime cùng thay đổi là `coach.py`, `personas.py`, `policy.py`. Merge giữ
nguyên payload nguồn, nên các finding trước merge vẫn cần xử lý.

- Converter dùng `ScenarioTree` + `CustomerProfile.to_salesllm_prompt()`, chọn tối đa
  10 claim đã duyệt làm thông tin sản phẩm. Export mặc định lấy cây mới nhất trong
  kho, không gọi `latest_runnable_version`: cần chốt version/báo cáo khi dùng làm
  bằng chứng và không coi dataset này chứa toàn bộ tài liệu RAG.
- **Điểm nối chưa đúng trong code đã merge:** `policy.decide()` đọc
  `routing.get("raw")` để phát hiện kết thúc tự nhiên, nhưng `route_sale_reply()`
  và `_route_node()` không trả/bổ sung `raw`. Test mới chỉ kiểm regex, chưa kiểm
  đường chạy graph. Nhánh `tu_choi_som` chưa nhận được văn bản qua routing ở luồng
  coach hiện tại; chốt tín hiệu cần đọc từ lời khách hay lời sale trước khi sửa.
  Runner benchmark có đường riêng: regex kiểm `user_reply` của AI khách trực tiếp.
- `_customer_node()` có fallback mới sang cạnh bất kỳ của cây khi không tìm được
  edge. Review cùng `customer_speak()` để giữ đúng tập candidate, câu khách, topic
  và nút sẽ được chấm; không coi thay đổi runtime là vô hại chỉ vì runner nằm ở eval.
- `DualScorer` trả điểm mặc định `5` hoặc intent `C` khi lời gọi judge lỗi.
  Báo cáo nghiệm thu phải nhận diện các lý do lỗi đó, không tính thành kết quả AI
  hợp lệ. Khi chưa có checkpoint BERT, dùng LLM fallback đã có trong bài; không
  tự tải/train model hoặc thêm dependency cho một lần gộp.
- Test `tests/test_salesllm_integration.py` có 5 test: mapping profile,
  regex kết thúc, đảo vai, converter, scorer với mock. **Đã chạy trên bản merge:**
  cùng runtime/graph/API scenario, tổng **68/68 test đạt**. Test đạt không chứng minh
  natural termination trong graph hoặc model thật hoạt động.
  File kết quả nguồn là ví dụ benchmark, không phải phép đo kappa/calibration
  hoặc bằng chứng điểm học viên đã hoạt động.
- Ruff trên `src tests eval/salesllm` còn **71 lỗi** ở module eval mới, test mới
  và `coach.py` (import/type annotation, import thừa, f-string thừa, tên biến).
  Đây là lỗi của code đã merge; task cập nhật bản đồ không sửa chúng.

## 6. Thứ tự xử lý và nghiệm thu sau merge

| Bước | Việc làm | Dependency | Điều kiện xong |
| --- | --- | --- | --- |
| 1 | SalesLLM đã merge; xử lý thiếu `routing.raw`, review fallback edge/chống đảo vai và các lỗi Ruff. Giữ eval tách khỏi điểm học viên. | HEAD `d180105`; finding cụ thể ở mục 5. | 68 test hiện đạt; còn cần kiểm tra đường graph cho hành vi được sửa và Ruff đạt. Không cần repo external ở runtime nếu dùng dataset xuất từ project. |
| 2 | Nghiệm thu một phiên **text trong xưởng đang có**: văn bản → claim → cây → cổng đo/duyệt → persona → vài lượt sale → kết thúc → đọc lại JSON. Dùng một project/version nhất quán. | Bước 1 nếu kiểm cả thay đổi persona/policy mới; cấu hình model khả dụng. | Có transcript, grade từng lượt, đúng vai và đúng version; phân biệt model thật với mock. |
| 3 | Chạy benchmark trên dataset xuất từ project của bước 2 bằng runner đã merge. | Bước 1–2. | Kết quả có transcript, quality/intent, phát hiện đảo vai; API lỗi không được báo thành eval đạt. |
| 4 | Đối chiếu các đầu nối tới frontend trainee/DB và RAG trong mục 4 với nguồn bàn giao của nhóm. Tái sử dụng API/UI có sẵn nếu nguồn nối đã có. | Bước 2; nguồn adapter, mapping version/persona và scorer 4 trục nếu thuộc phạm vi bài gộp. | Có nguồn cụ thể hoặc ghi rõ thiếu bàn giao. Luồng DB kết thúc hiện có thể hợp lệ với trạng thái “chưa chấm”; không dựng điểm giả cho đủ màn. |
| 5 | Ghép/kiểm tra voice bằng STT/TTS và coach/turn_audio đã có, sau khi text ổn; chạy lại kiểm tra bị ảnh hưởng và cập nhật STATUS theo kết quả thực. | Bước 2; dịch vụ voice khả dụng. | Micro thật → transcript → cùng luồng coach text; lỗi voice hiện rõ; không coi chỉ số Web Audio là điểm 4 trục. |

**Phạm vi demo gộp được từ bài hiện có:** xưởng lead text/voice + RAG/fact-check
độc lập + benchmark SalesLLM đã có code, còn cần nghiệm thu model thật. Luồng trainee → AI → DB →
điểm 4 trục → lead duyệt vẫn có các mối nối thiếu; chưa tìm thấy bài hoàn chỉnh cho
chúng trong các ref đã kiểm. Xác nhận nguồn bàn giao trước khi mở rộng phạm vi.

## 7. Lệnh kiểm chứng và bằng chứng

Đối chiếu nguồn, không thay đổi checkout:

```powershell
git rev-parse HEAD
git rev-list --left-right --count dev...feat/use-Sale-LLM
git rev-list --left-right --count dev...origin/feat/use-Sale-LLM
git merge-base --is-ancestor c5c5e4c dev
git cherry dev feat/use-Sale-LLM
git diff --name-status dev feat/use-Sale-LLM
git diff --name-status HEAD^1 HEAD
git diff HEAD^1 HEAD -- src/scenario/coach.py src/scenario/personas.py src/scenario/policy.py
git diff --name-status dev...origin/feat/guarails
git cherry dev origin/main
```

Kiểm tra đã chạy trên HEAD sau merge; các test này dùng mock, không phải eval
model thật. Kết quả: pytest **68 passed**, Ruff **71 lỗi**:

```powershell
$env:PYTHONPATH = 'src'
./.venv/Scripts/python.exe -m pytest tests/test_salesllm_integration.py tests/test_scenario_runtime.py tests/test_scenario_graph.py tests/test_scenario_api.py -q
./.venv/Scripts/ruff.exe check src tests eval/salesllm
```

Nếu có sửa kết nối frontend, chạy trong `src/frontend`:

```powershell
node.exe --test tests/scenario-studio.test.mjs
npm.cmd run typecheck -- --incremental false
npm.cmd run build
```

Smoke test có model thật sau khi cấu hình server và có project trong kho. Lệnh
sau gọi API model có chi phí, không chạy trong task cập nhật bản đồ này:

```powershell
./.venv/Scripts/python.exe -m eval.salesllm.run_benchmark --project_id demo --language vi --max_samples 1 --max_rounds 2
```

Khi nối DB, cần Postgres ở migration head rồi chạy test trainee/lead/auth và schema;
test skip không chứng minh tích hợp đạt. Kiểm tra thêm runtime lưu/đọc lại phiên và
đúng tenant; không dùng seed demo thay bằng chứng một phiên vừa luyện.

**Bằng chứng hiện có:**

- Task cập nhật này xác minh PR #15 đã merge trên `d180105`, nguồn SalesLLM là
  ancestor, local branch cùng nội dung file với `dev`, và truy vết lại caller.
  Pytest SalesLLM/runtime/graph/API scenario: **68 passed**; Ruff: **71 lỗi**.
  Chưa chạy benchmark/model thật, test DB hoặc frontend trong lượt cập nhật này.
- Bằng chứng lịch sử **trước merge**, tại baseline `5e45253`: Ruff, frontend
  typecheck/build và 6/6 test proxy. Pytest backend: 172 đạt, 49 skip, 1 lỗi timeout
  kết nối Postgres. Chưa xác minh lại luồng DB trong môi trường kiểm tra.
- [Bằng chứng tích hợp xưởng đã lưu](../eval/results/scenario_frontend_integration.txt)
  ghi extract model thật được 9 claim; lần build cây trả 503 sau 600 giây. Không
  coi lần này là sinh cây end-to-end thành công.
- Antigravity từng phân tích độc lập phần SalesLLM ở baseline **trước merge**
  `5e45253` và external commit `782c0d2`. Codex đã kiểm lại các kết luận;
  fingerprint root và trạng thái external không đổi sau task. Đây là phân tích nguồn,
  không phải review diff cuối ở `d180105` hoặc xác nhận nghiệm thu sau merge.

[STATUS.md](../STATUS.md) được cập nhật trạng thái SalesLLM đã merge và kết quả kiểm
tra trên HEAD này. Hai phòng luyện vẫn chưa gọi API lưu phiên và chưa có pipeline
điểm 4 trục; không coi việc merge benchmark là hoàn tất các mối nối đó.
