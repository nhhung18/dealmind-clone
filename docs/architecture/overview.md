# Kiến trúc DealMind

Đối chiếu source ngày **18/10/2026**, baseline `15e14ce`. Tài liệu mô tả kiến trúc
trong checkout; cấu hình và phiên bản máy chủ cần xác minh riêng khi deploy.
[Sơ đồ Mermaid](diagrams.md) và [bản HTML](diagrams/architecture.html)
cùng mô tả hệ thống này. [STATUS](../STATUS.md) ghi mức độ kiểm chứng/giới hạn.

## 1. Tổng quan và ranh giới

DealMind dùng Next.js 15/React 19 làm giao diện và BFF, FastAPI làm API nghiệp vụ,
PostgreSQL 16/pgvector lưu dữ liệu và vector, MinIO lưu tài liệu/ghi âm. Trình duyệt
gọi nghiệp vụ qua Next.js; khóa provider ở backend, Bearer backend được Next.js
đọc từ cookie phiên và dùng ở server. Các tài nguyên/avatar phía client có luồng
media riêng, không phải lý do đưa khóa server xuống trình duyệt.

```mermaid
flowchart LR
    Browser["Trình duyệt<br/>4 vai trò"] --> Caddy["Caddy HTTPS<br/>VM production"]
    Caddy --> Next["Next.js<br/>RSC, Server Actions, BFF"]
    Next -->|"Bearer của người dùng"| API["FastAPI<br/>Router và service"]
    Internal["Client tích hợp nội bộ"] -->|"X-API-Key"| KeyAPI["API fact-check nội bộ"]
    KeyAPI --> API
    API --> DB[("PostgreSQL 16<br/>pgvector, nghiệp vụ, platform_jobs")]
    API --> MinIO[("MinIO<br/>tài liệu và ghi âm")]
    API --> LLM["OpenAI / Gemini<br/>theo cấu hình tác vụ"]
    API --> Voice["ElevenLabs STT/TTS<br/>TTS có lựa chọn provider"]
    API -. "metadata kỹ thuật" .-> LF["Langfuse Cloud"]
```

Nguồn: [main.py](../src/backend/main.py), [deploy compose](../deploy/vm/docker-compose.yml),
[roles.ts](../src/frontend/lib/roles.ts), [ai_tracing.py](../src/backend/services/ai_tracing.py).

## 2. Frontend, phiên đăng nhập và BFF

| Vai trò | Khu vực | Trách nhiệm |
|---|---|---|
| `trainee` | `/trainee` | Luyện chat/voice, xem báo cáo, góp ý, tiến độ. |
| `lead` | `/lead` | Quản lý nhóm, tài liệu/kịch bản, giao bài, thẩm định. |
| `company_admin` | `/cong-ty` | Tài khoản, đội nhóm, dự án, tài liệu, rubric và cấu hình của công ty. |
| `admin` | `/admin` | Công ty/gói, usage/chi phí, vận hành và tracing theo quyền platform. |

Cookie **`dm_session`** chứa email, tên, role, token backend và hạn dùng; ký
HMAC-SHA256, không phải mã hóa payload. Cookie HTTP-only được đặt bởi server action.
Middleware kiểm chữ ký/role và điều hướng; layout gọi `/api/v1/auth/me` kiểm phiên
còn hiệu lực. Backend mới là nơi quyết định quyền cuối cùng của mọi thao tác.
Không có tự đăng ký: platform cấp company admin, company admin cấp lead/sale.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant N as Next.js server
    participant A as FastAPI
    participant D as PostgreSQL
    B->>N: Server Action đăng nhập
    N->>A: POST /api/v1/auth/login
    A->>D: Kiểm mật khẩu scrypt, lưu hash token SHA-256
    A-->>N: Token backend và hồ sơ
    N-->>B: Set-Cookie dm_session, HttpOnly, ký HMAC
    B->>N: Gọi BFF với cookie same-origin
    N->>A: Authorization Bearer token backend
    A->>D: Kiểm phiên, role và tenant/quyền dự án
    A-->>N: Kết quả nghiệp vụ
    N-->>B: Dữ liệu theo quyền
