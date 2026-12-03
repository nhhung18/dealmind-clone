# DealMind AI Agent

## Mục tiêu

DealMind là nền tảng AI Sales Coaching & Role-play đa doanh nghiệp (Multi-tenant)
bằng hội thoại AI, kiểm chứng phát ngôn theo tài liệu của doanh nghiệp và chấm điểm có bằng chứng.

## Quy trình trước khi bắt đầu công việc (áp dụng cho task thay đổi file)

1. **Kiểm tra commit mới trên GitHub**: Đối với các tác vụ làm thay đổi file, trước khi bắt đầu phải kiểm tra trên GitHub ở nhánh hiện tại xem có commit mới hay không (`git fetch`, so sánh nhánh hiện tại với tracking branch/origin tương ứng). Các tác vụ chỉ hỏi đáp về dự án hoặc không thay đổi file thì không cần kiểm tra.
2. **Yêu cầu pull khi có cập nhật**: Nếu remote có commit mới, dừng lại ngay, thông báo chi tiết danh sách commit mới và yêu cầu người dùng kéo code về (`git pull`).
3. **Chỉ làm việc sau khi đồng bộ**: Tuyệt đối không được thực hiện bất kỳ thao tác sửa đổi file nào cho đến khi người dùng đã pull và nhánh làm việc đã được đồng bộ hoàn toàn với remote.

## Đọc trước khi sửa

1. Đọc `docs/STATUS.md` để biết phần nào đã chạy thật, đang dùng dữ liệu mẫu hoặc
   chưa triển khai.
2. Đọc file nguồn liên quan và tìm tất cả caller trước khi thay đổi logic dùng chung.
3. Chỉ đọc tài liệu đúng phạm vi:
   - Nghiệp vụ hoặc phạm vi sản phẩm: `docs/PRD.md`.
   - Kiến trúc, luồng dữ liệu, ranh giới hệ thống: `docs/ARCHITECTURE.md`.
- Bảng, quan hệ, migration: `docs/DB_SCHEMA.md`; từng cột: `docs/DB_TABLES.md`.
   - Luồng giao diện: `docs/UI_FLOW.md`.
   - Chi tiết frontend: `src/frontend/README.md`.
   - Quy tắc làm việc bắt buộc: `docs/AI_RULES.md`.

Không tự động đọc toàn bộ `docs/guide/`; đây là tài liệu tham khảo của khóa học,
không phải nguồn sự thật của DealMind.

## Cấu trúc chính

- `src/backend/`: FastAPI, LangGraph mẫu, RAG và fact-check.
- `src/frontend/`: Next.js App Router, giao diện marketing và ba khu vực vai trò.
- `tests/`: test backend, API và RAG.
- `mock-documents/`: tài liệu dự án và bộ ca fact-check mẫu.
- `docker/`, `docker-compose.yml`: PostgreSQL/pgvector, backend, Ollama, pgAdmin.
- `eval/`: bằng chứng và kết quả đánh giá.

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

- Yêu cầu sản phẩm: `docs/PRD.md`.
- Trạng thái triển khai: `docs/STATUS.md`.
- Backend API: `src/backend/api/routes.py`, `src/backend/api/auth.py`,
  `src/backend/api/admin_users.py`, `src/backend/api/admin.py`,
  `src/backend/api/lead.py`, `src/backend/api/trainee.py` và
  `src/backend/models/schemas.py`.
- Schema database (code-first): model trong `src/backend/db/models/`, migration
  Alembic trong `src/backend/db/migrations/`; quy trình sửa ở `docs/DB_SCHEMA.md`.
- Điều hướng và quyền frontend: `src/frontend/lib/app-nav.ts` và
  `src/frontend/lib/roles.ts`.
- Design token: `src/frontend/app/globals.css`.
- Dữ liệu demo: `src/frontend/lib/demo/`.
- Cấu hình môi trường mẫu: `.env.example`, `src/frontend/.env.example` và
  `src/frontend/.env.local.example`.

Khi tài liệu mâu thuẫn với code đang chạy, xác minh bằng test rồi cập nhật tài
liệu trong cùng thay đổi.

## Ràng buộc không được phá

- Phải kiểm tra GitHub ở nhánh hiện tại trước khi thực hiện tác vụ thay đổi file; nếu có commit mới,
  bắt buộc yêu cầu người dùng pull về trước, không được tự ý sửa đổi khi chưa đồng bộ (task chỉ hỏi đáp không cần check).
- Không commit secret, `.env` hoặc đưa khóa server vào biến `NEXT_PUBLIC_*`.
- Fact-check phải cô lập tenant; tenant được suy ra từ API key, không nhận từ
  request body.
- Fact-check có kết luận đúng/sai phải dẫn lại đúng chunk đã truy xuất.
- Không có tự đăng ký: quản trị hệ thống cấp quản trị công ty (`/api/v1/platform/tenants/{id}/admins`),
  quản trị công ty cấp lead/sale trong công ty mình (`/api/v1/admin/users`);
  API auth chỉ đăng nhập/đăng xuất, không nhận `role` hay `tenant_id` từ request.
- Route fact-check frontend phải giữ khóa ở server và không bật công khai với
  cơ chế đăng nhập demo.
- Không hiển thị thao tác ghi là thành công khi chưa có backend lưu dữ liệu.
- Không hard-code màu mới trong component nếu đã có design token phù hợp.
- Không thêm dependency hoặc abstraction nếu code hiện có hay thư viện chuẩn đã
  giải quyết được.

## Hoàn tất công việc

- Chạy kiểm tra nhỏ nhất có khả năng bắt lỗi của thay đổi.
- Nếu đã sửa code, test, schema, cấu hình chạy hoặc dependency, bắt buộc cập nhật
  `docs/STATUS.md` theo `docs/AI_RULES.md` trước khi kết thúc.
- Không ghi một tính năng là hoàn thành nếu chưa chạy kiểm tra tương ứng.

