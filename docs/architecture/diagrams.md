# Sơ đồ kiến trúc — DealMind

Đối chiếu source **18/10/2026**, baseline `15e14ce`. Đây là sơ đồ kiến trúc trong
checkout, không xác nhận revision/cấu hình đang chạy trên máy chủ.
[Lập luận và contract](overview.md) · [Trạng thái kiểm chứng](../STATUS.md) ·
[Bản HTML cùng 12 sơ đồ](diagrams/architecture.html).

## Mục lục

1. [Bối cảnh hệ thống](#1-bối-cảnh-hệ-thống)
2. [Các thành phần](#2-các-thành-phần)
3. [Luồng một lượt hội thoại](#3-luồng-một-lượt-hội-thoại)
4. [Khách AI và cây ghim](#4-khách-ai-và-cây-ghim)
5. [Biểu cảm khách và TTS](#5-biểu-cảm-khách-và-tts)
6. [Hậu kiểm và chấm điểm](#6-luồng-hậu-kiểm-và-chấm-điểm)
7. [Pipeline evaluation](#7-pipeline-evaluation)
8. [Kiểm chứng một khẳng định](#8-kiểm-chứng-một-khẳng-định)
9. [Nạp tài liệu](#9-nạp-tài-liệu)
10. [Vòng đời phiên luyện](#10-vòng-đời-một-phiên-luyện)
11. [Quan hệ dữ liệu](#11-quan-hệ-dữ-liệu)
12. [Triển khai](#12-triển-khai)

Sơ đồ practice/evaluation mô tả **luồng service Python**, không phải hai graph
LangGraph đã compile hay hai process OS riêng. LangGraph thật ở coach riêng
`src/scenario/coach.py` và agent mẫu `src/backend/agents/graph.py`.
Các bước kiểm bằng code xác nhận contract/nguồn, không bảo đảm AI đúng ngữ nghĩa.

## 1. Bối cảnh hệ thống

```mermaid
flowchart LR
    Sale(["Sale tập sự"]) --> DM["DealMind<br/>luyện tập và đánh giá"]
    Lead(["Trưởng nhóm"]) --> DM
    Company(["Quản trị công ty"]) --> DM
    Platform(["Quản trị hệ thống"]) --> DM
    Company --> Source["Tri thức sản phẩm<br/>PDF có chữ / TXT / Markdown"]
    Lead --> Source
    Source --> DM
    DM --> LLM["OpenAI / Gemini<br/>hội thoại, build, fact-check, grader"]
    DM --> Emb["OpenAI embedding<br/>1024 chiều"]
    DM --> Voice["ElevenLabs STT/TTS<br/>provider TTS cấu hình được"]
    DM -. "metadata kỹ thuật" .-> LF["Langfuse Cloud"]
```

Bốn vai trò có phạm vi khác nhau. Platform quản lý công ty/vận hành, không dùng
quyền đó để đọc nội dung nội bộ tenant. Excel được nhận ở **import rubric riêng**,
không phải upload vào kho RAG sản phẩm. Không nối CRM hay ghi âm khách hàng thật.

## 2. Các thành phần

```mermaid
flowchart TB
    Browser["Browser<br/>trainee / lead / cong-ty / admin"] --> Next["Next.js 15 / React 19<br/>Middleware, RSC, Actions, BFF"]
    Next -->|"Bearer của user từ dm_session"| Router["FastAPI router<br/>kiểm phiên, role, tenant, dự án"]
    Internal["Client nội bộ"] -->|"X-API-Key"| FactAPI["API fact-check nội bộ"]
    FactAPI --> Services
    Router --> Services["Service nghiệp vụ<br/>practice, evaluation, rubric, platform"]
    Services --> Jobs[("platform_jobs<br/>metadata bền, claim, lease")]
    Jobs --> Threads["Thread pool trong API<br/>scoring / index / scenario"]
    Threads --> Services
    Services --> PG[("PostgreSQL 16 + pgvector")]
    Services --> MinIO[("MinIO<br/>tài liệu, ghi âm")]
    Services --> Models["Provider AI và voice"]
    Services -. "allowlist metadata" .-> LF["Langfuse Cloud"]
```

BFF nghiệp vụ giữ token ở server. Cookie `dm_session` ký HMAC, HTTP-only; tenant
của trainee lấy từ user, khác đường fact-check nội bộ dùng API key. Sổ usage nằm
ở `usage_events`; trace là nguồn quan sát, không thay ledger/quota.
Nguồn: [roles](../src/frontend/lib/roles.ts), [session](../src/frontend/lib/session.ts),
[BFF fact-check](../src/frontend/app/api/fact-check/route.ts),
[jobs](../src/backend/services/platform_jobs.py).

## 3. Luồng một lượt hội thoại

```mermaid
sequenceDiagram
    autonumber
    actor S as Sale
    participant N as Next.js BFF
    participant A as FastAPI practice_chat
    participant D as PostgreSQL
    participant L as Customer model
    Note over A,D: Start: ghim cây/rubric, dựng tờ phao, chờ Sale mở lời
    S->>N: Gửi sale_text, expected_turn_no và hint_level nếu có
    N->>A: POST /api/v1/trainee/practice-chat/{id}/turn, Bearer
    A->>D: Khóa phiên, đọc snapshot và lịch sử đã lưu
    A->>L: Persona, tờ phao, nhánh hiện tại, lịch sử gần nhất
    L-->>A: text, expression, edge_id, hangup_reason
    A->>A: Kiểm JSON, vai khách và nhánh hợp lệ
    A->>D: Lưu cặp lượt và runtime cây nguyên tử
    A-->>N: Lời khách, expression, done, hint
    N-->>S: Hiển thị lời khách, TTS ở phòng gọi
```

Không classifier/RAG fact-check trong lượt. Thường một lời gọi customer; có thể
sinh lại một lần khi phát hiện sai vai. Phản hồi lỗi không lưu lượt dở dang; retry
đúng lượt/câu đã lưu trả lại kết quả, không gọi model lần hai. Lịch sử đưa vào model
được giới hạn, không gửi câu chuẩn Sale cho khách để tránh khách bắt chước vai Sale.

Tờ phao dựng bằng code một lần, tối đa 8.000 ký tự, từ claim/tài liệu hiệu lực,
đúng tenant/dự án/model embedding. Dòng tài liệu lấy xen kẽ theo tài liệu. Khách
phản ứng theo tờ phao; kết luận đúng/sai chính thức có trích dẫn nằm ở hậu kiểm.
Tốc độ/model cache cần đo theo cấu hình; không suy từ log Ollama ngày 02/10 ra SLA.
Nguồn: [practice_chat](../src/backend/services/practice_chat.py),
[cheat_sheet](../src/backend/services/cheat_sheet.py).

## 4. Khách AI và cây ghim

```mermaid
flowchart LR
    Start["Mở phiên"] --> Pin["Ghim scenario version<br/>rubric và tờ phao"]
    Pin --> Snapshot[("practice_sessions.settings<br/>scenario_runtime, cheat_sheet")]
    Turn["Lượt Sale"] --> Load["Kiểm phiên/turn_no<br/>đọc node và branches"]
    Snapshot --> Load
    Load --> Customer["Customer LLM<br/>không nhận câu chuẩn Sale"]
    Customer --> Check{"Vai khách, JSON<br/>edge_id hợp lệ?"}
    Check -->|"đạt"| Save["Lưu lượt và tiến cây<br/>trả hint nếu guided"]
    Check -->|"sai vai, còn lần thử"| Customer
    Check -->|"không hợp lệ / hết thử"| Error["503<br/>không lưu lượt mới"]
    Save --> Done{"Cúp máy?"}
    Done -->|"abuse / dissatisfied"| EndSession["Đóng phiên và xếp job chấm"]
    Done -->|"tiếp tục"| Next["Chờ Sale hoặc báo hết cây/lượt"]
```

Đây là luồng service, không phải `persona_graph` LangGraph. Cây được ghim cho cả
phiên; sửa/công bố cây mới không đổi phiên đang luyện. Hint guided lấy từ snapshot
cho đúng lượt/node, tách khỏi prompt khách; placeholder chưa xác minh không tự
điền số liệu. Cúp máy là quyết định LLM được server kiểm contract, không phải máy
trạng thái cảm xúc quyết định bằng code.

Dựng cây mới: code dựng cấu trúc từ claim đã duyệt/còn hiệu lực/đúng dự án; AI chỉ
viết lời thoại theo lô tối đa 4 intent, tối đa 3 lời gọi đồng thời. Retry phần lời
thoại sai, lỗi API có mẫu chuẩn và thông báo. Thành công phải qua 19 chỉ số; lưu
nháp và Lead duyệt/công bố riêng. Chi tiết ở [ARCHITECTURE](ARCHITECTURE.md#3-backend-và-các-luồng-ai).
Nguồn: [runtime](../src/backend/services/practice_scenario.py), [builder](../src/scenario/tree_builder.py).

## 5. Biểu cảm khách và TTS

```mermaid
flowchart LR
    Context["Persona + lịch sử + lời Sale"] --> LLM["Customer LLM<br/>suy biểu cảm theo prompt"]
    LLM --> Validate["Server kiểm enum/JSON<br/>lưu customer_expressions"]
    Validate --> Expr["neutral / interested / confused<br/>skeptical / angry"]
    Expr --> Avatar["Frontend avatar / biểu cảm"]
    Expr --> TTS["TTS backend<br/>giọng theo persona, điều chỉnh sắc thái"]
    TTS --> Audio["Phát câu khách"]
```

Đây là cơ chế đang có. Máy trạng thái F-19 với luật Tò mò → Hoài nghi → Gay gắt
chưa được nối vào phòng practice. Biểu cảm model không bảo đảm các trạng thái
chuyển theo một tập luật code. TTS `auto` ưu tiên ElevenLabs khi có key, rồi OpenAI,
cuối cùng Gemini theo cấu hình; chưa phải streaming audio/token.
Nguồn: [practice_chat](../src/backend/services/practice_chat.py), [tts.py](../src/services/tts.py).

## 6. Luồng hậu kiểm và chấm điểm

```mermaid
sequenceDiagram
    autonumber
    actor S as Sale
    participant A as FastAPI
    participant D as PostgreSQL
    participant P as Thread pool trong API
    participant E as evaluation service
    participant M as Provider AI
    S->>A: POST /practice-chat/{id}/end
    A->>D: Chốt transcript, scoring_status=pending
    A->>D: Tạo/đọc platform_job active, commit
    A->>P: dispatch job_id
    A-->>S: pending, UI tải lại báo cáo
    P->>D: Claim queued sang running, lease và heartbeat
    P->>E: evaluate_session theo tenant/session
    E->>D: Đọc transcript và snapshot, đóng transaction khi chờ AI
    E->>M: Classifier và RAG fact-check song song theo lượt Sale
    M-->>E: Verdict và chunk có thể đối chiếu
    E->>D: Lưu fact_checks và settings.evaluation
    E->>M: Kiểm tiêu chí áp dụng, chấm rubric và lượt Sale
    E->>E: Kiểm thang điểm/trích dẫn, tổng hợp và route_review
    E->>D: Lưu điểm, bằng chứng, hàng duyệt hoặc final
    E->>E: Hậu kiểm camera nếu có consent/dữ liệu
    P->>D: Job succeeded hoặc failed
    S->>A: Đọc báo cáo đã lưu
```

Scoring pool 2 thread; một phiên tối đa 4 fact-check đồng thời. `platform_jobs`
chống tạo trùng tenant/kind/target, claim job có điều kiện, lease 5 phút, heartbeat
30 giây. Startup và vòng 60 giây recovery job queued; running quá lease chuyển
failed và cần retry, không âm thầm gọi AI lại. `recover_pending` chỉ nhận phiên
legacy chưa có job. Nếu fact-check đã lưu, retry chấm không gọi lại phần đó.
Nguồn: [evaluation](../src/backend/services/evaluation.py), [jobs](../src/backend/services/platform_jobs.py),
[main lifespan](../src/backend/main.py).

## 7. Pipeline evaluation

```mermaid
flowchart TB
    Load["Transcript đã chốt<br/>cây và rubric ghim"] --> Has["Classifier theo lượt Sale"]
    Has -->|"có claim hoặc classifier lỗi"| FC["RAG fact-check<br/>top 5 chunk"]
    Has -->|"không claim"| Skip["Bỏ qua lượt xã giao"]
    FC --> Verify["Chunk được dẫn phải thuộc tập truy xuất"]
    Load --> Numbers["Rà số khách nêu<br/>theo nguồn khách được biết"]
    Verify --> Save["Lưu fact_checks<br/>settings.evaluation"]
    Numbers --> Save
    Skip --> Save
    Save --> Apply["LLM xác định khả năng<br/>đánh giá từng tiêu chí"]
    Apply --> Grade["Grader theo rubric ghim<br/>1 đến 30 tiêu chí, điểm lượt Sale"]
    Grade --> Contract["Kiểm mã, thang, quote và turn_no<br/>giữ tiêu chí chưa đánh giá"]
    Contract --> Aggregate["Chuẩn hóa theo trọng số đã chấm<br/>trừ phạt, chặn tổng 0 đến 100"]
    Aggregate --> Review{"Cờ / lỗi thông tin / confidence low<br/>chưa đánh giá / sát ngưỡng / trúng mẫu?"}
    Review -->|"có"| Queue["review_queue<br/>điểm provisional"]
    Review -->|"không"| Final["Điểm final ngay"]
```

Rubric có 1–30 tiêu chí theo mã/thang riêng; nhóm chưa đủ cơ sở có điểm NULL và lý
do. Tổng nội bộ 0–100, UI đổi về thang tổng ghim. `review_margin` mặc định 7 điểm
chuẩn hóa, sampling mặc định 10% bằng `session_id % 100`, đều cấu hình được.
Không có luật riêng ép lỗi nghiêm trọng dưới ngưỡng đạt; lỗi thông tin tạo mức
phạt theo rubric và đưa vào hàng duyệt. Fact-check INCORRECT giới hạn điểm từng
lượt Sale theo contract grader hiện có, không đồng nghĩa một trần tổng toàn phiên.

Kiểm nguồn/trích dẫn là rào contract, **không bảo đảm precision 90% hay accuracy
trích dẫn 95%**. Các tỷ lệ đó cần benchmark có nhãn. Pipeline trên là service
Python, không phải `evaluation_graph` đã compile.
Nguồn: [scoring](../src/backend/services/scoring.py), [schema rubric](../src/backend/models/schemas.py).

## 8. Kiểm chứng một khẳng định

```mermaid
sequenceDiagram
    participant E as evaluation hoặc API fact-check
    participant R as RAG search
    participant D as PostgreSQL pgvector
    participant L as OpenAI hoặc Gemini
    E->>R: tenant, project, session_date, claim
    R->>D: Lọc tenant/dự án/ngày hiệu lực/ready/model embedding
    D-->>R: Tối đa 5 chunk và nguồn
    R-->>E: Evidence
    alt Không có evidence
        E->>E: NOT_FOUND, không quy thành Sale nói sai
    else Có evidence
        E->>L: Claim và tập chunk có ID
        L-->>E: Decision có verdict và chunk_id
        E->>E: CORRECT/INCORRECT phải dẫn chunk thuộc tập trên
        Note over E: ID ngoài tập bị hạ UNVERIFIABLE, quote lấy từ chunk thật
    end
```

Bốn verdict: `CORRECT`, `INCORRECT`, `NOT_FOUND`, `UNVERIFIABLE`. Hai verdict đầu
có nguồn, hai verdict sau không chứng minh Sale nói sai. Chọn được một chunk hợp
lệ vẫn có thể suy luận sai; cần đánh giá ngữ nghĩa riêng. Provider theo cấu hình,
không cố định Gemini. API nội bộ dùng key; trainee dùng user/tenant đã xác thực.
Nguồn: [fact_check](../src/backend/services/fact_check.py), [rag search](../src/backend/services/rag.py).

## 9. Nạp tài liệu

```mermaid
flowchart LR
    UP["PDF có chữ / TXT / MD"] --> EX["Bóc text, kiểm định dạng<br/>preview metadata"]
    EX --> RAW[("MinIO staging/originals<br/>giữ file gốc")]
    EX --> MD[("MinIO uploads<br/>Markdown chuẩn hóa")]
    EX --> DOC[("documents<br/>version, hiệu lực, trạng thái")]
    DOC --> JOB[("platform_jobs<br/>kind=index")]
    JOB --> PARSE["Heading, hàng bảng, đoạn văn<br/>tách body ở ranh giới đoạn trên 1600 ký tự"]
    MD --> PARSE
    PARSE --> EMB["OpenAI embed_texts<br/>batch 16, 1024 chiều"]
    EMB --> CHUNKS[("doc_chunks<br/>content, source_line, embedding_model, vector")]
    CLI["CLI Markdown có front matter"] -. "đường nạp riêng" .-> PARSE
```

Kho RAG sản phẩm không nhận DOCX/XLSX; import Excel rubric là luồng riêng, không
ingest RAG. PDF scan cần OCR bên ngoài. Chunker không dùng 400 token/overlap 15%,
không lưu tsvector hay page number trong DocChunk. Nguồn hiển thị qua đường dẫn và
`source_line` của bản text/Markdown. Index chạy pool 1 thread, được job DB quản lý.
Ngày hiệu lực của tài liệu và model embedding phải phù hợp trước truy xuất.
Nguồn: [project_documents](../src/backend/services/project_documents.py), [rag parser](../src/backend/services/rag.py).

## 10. Vòng đời một phiên luyện

```mermaid
stateDiagram-v2
    [*] --> InProgress
    InProgress: status=in_progress
    Pending: completed, scoring=pending
    Error: completed, scoring=error
    Skipped: abandoned hoặc expired, scoring=skipped
    Provisional: scoring=scored, score=provisional
    Final: scoring=scored, score=final
    Appeal: review_queue reason=appeal, giữ score.status
    InProgress --> Pending: Sale kết thúc hoặc khách cúp máy
    InProgress --> Skipped: đóng phiên không có lượt Sale
    Pending --> Error: hậu kiểm hoặc chấm thất bại
    Error --> Pending: retry qua end, giữ transcript
    Pending --> Provisional: có lý do cần duyệt
    Pending --> Final: không có lý do cần duyệt
    Provisional --> Final: Lead duyệt/sửa hoặc quá hạn không phải appeal
    Final --> Appeal: Sale khiếu nại hợp lệ
    Provisional --> Appeal: Sale khiếu nại hợp lệ
    Appeal --> Final: Lead xử lý khiếu nại
    Final --> [*]
```

Hình kết hợp ba trạng thái riêng: session, scoring và score; không phải một enum
DB duy nhất. `final` có thể được chốt tự động, không bảo đảm đã qua người duyệt.
Khiếu nại được mở hàng duyệt, giữ trạng thái điểm hiện tại và không tự chốt theo timeout. Job hỏng không xóa
transcript. Quy tắc quyền/điều kiện khiếu nại xem service trainee/lead.
Nguồn: [practice models](../src/backend/db/models/practice.py),
[scoring](../src/backend/services/scoring.py), [lead](../src/backend/services/lead.py).

## 11. Quan hệ dữ liệu

```mermaid
erDiagram
    tenants ||--o{ users : contains
    tenants ||--o{ projects : contains
    projects ||--o{ documents : owns
    documents ||--o{ doc_chunks : splits
    users ||--o{ practice_sessions : trains
    scenario_versions ||--o{ practice_sessions : pins_tree
    rubric_versions ||--o{ practice_sessions : pins_rubric
    rubric_versions ||--|{ rubric_axes : defines
    practice_sessions ||--o{ session_turns : contains
    practice_sessions ||--o{ fact_checks : checks
    doc_chunks |o--o{ fact_checks : cites
    practice_sessions ||--o| session_scores : scores
    session_scores ||--o{ session_axis_scores : contains
    rubric_axes ||--o{ session_axis_scores : grades
    session_axis_scores ||--o{ score_evidence : supports
    session_turns ||--o{ score_evidence : quotes
    practice_sessions ||--o{ review_queue : reviews
    session_axis_scores ||--o{ score_overrides : adjusts
    tenants ||--o{ platform_jobs : schedules
    tenants ||--o{ usage_events : accounts
    practice_sessions {
        bigint id PK
        string tenant_id FK
        uuid trainee_id FK
        uuid scenario_version_id FK
        uuid rubric_id FK
        string status
        string scoring_status
        jsonb settings
    }
    session_turns {
        bigint session_id PK,FK
        int turn_no PK
        string tenant_id FK
        string speaker
        text text
        int score
        string node_key
        string edge_key
    }
    doc_chunks {
        bigint id PK
        string tenant_id FK
        string project_id FK
        string document_id FK
        int chunk_index
        int source_line
        string embedding_model
        vector embedding
    }
    session_scores {
        bigint session_id PK,FK
        string tenant_id FK
        uuid rubric_id FK
        numeric total_machine
        numeric total_final
        string confidence
        string status
    }
    session_axis_scores {
        bigint session_id PK,FK
        string axis_key PK,FK
        uuid rubric_id FK
        int machine_score
        int final_score
        text not_assessed_reason
    }
    score_evidence {
        bigint id PK
        bigint session_id FK
        int turn_no FK
        string axis_key FK
        text quote
        text rewrite
    }
    platform_jobs {
        uuid id PK
        string tenant_id FK
        string kind
        string target_id
        string status
        timestamp lease_until
    }
```

Dùng tên bảng thật, chỉ vẽ phân hệ liên quan. Quan hệ tenant/dự án thường là FK
tổng hợp, diagram không vẽ hết cột khóa; nguồn chính xác là SQLAlchemy/Alembic và
[db-schema](db-schema.md)/[db-tables](db-tables.md). Phiên/chunk/điểm dùng bigint;
user, rubric, scenario version dùng UUID. Chunk có thể bị ingest lại làm
`fact_checks.chunk_id` NULL; quote/document vẫn giữ. `score_evidence` trích đúng
lượt Sale, không có `citations.char_start/char_end` như thiết kế cũ. Theo dõi chi
phí bằng `usage_events`, công việc nền bằng `platform_jobs`.

## 12. Triển khai

```mermaid
flowchart TB
    Git["GitHub<br/>CI và deploy workflow"] --> Runner["Self-hosted runner team-48<br/>test, điều phối backup và build trên VM"]
    Browser["Browser"] -->|"HTTPS 443"| Caddy
    subgraph VM["VM - Docker Compose"]
        Caddy["Caddy<br/>DOMAIN và DOMAIN_ALIAS tùy chọn"] --> FE["frontend<br/>Next.js"]
        FE -->|"BACKEND_URL nội bộ"| API["backend<br/>FastAPI và thread pools"]
        API --> DB[("db<br/>PostgreSQL 16 + pgvector")]
        API --> S3[("minio<br/>tài liệu và audio")]
        Caddy -->|"LOGS_DOMAIN, basic auth"| Logs["dozzle<br/>chỉ xem log"]
        M["maintenance<br/>profile tùy chọn, không phải worker chấm"] -.-> DB
        M -.-> S3
        API --> Data[("backend_data<br/>kho cây và dữ liệu runtime")]
    end
    Runner --> VM
    API --> AI["OpenAI / Gemini / ElevenLabs"]
    API -. "metadata" .-> LF["Langfuse Cloud"]
```

Chỉ Caddy mở 80/443 ra ngoài trong compose VM. DB/MinIO có volume bền và mạng nội
bộ; không phải managed Postgres. Frontend cũng chạy trong VM, không phải Vercel.
Scoring/index chạy thread trong API, không có worker service riêng. Maintenance
chỉ chạy khi bật profile, không suy rằng source có service là máy chủ đã bật.

Local khác production: `dev.sh` dùng Docker cho DB/MinIO, backend `.venv`/uvicorn
và frontend npm; port DB local mặc định 5433, nội bộ container là 5432.
Nguồn: [compose VM](../../deploy/vm/docker-compose.yml), [Caddyfile](../../deploy/vm/caddy/Caddyfile),
[workflow](../../.github/workflows/deploy-vm.yml), [hướng dẫn deploy](../operations/deploy-gcp.md).