```

Các BFF tiêu biểu:

- `/api/practice-chat/*` gọi API trainee có Bearer; xử lý phiên/lượt/end/briefing.
- `/api/fact-check` gọi **`/api/v1/trainee/fact-check`** với Bearer của sale,
  tenant từ tài khoản và dự án phải được phân quyền. Không dùng tenant API key thay
  người dùng. API `/api/v1/fact-check` dùng `X-API-Key` là đường tích hợp riêng.
- `/api/project-documents/*`, `/api/admin-documents/*`, `/api/admin-rubric/*`,
  `/api/scenario-studio/*` kiểm quyền/allowlist và proxy tới backend.
- `/api/voice/*`, `/api/session-audio/*`, `/api/avatar-sessions/*` phục vụ media.
- `/api/ping` kiểm kết nối/phiên bản; `/api/ready` kiểm readiness.

Các proxy media/phòng luyện/xưởng có guard production tùy route; bản demo VM đặt
`DEALMIND_OPEN_ALL_FEATURES=1`. Cờ này không thay kiểm quyền backend. Request ghi
qua BFF có kiểm origin theo từng route; không mô tả mọi API như cùng dùng một key.

Nguồn: [session.ts](../src/frontend/lib/session.ts),
[session.server.ts](../src/frontend/lib/session.server.ts),
[auth actions](../src/frontend/app/actions/auth.ts),
[fact-check BFF](../src/frontend/app/api/fact-check/route.ts).

## 3. Backend và các luồng AI

Router FastAPI gọi service nghiệp vụ; SQLAlchemy model và Alembic là nguồn sự thật
schema. Backend còn có các route legacy/demo và agent mẫu; không đồng nhất chúng
với phòng luyện trainee lưu DB.

| Nhóm | Đường dẫn chính | Xác thực / chức năng |
|---|---|---|
| Auth | `/api/v1/auth/login`, `/logout`, `/me` | Đăng nhập/thu hồi/kiểm phiên. |
| Công ty | `/api/v1/admin/users`, `/api/v1/admin/*` | Company admin theo tenant. |
| Platform | `/api/v1/platform/*` và router tracing | Admin platform theo quyền; metadata vận hành. |
| Lead | `/api/v1/lead/*` | Nhóm, bài luyện, thẩm định và góp ý. |
| Trainee | `/api/v1/trainee/practice-chat/start`, `/{id}/turn`, `/{id}/end` | Phiên chat/voice, cây/rubric ghim, hậu kiểm nền. |
| Fact-check | `/api/v1/trainee/fact-check` | Bearer trainee, kiểm quyền dự án. |
| Fact-check nội bộ | `/api/v1/fact-check` | Tenant từ `X-API-Key`, không nhận tenant từ body. |
| Xưởng/coach | `/api/scenario/*` | Trích claim, build/job, kho cây và coach riêng; qua proxy xưởng khi dùng UI. |
| Media | `/api/voice/*`, route turns và audio | STT/TTS, ghi âm/phát lại, camera theo consent/quyền. |

### Hội thoại và hậu kiểm là hai luồng logic

Đây không phải hai process OS hay hai graph LangGraph đã compile:

| | Hội thoại khi Sale chờ | Hậu kiểm sau kết thúc |
|---|---|---|
| Service | `practice_chat.py`, `practice_scenario.py`, `cheat_sheet.py` | `evaluation.py`, `scoring.py`, `platform_jobs.py` |
| Đầu vào | Cây đã duyệt và rubric ghim, persona, lịch sử, tờ phao | Transcript đã lưu, cây/rubric ghim, tài liệu hiệu lực |
| AI | Sinh khách và chọn nhánh hợp lệ; tối đa một lần sinh lại khi sai vai | Classifier, RAG fact-check, kiểm khả năng đánh giá tiêu chí và grader |
| Đầu ra | Lưu cặp lượt, biểu cảm, đường đi cây và hint guided | Fact-check có nguồn, điểm tiêu chí/lượt, bằng chứng, cờ và hàng duyệt |

Mở phiên lưu snapshot cây/rubric và tờ phao; phiên mới chờ Sale mở lời ở nút gốc,
`customer=null`. Tờ phao tối đa 8.000 ký tự, dựng bằng code từ claim/tài liệu phù hợp,
không gọi model. Mỗi lượt không chạy lại RAG fact-check. Phản ứng của khách theo tờ
phao là hội thoại; kết luận đúng/sai có nguồn được tạo ở hậu kiểm. Đây là giới hạn
độ phủ có chủ đích, không phải bảo đảm khách không thể phát ngôn sai.

Job được tạo và commit vào **`platform_jobs` trước khi dispatch**. Khóa advisory
chống tạo job active trùng tenant/kind/target; worker thread claim bằng UPDATE có
điều kiện queued → running, lease 5 phút và heartbeat mỗi 30 giây. Recovery xếp lại
job queued; job running hết lease chuyển failed, cần retry rõ ràng. `recover_pending`
chỉ nhận phiên legacy chưa có job. Lifespan recovery lúc startup và mỗi 60 giây.

Thực thi hiện ở thread pool trong API: scoring 2 thread, index 1 thread;
trong một phiên tối đa 4 lượt Sale fact-check song song. Có job bền và cơ chế claim
trong DB, nhưng chưa có service worker/broker riêng hoặc benchmark tải đa instance.
Không mô tả job running bị gián đoạn như tự động gọi AI lại.

LangGraph thật nằm ở [coach riêng](../src/scenario/coach.py) và
[agent mẫu](../src/backend/agents/graph.py). Đường `/chat` mẫu không phải luồng
huấn luyện trainee hoàn chỉnh; các hình Mermaid về practice là sơ đồ service.

### Dựng cây và hint

Từ 2026-10-18, `src/scenario/tree_builder.py` dựng node, nhánh, đường kết thúc và slot
dữ kiện bằng code từ claim đã duyệt, còn hiệu lực, đúng dự án. Cây lưu `taxonomy` theo
phạm vi có căn cứ; cây cũ không có trường này vẫn dùng taxonomy truyền vào. AI chỉ viết
câu hỏi và câu khách vặn lại theo lô tối đa 4 intent, tối đa 3 lời gọi đồng thời, với JSON
schema chặt cho OpenAI. Luồng giữ nguyên tenant/actor context khi chạy song song.
Lời thoại không hợp lệ được thử lại riêng; lỗi API dùng mẫu chuẩn và báo rõ trong kết quả.
Client dựng cây có timeout 90 giây, không retry mạng tự động; không đổi client hội thoại.
Mọi cây trả thành công phải qua đủ 19 chỉ số. Job nền lưu bản nháp; xưởng tự mở kết quả
mới khi không có sửa đổi chưa lưu. Lead vẫn duyệt/công bố riêng trước khi trainee dùng.

`practice-chat/start` và `/turn` trả thêm `hint` chỉ cho phiên `mode=guided` còn
lượt Sale tiếp theo. Hint gồm `version_id`, `node_key`, `for_turn_no`, `title`,
`text`, `level`, lấy từ snapshot cây của phiên, tách khỏi prompt khách. Placeholder
claim chưa đối chiếu không được tự điền; thay bằng nhắc kiểm tài liệu ở mức 1.
Frontend gọi thoại mở `CallRoom` từ thiết lập với lựa chọn/chế độ qua props;
link trực tiếp vẫn đọc `practice_mode` (khác `mode=voice` của URL). Cả hai dùng
cùng hộp thoại đồng ý trước khi xin micro và tạo phiên. Phòng gọi
hiện hint sau 4 giây chờ Sale và gửi mức đã hiện trong `hint_level` của lượt nói.
Retry dựng lại hint từ nút/nhánh đã lưu của đúng lượt, không lấy nút của lượt mới hơn.

## 4. RAG, tài liệu và fact-check

Kho tri thức sản phẩm nhận **PDF có chữ, TXT, MD/Markdown**; không nhận DOCX/XLSX
ở luồng upload này. PDF scan cần OCR trước, hiện không có OCR tích hợp. File gốc
được lưu MinIO; bản Markdown chuẩn hóa có metadata được dùng để lập chỉ mục. CLI
`rag_cli ingest` nạp Markdown có front matter từ đĩa là một đường vào khác.

```mermaid
flowchart LR
    Upload["PDF có chữ / TXT / Markdown"] --> Preview["Kiểm file, bóc text<br/>xem trước metadata"]
    Preview --> Store[("MinIO<br/>staging, originals, uploads")]
    Preview --> Doc[("documents<br/>version, ngày hiệu lực")]
    Doc --> Job[("platform_jobs<br/>kind=index")]
    Job --> Parse["parse_markdown_text<br/>heading, hàng bảng, đoạn văn"]
    Parse --> Emb["OpenAI embedding<br/>text-embedding-3-small, 1024 chiều"]
    Emb --> Chunks[("doc_chunks<br/>content, source_line, embedding_model, vector")]
```

Chunker giữ heading, ghép header bảng với từng hàng và tách body ở ranh giới đoạn
khi phần tích lũy vượt 1.600 ký tự. Không phải chia 400 token/overlap 15%, không
có trường `tsvector` hay tọa độ trang PDF trong model chunk hiện tại.

Truy xuất cosine pgvector lọc SQL theo tenant, dự án, ngày hiệu lực, tài liệu ready
và model embedding phù hợp; fact-check lấy tối đa 5 chunk. Provider fact-check
chọn theo cấu hình: OpenAI khi provider là openai và có key, còn lại Gemini.
Mặc định code là `llm_provider=openai`; không cam kết model cụ thể đang deploy.

- `CORRECT` / `INCORRECT` phải chọn `chunk_id` thuộc tập đã truy xuất; server lấy
  quote/source từ chunk thật. Chọn ngoài tập bị hạ về `UNVERIFIABLE`.
- `NOT_FOUND` là thiếu bằng chứng, không phải Sale nói sai; `UNVERIFIABLE` là
  nhận định chưa thể xác minh. Hai kết luận này không trả nguồn như kết luận đúng/sai.
- Kiểm tư cách chunk và trích dẫn không chứng minh kết luận đúng ngữ nghĩa.
  Precision/accuracy là chỉ số cần đo trên bộ ca có nhãn, không phải bất biến của code.
- Tenant luôn từ API key nội bộ hoặc user đã xác thực, không từ request body.
- `reembed --tenant-id` đổi vector của tài liệu ready thuộc tenant, giữ ID chunk,
  rollback cả tenant nếu embedding lỗi; không trộn vector khác model khi tìm.

Nguồn: [project_documents.py](../src/backend/services/project_documents.py),
[rag.py](../src/backend/services/rag.py), [fact_check.py](../src/backend/services/fact_check.py),
[knowledge models](../src/backend/db/models/knowledge.py).

## 5. Rubric theo công ty

- BFF `/api/admin-rubric/*` giữ bearer ở server, kiểm vai trò company_admin,
  origin của POST và allowlist đường dẫn. Lưu/áp dụng dùng server action hiện có.
- Backend `/api/v1/admin/rubric`: POST tạo nháp bất biến; GET `/{id}` đọc chi tiết;
  POST `/{id}/activate` áp dụng hoặc dùng lại. Khóa giao dịch theo tenant tuần tự
  hóa cấp số phiên bản và chuyển active. Chỉ phiên bắt đầu sau khi áp dụng đổi rubric.
- POST `/import` đọc Excel `.xlsx`/PDF/TXT/Markdown và sinh đề xuất có cấu trúc; kiểm trích dẫn
  nguyên văn và validation giống cấu hình tay. Nguồn nằm trong rubric_versions.source,
  tiêu chí con ở rubric_axes.criteria; không ingest vào kho RAG sản phẩm.
  Adapter Excel chỉ dùng cho rubric, giữ tên sheet/tọa độ/phần trăm, giới hạn giải nén và
  số ô trước khi đọc; XML dùng defusedxml. Từ chối công thức/ô lỗi thay vì âm thầm mất giá trị.
- POST `/import/sheets` nhận workbook và trả metadata từng tab (tên/dòng/cột/số công thức/ẩn),
  không gọi AI hay lưu file. Cùng quyền company_admin, origin và giới hạn body như nhập rubric.
  POST `/import` nhận các trường multipart `sheet_names` lặp lại; kiểm tên tồn tại/không trùng,
  chỉ trích nội dung tab chọn. Caller cũ không gửi trường này tiếp tục đọc tất cả tab.
  Frontend có thanh tiến trình indeterminate cho đọc metadata và tạo đề xuất, không giả lập %.
- GET `/sessions` lấy 30 phiên hoàn thành gần nhất; POST `/trial` chạy cùng grader
  và công thức điểm với pipeline thật, chỉ dùng transcript/fact-check đã lưu,
  không ghi score/turn/review. Cả hai chỉ truy cập tenant của người đăng nhập.
- Điểm nhóm NULL kèm lý do nghĩa là chưa đủ cơ sở. Tổng quy đổi theo trọng số
  nhóm đã chấm; report, trung bình và Lead review giữ được trạng thái này.
  Nhập rubric và chấm thử dùng scope/hạn mức dịch vụ grader hiện có.
- Rubric gồm 1–30 tiêu chí có mã riêng và thang số nguyên scale_min/scale_max hoặc binary 0/1.
  Grader trả điểm gốc; server kiểm đúng tập mã và thang của phiên. SessionAxisScore và override lưu điểm gốc.
  SessionScore giữ tổng quy đổi 0–100 để tương thích; báo cáo/trial đổi về total_scale đã ghim.
  Mức phạt và pass_mark theo đơn vị thang tổng. Dashboard/progress/cấp chứng nhận mới
  chỉ lấy rubric active, không trộn phiên bản; lịch sử và hàng đợi vẫn đọc rubric ghim.

Luồng thao tác và giới hạn: [rubric-customization.md](../eval/rubric-customization.md).

Luật điểm hiện tại: chuẩn hóa các tiêu chí đã chấm theo trọng số, trừ mức phạt thông
tin sai theo rubric rồi chặn tổng trong 0–100; UI đổi về thang tổng ghim của phiên.
Không có luật riêng ép mọi phiên “lỗi nghiêm trọng” xuống dưới pass_mark. Mọi lỗi
thông tin, cờ, confidence low hoặc tiêu chí chưa đánh giá đưa vào hàng duyệt; biên
sát ngưỡng cấu hình `review_margin`, mặc định 7 điểm chuẩn hóa. Lấy mẫu mặc định
10% qua `session_id % 100`, tỷ lệ cấu hình được. Phiên không có lý do cần duyệt được
chốt final ngay; điểm tạm trong hàng duyệt có thể tự chốt khi quá hạn, trừ khiếu nại.
Không khẳng định mọi điểm chính thức đều đã được người duyệt.

Nguồn: [scoring.py](../src/backend/services/scoring.py),
[practice models](../src/backend/db/models/practice.py), [rubrics.py](../src/backend/services/rubrics.py).

## 6. Provider, tracing và media

- Embedding: OpenAI `text-embedding-3-small`, `dimensions=1024` theo mặc định.
- Hội thoại/router/grader và dựng cây: OpenAI hoặc Gemini, có cấu hình từng vai.
- STT phòng gọi: ElevenLabs Scribe v2; turn pipeline legacy có cấu hình ASR riêng.
- TTS `auto`: ElevenLabs khi có key, nếu không thì OpenAI, cuối cùng Gemini;
  chọn provider lúc cấu hình, không có nghĩa mọi lỗi runtime đều fallback.
- Biểu cảm `neutral/interested/confused/skeptical/angry` do model khách trả theo prompt;
  server kiểm định dạng rồi frontend/TTS sử dụng. Chưa có máy trạng thái cảm xúc
  quyết định bằng code như sơ đồ thiết kế cũ.
- Camera tùy chọn, consent được lưu; server phân tích sau cuộc gọi, không vào rubric.
  Audio theo consent lưu MinIO; API nghe lại kiểm chủ phiên hoặc phạm vi nhóm.
- **Langfuse Cloud** nhận metadata kỹ thuật theo allowlist; API/UI platform không
  trả prompt/phản hồi. `usage_events` trong PostgreSQL là sổ usage/quota/chi phí,
  không dùng dashboard trace thay hóa đơn/ledger.

Nguồn: [config](../src/config.py), [TTS](../src/services/tts.py),
[tracing](../src/backend/services/ai_tracing.py), [media](../src/backend/services/media.py).

## 7. Lưu trữ, bảo mật và triển khai

Schema code-first ở [db/models](../src/backend/db/models/) và migration Alembic.
ER rút gọn ở [sơ đồ 11](architecture_diagram.md#11-quan-hệ-dữ-liệu) dùng tên bảng
thật: `practice_sessions`, `session_turns`, `session_scores`, `session_axis_scores`,
`score_evidence`, `rubric_versions`, `doc_chunks`. ID phiên/chunk/điểm là bigint;
user/rubric/scenario version thường là UUID. Quan hệ tenant được bảo vệ bằng khóa
ngoại tổng hợp và kiểm quyền; không coi một sơ đồ rút gọn là data dictionary đầy đủ.

Session token backend chỉ lưu SHA-256 trong DB; mật khẩu scrypt có salt. HMAC cookie
bảo vệ toàn vẹn, không phải mã hóa. Không để key server trong `NEXT_PUBLIC_*`;
không có tự đăng ký; quyền tenant/dự án được backend kiểm lại.

| Môi trường | Cách chạy |
|---|---|
| Local Windows | `./dev.sh`: Docker DB/MinIO; backend `.venv`/uvicorn; frontend `npm run dev`. Port có thể fallback; xem output script. |
| Demo VM | Compose: Caddy 80/443 → frontend → backend; DB/MinIO trên mạng nội bộ và volume bền; Dozzle sau basic auth. Có `DOMAIN_ALIAS` tùy chọn. |
| Maintenance | Container riêng cùng backend image, profile `maintenance`, chỉ chạy khi bật rõ ràng. Không phải worker chấm/index. |
| CI/deploy | GitHub Actions kiểm tra rồi deploy qua runner tự host `team-48`, build image trên VM, backup trước migration/cutover theo script. |

Không có frontend Vercel, managed Postgres hay worker chấm riêng trong compose VM
hiện tại. Đây là mô tả cấu hình source, không xác nhận mọi profile/cron/cấu hình
đã bật ở máy chủ. Quy trình: [deploy-gcp](../operations/deploy-gcp.md), [deploy-manual](../operations/deploy-manual.md).

Kiểm tra chuẩn: backend `PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest`,
`ruff check src tests`; frontend `npm run typecheck -- --incremental false` và
`npm run build` tại `src/frontend`; DB Alembic theo [db-schema](db-schema.md).
Các con số đo và giới hạn nghiệm thu xem [eval-index](../eval/index.md), không suy SLA
hay chất lượng model từ sơ đồ kiến trúc.
