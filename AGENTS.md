# DealMind AI Agent

## Mục tiêu

DealMind là nền tảng AI Sales Coaching & Role-play đa doanh nghiệp (Multi-tenant)
bằng hội thoại AI, kiểm chứng phát ngôn theo tài liệu của doanh nghiệp và chấm điểm có bằng chứng.

## Hệ thống Quy tắc Modular (`.claude/rules/`)

Toàn bộ quy tắc cốt lõi đã được module hóa. AI bắt buộc phải tuân thủ:
- **Quy trình Git & Cập nhật trạng thái**: [`.claude/rules/git-workflow.md`](.claude/rules/git-workflow.md)
  - Phải kiểm tra GitHub ở nhánh hiện tại (`git fetch`) trước khi thực hiện tác vụ thay đổi file; nếu có commit mới, bắt buộc yêu cầu người dùng pull về trước.
  - Tuyệt đối không tự ý commit hoặc push code (`git commit`, `git push`). Quyền này chỉ thuộc về người dùng.
  - Bắt buộc cập nhật `docs/STATUS.md` sau khi hoàn tất sửa code/test/schema/config.
- **Ràng buộc bất biến**: [`.claude/rules/hard-constraints.md`](.claude/rules/hard-constraints.md)
- **Tiêu chuẩn Backend**: [`.claude/rules/backend.md`](.claude/rules/backend.md)
- **Tiêu chuẩn Frontend**: [`.claude/rules/frontend.md`](.claude/rules/frontend.md)

## Đọc trước khi sửa

1. Đọc `docs/STATUS.md` để biết phần nào đã chạy thật, đang dùng dữ liệu mẫu hoặc chưa triển khai.
2. Tra cứu tài liệu theo domain qua `docs/README.md` và chỉ mục `docs/CONTEXT_INDEX.json`:
   - Nghiệp vụ hoặc phạm vi sản phẩm: `docs/product/prd.md`.
   - Kiến trúc, luồng dữ liệu, ranh giới hệ thống: `docs/architecture/overview.md`.
   - Bảng, quan hệ, migration: `docs/architecture/db-schema.md`; từng cột: `docs/architecture/db-tables.md`.
   - Luồng giao diện: `docs/product/ui-flow.md`.
   - Chi tiết frontend: `src/frontend/README.md`.
   - Đánh giá & Benchmarks: `docs/eval/index.md`.
3. Đọc file nguồn liên quan và tìm tất cả caller trước khi thay đổi logic dùng chung.

## Cấu trúc chính

- `src/backend/`: FastAPI, LangGraph agent, RAG và fact-check engine.
- `src/frontend/`: Next.js 15 App Router, giao diện marketing và ba khu vực vai trò (Trainee, Lead, Admin).
- `tests/`: Test backend, API và RAG.
- `mock-documents/`: Tài liệu dự án và bộ ca fact-check mẫu.
- `docker/`, `docker-compose.yml`: PostgreSQL/pgvector, MinIO, Caddy.
- `docs/`: Tài liệu hệ thống phân theo domain (`product/`, `architecture/`, `operations/`, `eval/`, `history/`).
- `eval/`: Bằng chứng, log và kết quả đánh giá thực nghiệm.

## Lệnh chuẩn

```bash
# Chạy toàn hệ thống trên Windows/Git Bash
./dev.sh

# Backend
PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest
ruff check src tests

# Database: áp migration và kiểm tra model khớp DB
./.venv/Scripts/python.exe -m alembic upgrade head
./.venv/Scripts/python.exe -m alembic check

# Frontend
cd src/frontend
npm run typecheck -- --incremental false
npm run build
```

Sau `./dev.sh`:
- Frontend: <http://localhost:3000>
- API docs: <http://localhost:8000/docs>

## Nguồn sự thật

- Yêu cầu sản phẩm: `docs/product/prd.md`.
- Trạng thái triển khai: `docs/STATUS.md`.
- Backend API: `src/backend/api/routes.py`, `src/backend/api/auth.py`, `src/backend/api/admin_users.py`, `src/backend/api/admin.py`, `src/backend/api/lead.py`, `src/backend/api/trainee.py` và `src/backend/models/schemas.py`.
- Schema database (code-first): model trong `src/backend/db/models/`, migration Alembic trong `src/backend/db/migrations/`; quy trình sửa ở `docs/architecture/db-schema.md`.
- Điều hướng và quyền frontend: `src/frontend/lib/app-nav.ts` và `src/frontend/lib/roles.ts`.
- Design token: `src/frontend/app/globals.css`.
- Dữ liệu demo: `src/frontend/lib/demo/`.

Khi tài liệu mâu thuẫn với code đang chạy, xác minh bằng test rồi cập nhật tài liệu trong cùng thay đổi.

## Hoàn tất công việc

- Chạy kiểm tra nhỏ nhất có khả năng bắt lỗi của thay đổi.
- Đảm bảo toàn bộ kiểm thử nội bộ (Ruff linting, Pytest, Frontend typecheck) đều đạt.
- Không ghi một tính năng là hoàn thành nếu chưa chạy kiểm tra tương ứng.
