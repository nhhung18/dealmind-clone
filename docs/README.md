# Thư viện Tài liệu DealMind (Documentation Portal)

Tài liệu dự án **DealMind (BDSO2O-08)** — Nền tảng AI Sales Coaching & Role-play đa doanh nghiệp được tổ chức theo kiến trúc Domain-Driven, phân nhóm rõ ràng theo từng lĩnh vực nghiệp vụ và kỹ thuật.

---

## 📌 Nguồn sự thật quan trọng nhất

| Tài liệu | Mô tả |
| --- | --- |
| [**`CONTEXT_INDEX.json`**](CONTEXT_INDEX.json) | **Chỉ mục ngữ cảnh AI**: Bản đồ ánh xạ từ khóa task tới tài liệu liên quan, giúp AI nạp đúng ngữ cảnh không gây tràn context. |
| [**`AI_RULES.md`**](AI_RULES.md) | Quy tắc làm việc cho AI (trỏ tới hệ thống module [`.claude/rules/`](../.claude/rules/)). |

---

## 🗂️ Danh mục tài liệu theo Domain

### 1. Sản phẩm & Nghiệp vụ (`docs/product/`)
Tài liệu định nghĩa bài toán, người dùng mục tiêu và phạm vi sản phẩm:
- [**`prd.md`**](product/prd.md): Product Requirements Document — đặc tả chi tiết 20 tính năng (F-01 đến F-20), 3 vai trò (Trainee, Lead, Admin), mô hình multi-tenant.
- [**`brief.md`**](product/brief.md): Tóm tắt giải pháp, giá trị cốt lõi và kiến trúc nghiệp vụ DealMind.
- [**`topic.md`**](product/topic.md): Mô tả đề tài BDSO2O-08 và tiêu chuẩn yêu cầu.
- [**`submission.md`**](product/submission.md): Danh mục 10 deliverable bàn giao cho Ban giám khảo và hướng dẫn xem demo.
- [**`ui-flow.md`**](product/ui-flow.md): Luồng tương tác giao diện người dùng, hành trình luyện tập từ phòng chat, phòng gọi đến dashboard thẩm định.

### 2. Kiến trúc & Kỹ thuật (`docs/architecture/`)
Thiết kế hệ thống, cơ sở dữ liệu, API contract và AI pipeline:
- [**`overview.md`**](architecture/overview.md): Kiến trúc tổng thể hệ thống — FastAPI backend, Next.js 15 App Router, RAG fact-check, LangGraph agent, MinIO và PostgreSQL/pgvector.
- [**`diagrams.md`**](architecture/diagrams.md): Sơ đồ kiến trúc Mermaid hiển thị trực tiếp trên GitHub.
- [**`diagrams/`**](architecture/diagrams/): Thư mục chứa các sơ đồ HTML tương tác (`architecture.html`).
- [**`db-schema.md`**](architecture/db-schema.md): Quy trình thiết kế database code-first, quy tắc đặt tên và quản lý migration bằng Alembic.
- [**`db-tables.md`**](architecture/db-tables.md): Data Dictionary chi tiết 51 bảng cơ sở dữ liệu, danh sách cột, kiểu dữ liệu, ràng buộc khóa ngoại, pgvector embedding và indexes.
- [**`api-integration.md`**](architecture/api-integration.md): Bản đồ tích hợp API giữa Frontend và Backend, contract payloads, cơ chế xác thực cookie/token và xử lý lỗi.
- [**`scenario-builder.md`**](architecture/scenario-builder.md): Đặc tả Agent tự động trích xuất thông tin tài liệu dự án để dựng kịch bản và các nhánh phản đối của khách hàng.
- [**`scenario-tree.md`**](architecture/scenario-tree.md): Cấu trúc dữ liệu cây hội thoại, node kịch bản, chuyển trạng thái persona và điều kiện rẽ nhánh.
- [**`vision-mediapipe.md`**](architecture/vision-mediapipe.md): Tích hợp MediaPipe Face Landmarker phân tích biểu cảm và ánh mắt qua camera Web Worker.

### 3. Vận hành & Triển khai (`docs/operations/`)
Hướng dẫn hạ tầng, triển khai, gói dịch vụ và kiểm soát hệ thống:
- [**`deploy-gcp.md`**](operations/deploy-gcp.md): Hướng dẫn triển khai production toàn diện trên Google Cloud Platform Compute Engine và Docker Compose.
- [**`deploy-manual.md`**](operations/deploy-manual.md): Quy trình triển khai thủ công từng service và xử lý sự cố.
- [**`platform-admin.md`**](operations/platform-admin.md): Hướng dẫn vận hành bảng điều khiển Quản trị nền tảng (Platform Admin), quản lý tenant và phân bổ hạn mức.
- [**`billing.md`**](operations/billing.md): Mô hình gói dịch vụ (Free/Growth/Enterprise), FinOps định giá chi phí LLM/TTS/STT và hạn mức doanh nghiệp.
- [**`release-readiness.md`**](operations/release-readiness.md): Tiêu chí nghiệm thu và checklist sẵn sàng phát hành.

