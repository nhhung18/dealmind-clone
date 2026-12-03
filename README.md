# DealMind AI Agent

DealMind là nền tảng AI Sales Coaching & Role-play đa doanh nghiệp (Multi-tenant).
Hệ thống cho phép mọi loại công ty tải lên tài liệu sản phẩm/dịch vụ, kiểm chứng phát ngôn
theo tài liệu, chấm điểm có bằng chứng và đưa các phiên cần thiết vào hàng đợi để trưởng nhóm thẩm định.

Mã đề tài: `BDSO2O-08`.

## Hồ sơ nộp bài

- **Live demo:** <https://dealmind.nvtai24.cloud/> — trang chủ, `/api/ping` và
  `/api/ready` trả HTTP 200 khi kiểm tra ngày 18/10/2026.
- **Đăng nhập dành cho BTC:** [Mở trang đăng nhập](https://dealmind.nvtai24.cloud/login) ·
  [Tài khoản tenant DEMO ngay bên dưới](#tai-khoan-demo).
- **Các tenant khác:** [Danh sách tài khoản và mật khẩu](https://docs.google.com/document/d/1HS8TzXhKGnDemRzeO7arFzGn4rklQA72QpWzBAA3rco/edit?tab=t.0).
- **Danh sách 10 deliverable và hướng dẫn xem demo:** [docs/SUBMISSION.md](docs/SUBMISSION.md).
- **Sơ đồ kiến trúc:** [Mermaid](docs/architecture_diagram.md).
- **AI Logs:** [bằng chứng và cách đọc](eval/AI_LOGS.md), gồm bản xuất Langfuse thật.
- **Development Journal:** [JOURNAL.md](JOURNAL.md).
- **Worklog:** [tổng hợp theo ngày](WORKLOG.md) · [lịch sử commit](docs/worklog.md).
- **Evaluation Evidence:** [mục lục](docs/EVAL_INDEX.md) · [báo cáo tổng hợp](eval/results/report.md).
- **Slide thuyết trình:** [Google Drive](https://drive.google.com/file/d/1EXVKb9n4zzRtxbBkwIHOOZq__lyphCEN/view?usp=drive_link).
- **Video demo cuối:** [Google Drive](https://drive.google.com/file/d/1zWIXLOQyioyK6RrsIs7gaOibXcxbn_zm/view?usp=drive_link).
  Xem thêm [tài liệu thuyết trình](presentation/README.md).

Website cần tài khoản do nhóm/quản trị cấp; không có tự đăng ký. Kết quả kiểm tra
HTTP và phiên bản đang deploy được lưu trong [chứng từ Live URL](eval/results/submission_live_url_20261018.json).
Đây là kiểm tra truy cập, chưa phải nghiệm thu hội thoại trên production.

<a id="tai-khoan-demo"></a>

## Tài khoản tenant DEMO

Đăng nhập tại <https://dealmind.nvtai24.cloud/login>. Danh sách dưới đây được nhóm
cung cấp cho BTC; chưa kiểm tra lại đăng nhập từng tài khoản trong lượt cập nhật tài liệu này.

| Vai trò | Email đăng nhập | Mật khẩu | Phạm vi / nhóm |
| --- | --- | --- | --- |
| Quản trị hệ thống | `admin@dealmind.vn` | `Admin@123` | Toàn hệ thống, quản lý các công ty |
| Quản trị công ty | `quantri@dealmind.vn` | `Quantri@123` | Tenant DEMO |
| Trưởng nhóm | `lead@dealmind.vn` | `Lead@123` | Sunrise |
| Trưởng nhóm | `dung.lead@dealmind.vn` | `Demo@123` | The Mira |
| Sale | `trainee@dealmind.vn` | `Trainee@123` | Sunrise, luyện chat và phòng gọi |
| Sale | `an.nguyen@dealmind.vn` | `Demo@123` | Sunrise |
| Sale | `binh.tran@dealmind.vn` | `Demo@123` | Sunrise |
| Sale | `chi.le@dealmind.vn` | `Demo@123` | Sunrise |
| Sale | `duc.pham@dealmind.vn` | `Demo@123` | The Mira |
| Sale | `giang.vo@dealmind.vn` | `Demo@123` | The Mira |
| Sale | `hieu.dang@dealmind.vn` | `Demo@123` | The Mira |
| Sale thử showcase | `test01@dealmind.vn` đến `test20@dealmind.vn` | `Demo@123` | 20 tài khoản dành cho khách mời |

Để xem Vinhomes, Masterise, Đất Xanh hoặc THACO Auto, mở
[danh sách tài khoản các tenant khác](https://docs.google.com/document/d/1HS8TzXhKGnDemRzeO7arFzGn4rklQA72QpWzBAA3rco/edit?tab=t.0).

## Vấn đề

Đội sale O2O/B2B tuyển mới liên tục nhưng chất lượng tư vấn không đồng đều. Sale mới
thiếu chỗ luyện khai thác nhu cầu và xử lý phản đối trước khi gặp khách thật;
Sale Lead khó theo sát từng người bằng cách kèm cặp thủ công.

Trong hoạt động bán hàng và tư vấn, tư vấn sai giá, chính sách chiết khấu, thông số
hoặc điều khoản cam kết có thể gây khiếu nại và tổn hại uy tín thương hiệu. Vì vậy,
nội dung sale nói cần được kiểm chứng theo tài liệu của doanh nghiệp bên cạnh việc luyện kỹ năng hội thoại.

## Giải pháp

DealMind hướng tới quy trình: sale luyện hội thoại với khách hàng AI, hệ thống
kiểm chứng phát ngôn theo tài liệu của doanh nghiệp và chấm kỹ năng kèm trích dẫn; Sale Lead
duyệt các kết quả cần thẩm định và giao bài luyện tiếp theo. Nền tảng thiết kế kiến trúc
Multi-tenant hỗ trợ mọi loại công ty (B2B, bán lẻ, dịch vụ, tài chính, bất động sản...).

## Video demo MVP

[Xem video demo DealMind trên YouTube](https://www.youtube.com/watch?v=46C8NHf11Yw)

## Người dùng mục tiêu

| Người dùng | Nhu cầu chính |
| --- | --- |
| Sale tập sự | Luyện tập riêng tư, nhận phản hồi và biết kỹ năng cần cải thiện. |
| Sale Lead | Theo dõi năng lực, duyệt đánh giá và giao bài luyện bổ sung. |
| Quản trị công ty | Quản lý người dùng, tài liệu và khung đánh giá trong công ty. |
| Quản trị hệ thống | Quản lý công ty, gói sử dụng, chi phí và vận hành nền tảng. |

## Tech Stack

| Lớp | Công nghệ |
| --- | --- |
| AI hội thoại và hậu kiểm | LangGraph, LangChain; OpenAI/Gemini theo cấu hình từng tác vụ |
| Fact-check | RAG và LLM, có trích dẫn chunk nguồn |
| Embedding | OpenAI, `text-embedding-3-small` (1024 chiều) |
| Backend | Python, FastAPI, Pydantic |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS 4 |
| Cơ sở dữ liệu RAG | PostgreSQL 16, pgvector |
| Tài liệu và ghi âm | MinIO |
| Giọng nói | ElevenLabs STT/TTS; provider TTS theo cấu hình |
| Theo dõi AI | Langfuse Cloud, usage/chi phí lưu PostgreSQL |
| Kiểm thử và chạy local | pytest, Ruff, Docker Compose |

## Trạng thái hiện tại

- Có bốn khu vực theo vai trò: sale tập sự, trưởng nhóm, quản trị công ty và
  quản trị hệ thống; đăng nhập/đăng xuất và kiểm quyền dùng backend/DB.
- Phòng luyện chat/voice lưu phiên và lượt nói, hậu kiểm fact-check, chấm theo
  rubric đã ghim và trả báo cáo cho sale/lead. Có ghi âm và phát lại theo quyền.
- Tài liệu được lưu MinIO, tạo embedding OpenAI và truy xuất qua PostgreSQL/pgvector;
  kết luận fact-check có dẫn chứng chunk và kiểm phạm vi tenant/dự án.
- Xưởng có chỉnh sửa/lưu phiên bản cây, trích dữ kiện, sinh cây và duyệt/công bố;
  thay đổi ngày 18/10 đã có hai phép đo dựng cây bằng OpenAI thật tại local.
- Có API quản trị, giao bài, thẩm định, rubric tùy chỉnh, thông báo, usage/chi phí
  và tracing. Một số dashboard, dữ liệu seed và luồng phụ vẫn còn giới hạn.
- Website đã deploy; phiên bản deploy được ghi riêng trong chứng từ Live URL.
  Chưa nghiệm thu lại toàn bộ luồng xưởng → trainee sau merge rubric, micro/camera
  thật hoặc tải đồng thời. Các phép đo lịch sử không mặc nhiên áp dụng cho bản hiện tại.

Xem trạng thái chi tiết tại [`docs/STATUS.md`](docs/STATUS.md).

## Chạy nhanh trên Windows

Script in tiến độ theo 8 bước (`[n/8]`, tiếng Anh) và gắn tiền tố `[backend]` /
`[frontend]` cho log của từng app.

Yêu cầu:

- Docker engine đang chạy (script không tự mở Docker Desktop)
- Python 3.11 trở lên, Node.js 20.6 trở lên
- Git Bash

Tại thư mục gốc:

```bash
./dev.sh
```

Script tạo `.env` từ `.env.example` nếu cần, cài dependency backend vào `.venv`
khi `requirements.txt` thay đổi và dependency frontend khi `package-lock.json`
thay đổi. Sau đó script:

1. Dừng tiến trình hoặc container khác đang giữ cổng 3000, 8000, 5433, 9000, 9001
   (server cũ chạy ngầm, container backend cũ). Nếu không dừng được tiến trình giữ
   cổng 3000/8000, app chạy ở cổng trống kế tiếp (ví dụ backend 8001) và Next.js
   được trỏ đúng cổng đó.
2. Chạy nền PostgreSQL + pgvector và MinIO bằng Docker, đợi healthcheck.
3. Áp migration: `alembic upgrade head`.
4. Chạy backend bằng `.venv` + uvicorn (tự reload qua `watchfiles` khi sửa code Python) và frontend bằng `npm run dev`.

- Frontend: <http://localhost:3000>
- API docs: <http://localhost:8000/docs>

Nhấn `Ctrl+C` để dừng frontend và backend. PostgreSQL và MinIO tiếp tục chạy
nền; dùng `docker compose stop` khi muốn dừng.

## Cấu hình

Không commit `.env` hoặc gửi API key qua chat.

Các biến chính trong `.env`:

```dotenv
OPENAI_API_KEY=
GEMINI_API_KEY=
FACT_CHECK_API_KEYS={}
DATABASE_URL=postgresql://dealmind:dealmind_dev@localhost:5433/dealmind
EMBEDDING_MODEL=text-embedding-3-small
```

Tạo khóa riêng cho mỗi tenant:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Ví dụ cấu hình local:

```dotenv
FACT_CHECK_API_KEYS={"DEMO":"<khóa-tối-thiểu-32-ký-tự>"}
```

`dev.sh` chuyển khóa của tenant `DEMO` cho tiến trình Next.js mà không ghi khóa
vào file frontend. Nếu chạy frontend riêng, sao chép
`src/frontend/.env.local.example` thành `src/frontend/.env.local` và điền cùng
khóa vào `FACT_CHECK_API_KEY`. Không dùng tiền tố `NEXT_PUBLIC_`.

## Dữ liệu demo cho màn quản trị

Khi DB đang chạy và đã cấu hình `OPENAI_API_KEY` (sau `./dev.sh`), một lệnh tạo đủ dữ liệu để demo các
màn admin: thêm trưởng nhóm và 9 sale (1 bị khoá, 2 chưa gán nhóm), 3 nhóm, 5 dự
án ở các trạng thái khác nhau, ingest 13 tài liệu RAG (`mock-documents/` và
`mock-documents/demo/`) kèm 1 tài liệu lỗi, 8 chân dung khách, khung đánh giá 2
phiên bản và cấu hình chung:

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.db.demo_seed   # --skip-ingest nếu chưa cấu hình OPENAI_API_KEY
```

Dữ liệu ghi qua chính các service quản trị nên nhật ký hệ thống có bản ghi thật.
Chạy lại không tạo trùng. Tài khoản mới dùng mật khẩu demo `Demo@123`.

## Chuẩn bị dữ liệu fact-check

Đặt `OPENAI_API_KEY` trong `.env`, rồi ingest tài liệu mẫu:

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.rag_cli init-db
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.rag_cli ingest mock-documents --tenant-id DEMO
```

Kiểm tra truy xuất hoặc chạy bộ ca đánh giá:

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.rag_cli search "chiết khấu thanh toán sớm 95%" --tenant-id DEMO --project-id AN_PHUC_RIVERSIDE --date 2026-06-15
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.rag_cli eval mock-documents/fact_check_cases.json --tenant-id DEMO
```

Embedding dùng `text-embedding-3-small` qua OpenAI API với `dimensions=1024`,
khớp schema `vector(1024)` hiện có. Khóa chỉ nằm ở backend. Backend không gọi
embedding khi khởi động; `dev.sh` không tải hay chạy model Ollama.

Khi chuyển từ Qwen hoặc model khác, tạo lại vector cho từng tenant:

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.rag_cli reembed --tenant-id DEMO
```

Lệnh chỉ cập nhật vector của tài liệu `ready` đang dùng model cũ trong tenant đã
chọn, giữ nguyên chunk ID, nội dung và trích dẫn. Toàn bộ thay đổi của tenant
rollback nếu embedding lỗi; chạy lại bỏ qua vector đã dùng model hiện tại.
Không trộn vector của hai model khi tìm kiếm. Tài liệu mới/lượt truy vấn được gửi
đến OpenAI để tạo embedding.

[Tài liệu OpenAI về embedding và tham số dimensions](https://developers.openai.com/api/docs/guides/embeddings).

## Kiểm tra dự án

```bash
# Backend
PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest
ruff check src tests

# Frontend
cd src/frontend
npm run typecheck -- --incremental false
npm run build
```

## Cấu trúc

```text
src/backend/       FastAPI, LangGraph, RAG, fact-check
src/frontend/      Next.js App Router và giao diện theo vai trò
tests/             Test backend, API và RAG
mock-documents/    Tài liệu cùng bộ ca fact-check mẫu
docs/              PRD, kiến trúc, UI flow và trạng thái
eval/              Bằng chứng đánh giá
docker/            Khởi tạo PostgreSQL/pgvector
```

## Truy vấn mẫu

Sau khi chạy `./dev.sh` và ingest tài liệu:

```bash
# Tìm thông tin căn hộ
PYTHONPATH=src python -m backend.rag_cli search "căn hộ B-09.03 giá bao nhiêu" \
  --tenant-id DEMO --project-id AN_PHUC_RIVERSIDE --date 2026-09-15

# Chạy bộ kiểm thử fact-check (22 test cases)
PYTHONPATH=src python -m backend.rag_cli eval mock-documents/fact_check_cases.json \
  --tenant-id DEMO

# Gọi API fact-check qua curl
curl -X POST http://localhost:8000/api/v1/fact-check/verify \
  -H "X-API-Key: <tenant-key>" \
  -H "Content-Type: application/json" \
  -d '{"claim": "Chiết khấu thanh toán sớm là 8%", "project_id": "AN_PHUC_RIVERSIDE"}'
```

## Tài liệu

- [`AGENTS.md`](AGENTS.md): điểm vào và ràng buộc dành cho AI.
- [`docs/STATUS.md`](docs/STATUS.md): đã làm, đang mô phỏng và chưa làm.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): kiến trúc và luồng dữ liệu.
- [`docs/architecture_diagram.md`](docs/architecture_diagram.md): sơ đồ Mermaid xem trực tiếp trên GitHub.
- [`docs/diagrams/architecture.html`](docs/diagrams/architecture.html): 12 sơ đồ kiến trúc (mở trong browser).
- [`docs/PRD.md`](docs/PRD.md): yêu cầu sản phẩm.
- [`docs/UI_FLOW.md`](docs/UI_FLOW.md): luồng giao diện.
- [`src/frontend/README.md`](src/frontend/README.md): chi tiết frontend.
- [`eval/results/report.md`](eval/results/report.md): báo cáo đánh giá.
- [`eval/results/manual_test_cases.md`](eval/results/manual_test_cases.md): 5 ca kiểm thử thủ công.
- [`docs/EVAL_INDEX.md`](docs/EVAL_INDEX.md): mục lục số liệu, ngày đo và giới hạn kiểm chứng.

`docs/guide/` là tài liệu tham khảo của khóa học, không phải nguồn sự thật của
DealMind.

## Bảo mật

- API fact-check xác định tenant từ `X-API-Key`, không nhận `tenant_id` từ body.
- Frontend gọi fact-check qua server để khóa không xuất hiện trong browser.
- Đăng nhập dùng phiên backend; tài khoản do quản trị cấp, không có tự đăng ký.
- Proxy fact-check Next.js yêu cầu phiên trainee và kiểm origin; production mặc
  định khóa route này, chỉ mở trên bản demo khi đặt `DEALMIND_OPEN_ALL_FEATURES=1`.
  Không thay đổi cờ cấu hình production trong đợt hoàn thiện hồ sơ.
- Báo cáo lỗ hổng theo [`SECURITY.md`](SECURITY.md), không mở public issue.

## Thành viên

| Thành viên | Vai trò | Mã sinh viên |
| --- | --- | --- |
| Nguyễn Đăng Thực | Leader, AI | 2A202603014 |
| Nguyễn Đức Minh | AI, Backend | 2A202602891 |
| Nguyễn Văn Tài | Backend, Frontend | 2A202603004 |
| Nguyễn Huy Hùng | PO, Frontend | 2A202602990 |


## License

[MIT](LICENSE).