### 4. Đánh giá & Benchmarks (`docs/eval/`)
Chứng từ thực nghiệm, đo đạc hiệu năng, chi phí và chất lượng AI:
- [**`index.md`**](eval/index.md): Mục lục dẫn tới toàn bộ báo cáo benchmark, smoke test và số liệu đo đạc thực tế.
- [**`project-metrics.md`**](eval/project-metrics.md): Báo cáo số liệu tổng thể dự án (SLOC, test count, API endpoints, schema entities).
- [**`ai-cost-pricing.md`**](eval/ai-cost-pricing.md): Phân tích chi phí vận hành AI, benchmark các mô hình hỗn hợp (Gemini Flash, GPT-4o-mini, Qwen, DeepSeek).
- [**`qwen-embedding.md`**](eval/qwen-embedding.md): Thực nghiệm benchmark mô hình embedding Qwen vs OpenAI, độ chính xác truy xuất chunk RAG.
- [**`persona-simulation.md`**](eval/persona-simulation.md): Khung đánh giá kỹ năng Sale & metrics mô phỏng hành vi persona khách hàng AI.
- [**`rubric-customization.md`**](eval/rubric-customization.md): Hướng dẫn Lead tùy biến tiêu chí chấm điểm (rubric) theo đặc thù dự án BĐS.
- [**`rubric-report.md`**](eval/rubric-report.md): Báo cáo chức năng chấm điểm theo tiêu chí rubric động.

### 5. Lịch sử & Hồi cứu (`docs/history/`)
Ghi nhận tiến trình phát triển và kiểm chứng commit:
- [**`worklog.md`**](history/worklog.md): Lịch sử commit được trích xuất từ Git và tổng hợp tiến độ công việc theo các mốc phát triển.
- [**`journal.md`**](history/journal.md): Development Journal — nhật ký hồi cứu quá trình phát triển sản phẩm của nhóm P-048.

---

### 6. Công cụ Kỹ thuật & Trợ lý AI (`.claude/skills/` & `.claude/agents/`)
Hệ thống skills và subagents tự động hóa hỗ trợ quy trình phát triển chuẩn mực:
- [**`spec-writer`**](../.claude/skills/spec-writer/SKILL.md): Kỹ năng hướng dẫn xây dựng đặc tả kỹ thuật chuẩn hóa (FastAPI endpoints, Pydantic v2 schemas, SQLAlchemy 2.0 models, Alembic migrations, đồng bộ Data Dictionary `docs/architecture/db-tables.md` và NFRs). Kích hoạt: `/spec-writer`.
- [**`quality-gates`**](../.claude/skills/quality-gates/SKILL.md): Kỹ năng thực thi Definition of Ready (DoR) và Definition of Done (DoD) qua chuỗi kiểm thử 6 bước (git fetch sync, ruff 0 lỗi, pytest 100%, alembic check, frontend typecheck, quét design tokens, cấm tự ý commit/push). Kích hoạt: `/quality-gates`.
- [**`bug-reporter`**](../.claude/skills/bug-reporter/SKILL.md): Kỹ năng khởi tạo báo cáo lỗi chuẩn hóa với đầy đủ ngữ cảnh multi-tenant (tenant_id từ server auth, vai trò Trainee/Lead/Admin), session hội thoại (chat/voice), token usage, latency và traces fact-check F-08. Kích hoạt: `/bug-reporter`.
- [**`design-system-reviewer`**](../.claude/skills/design-system-reviewer/SKILL.md): Kỹ năng và agent chuyên trách rà soát tuân thủ Design Tokens SaasAble Enterprise từ `src/frontend/app/globals.css`, cấm hardcode hex `#...`, và bảo vệ token cảnh báo F-08 (`--dm-flag`). Kích hoạt: `/design-system-reviewer` hoặc agent `design-system-reviewer`.
- [**`code-reviewer`**](../.claude/agents/code-reviewer.md): Agent chuyên trách đánh giá thay đổi code đối với các ràng buộc bất biến (Hard Constraints), backend/frontend standards và bảo mật. Kích hoạt: `/review`.

