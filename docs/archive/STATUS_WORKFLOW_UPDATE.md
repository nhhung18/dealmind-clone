# Báo cáo tiến độ: Tách Admin hệ thống & Khép kín Luồng đào tạo

> Lưu trữ ngày 18/10/2026: kế hoạch/báo cáo lịch sử, không phải nguồn trạng thái hiện tại.
> Đối chiếu [STATUS.md](../STATUS.md) và [UI_FLOW.md](../UI_FLOW.md); checklist cũ không chứng minh tính năng đã hoàn tất.

> Ngày thực hiện: 2026-10-03  
> Trạng thái: Hoàn tất toàn bộ các mục tiêu, test backend & frontend đạt 100%.

---

## 1. Tách Admin hệ thống khỏi quyền trong Tenant

### Vấn đề trước đây
Trước đây, vai trò `admin` bị bó hẹp trong phạm vi một tenant duy nhất, không có khái niệm Super Admin / Platform Admin để quản trị đa công ty (multi-tenancy) và không có cơ chế can thiệp có ngữ cảnh rõ ràng.

### Giải pháp đã triển khai
1. **Contract quyền Platform (`src/backend/api/platform.py`, `services/platform.py`)**:
   - Vai trò `admin` là **System Admin (Quản trị hệ thống)**.
   - Quản lý danh sách các công ty/khách hàng qua API:
     - `GET /api/v1/platform/tenants`: Liệt kê tất cả các tenant kèm số lượng người dùng, phiên luyện và trạng thái hoạt động.
     - `POST /api/v1/platform/tenants`: Khởi tạo công ty mới nguyên tử (atomic transaction).
     - `PATCH /api/v1/platform/tenants/{id}`: Kích hoạt hoặc đình chỉ công ty (`is_active = false`). Khi một công ty bị đình chỉ, hệ thống lập tức thu hồi toàn bộ session token của thành viên trong công ty đó và chặn gọi API fact-check.
2. **Ngữ cảnh công ty rõ ràng (`X-Tenant-ID`)** — *đã bỏ: quản trị hệ thống không còn vào dữ liệu nội bộ công ty*:
   - Khi Admin hệ thống xem hoặc can thiệp dữ liệu của một công ty cụ thể (như dự án, đội nhóm, cấu hình), bắt buộc truyền header `X-Tenant-ID: <tenant_id>`.
   - Admin hệ thống ở tenant gốc (home tenant) vẫn có thể thao tác trên tenant mục tiêu mà không bị nhầm lẫn dữ liệu.
   - Lead hoặc trainee cố tình truyền `X-Tenant-ID` của công ty khác sẽ bị từ chối `403 Forbidden` (`backend.services.auth`).
   - Trên Frontend: mỗi công ty có không gian riêng ở `/admin/cong-ty/<mã>/…`; mã công ty trong URL được gửi thành `X-Tenant-ID` (đã bỏ `CompanySwitcher` và cookie chọn công ty dùng chung).
3. **Lưu lịch sử can thiệp (Audit Trail)**:
   - Khi Admin hệ thống can thiệp vào tài nguyên của một tenant, bản ghi `audit_log` ghi nhận `actor_id = None`, kèm trường metadata `operator: {"id": admin.id, "home_tenant_id": admin.tenant_id}`. Đảm bảo phân biệt rõ ràng giữa hành động của người nội bộ công ty và hành động can thiệp của Quản trị hệ thống.

---

## 2. Quản lý nội bộ công ty (Lead phụ trách)

1. **Người phụ trách công ty (`is_tenant_owner`)** — *đã thay bằng vai trò `company_admin` ở migration `0008`; xem `docs/STATUS.md`*:
   - Bổ sung cột `users.is_tenant_owner` (boolean) với ràng buộc DB: `NOT is_tenant_owner OR role = 'lead'`.
   - Chỉ Admin hệ thống mới có quyền chỉ định hoặc thay đổi người phụ trách công ty.
   - Lead phụ trách công ty có quyền:
     - Quản lý cơ cấu đội nhóm (`/api/v1/admin/teams`).
     - Quản lý danh mục dự án (`/api/v1/admin/projects`).
     - Phân công nhóm vào dự án (`PUT /api/v1/admin/teams/{id}/projects`).
     - Quản lý cấu hình chung (`tenant_settings`) và khung đánh giá (`rubric_versions`).
     - Xem danh sách nhân sự để phân nhóm.
2. **Lead thường (Team Lead)**:
   - Các lead khác chỉ có quyền quản lý nhóm mà mình làm trưởng nhóm (`lead_id`), duyệt bài, chấm điểm và gửi góp ý cho sale trong nhóm.
   - Không có quyền truy cập quản lý toàn công ty hoặc xem dữ liệu của nhóm khác.
3. **Giới hạn phạm vi**:
   - Tuân thủ chỉ đạo: Lead phụ trách công ty **không** cấp tài khoản cho sale từ màn hình này (chức năng thêm/sửa tài khoản sale do bên khác đảm nhận).

---

## 3. Hoàn thiện luồng khởi tạo công ty

1. **Khởi tạo công ty nguyên tử (`POST /api/v1/platform/tenants`)**:
   - Admin hệ thống gửi thông tin: `id`, `name`, `owner_email`, `owner_name`, `owner_password`.
   - Trong cùng một transaction:
     - Tạo bản ghi `tenants`.
     - Tạo tài khoản người phụ trách (role `lead`, `is_tenant_owner=True`).
     - Khởi tạo khung đánh giá chuẩn (`rubric_versions` 4 trục mặc định).
     - Khởi tạo thiết lập công ty (`tenant_settings`).
     - Nếu có lỗi (ví dụ trùng email), rollback hoàn toàn, không để lại dữ liệu dở dang.
2. **Phân công nhóm vào dự án (`src/backend/api/project_hub.py`, `team_projects`)**:
   - Bảng trung gian `team_projects (tenant_id, team_id, project_id)` với 2 khóa ngoại kép ràng buộc cùng tenant.
   - Hàm `accessible_project_ids(db, user)` đảm bảo Lead và Sale chỉ truy cập các dự án mà nhóm của họ được giao.

---

## 4. Nối luồng đào tạo trong từng công ty (Độ ưu tiên cao nhất)

Toàn bộ vòng lặp đào tạo đã được kết nối khép kín từ đầu đến cuối:
1. **Lead chọn tài liệu của dự án**:
   - Chọn các tài liệu đã lập chỉ mục và còn hiệu lực (`effective_from` / `effective_to`) thông qua `/api/v1/lead/documents` và `project_documents.studio_source`.
2. **Công bố kịch bản (`scenario_publication.py`)**:
   - Trích xuất claim, xây dựng cây kịch bản trong xưởng kịch bản, đo cổng chất lượng.
   - Khi duyệt công bố, lưu snapshot bất biến `artifact` vào `scenario_versions.artifact`.
   - Trigger database PostgreSQL `preserve_published_source` ngăn chặn sửa đổi snapshot sau khi đã duyệt.
3. **Giao bài (`lead.assignments`)**:
   - Lead giao bài cho sale, ghim chính xác phiên bản kịch bản đã duyệt (`assignments.scenario_version_id`).
4. **Sale luyện tập (`practice-chat`)**:
   - Sale vào phòng luyện (text chat hoặc gọi thoại), có thể chọn bài được giao hoặc luyện tự do.
   - Quá trình luyện ghi nhận từng lượt thoại (`session_turns`) và kiểm chứng thông tin (`fact_checks`).
5. **Hệ thống chấm điểm (`scoring.py`)**:
   - Khi kết thúc phiên (`POST /api/v1/trainee/practice-chat/{id}/end`), hệ thống kích hoạt tự động:
     - Chấm điểm 4 trục năng lực theo khung rubric đã ghim khi mở phiên.
     - Trích xuất bằng chứng nguyên văn lời sale (`quote`) đã đối chiếu với lượt nói thực tế.
     - Phạt trừ điểm với khẳng định sai thông tin dự án có dẫn chứng đối chiếu.
     - Tự động phân loại đưa vào hàng đợi duyệt của Lead (`review_queue`): sát ngưỡng (`borderline`), có lỗi thông tin / cờ vi phạm (`flagged`), hoặc rút mẫu ngẫu nhiên (`sample`).
     - Xử lý lỗi an toàn: Nếu mô hình chấm điểm gặp sự cố, phiên vẫn được bảo toàn với `scoring_status = 'error'`, không mất dữ liệu hội thoại và cho phép sale bấm **"Thử chấm lại"** (idempotent retry).
6. **Lead review và phản hồi**:
   - Lead vào hàng đợi `/lead/hang-doi` xem lại hội thoại, dẫn chứng fact-check và điểm máy đề xuất.
   - Sửa điểm (bắt buộc nêu lý do), chốt điểm (`finalized`) và gửi nhận xét góp ý (`feedback`).
7. **Sale nhận kết quả**:
   - Sale nhận góp ý tại hòm thư `/trainee/gop-y` và xem báo cáo chi tiết phiên luyện tại `/trainee/bao-cao`.

---

## 5. Tách Dashboard theo mục đích

1. **Dashboard Admin hệ thống (`GET /api/v1/platform/dashboard` & UI `/admin/cong-ty`)**:
   - Tổng quan số lượng công ty (đang hoạt động / bị đình chỉ).
   - Tình trạng các dịch vụ cốt lõi (Database, Ollama Embedding, ElevenLabs STT).
   - Mức độ sử dụng tài nguyên (tổng người dùng, tổng phiên luyện).
   - Danh sách chi tiết các công ty và nút chuyển ngữ cảnh/đình chỉ.
2. **Dashboard Lead (`GET /api/v1/admin/analytics` & `/api/v1/lead/team` & UI `/lead`)**:
   - Phân tích hiệu quả đào tạo theo từng nhóm do lead phụ trách hoặc toàn công ty (với lead phụ trách).
   - Điểm trung bình 5 phiên gần nhất, điểm theo từng trục năng lực, tỷ lệ đạt chứng chỉ, số lỗi thông tin trong 30 ngày.
   - Luôn đảm bảo phạm vi dữ liệu trong đúng tenant của lead.
3. **Dashboard Sale (`GET /api/v1/trainee/progress` & UI `/trainee`)**:
   - Tiến độ cá nhân: số phiên đã hoàn thành, điểm cao nhất, tiến độ bài tập được giao, huy hiệu và chứng chỉ đã đạt.

---

## 6. Kết quả kiểm thử & xác minh

- **Backend Pytest**:
  - `373/373 passed` (1 skipped do tùy chọn local vision test).
  - Bao gồm các bộ test mới: `test_platform.py`, `test_project_hub.py`, `test_training_link.py`, `test_scoring.py`, `test_tenant_suspension_race.py`.
- **Backend Linting**:
  - `ruff check src tests`: Tất cả các kiểm tra đều sạch (`All checks passed!`).
- **Database Schema**:
  - `tests/test_db_schema.py`: 9/9 passed.
  - Chuỗi migration Alembic liên tục: `0001 -> 0002 -> 0003 -> 0004 -> 0005 -> 0006`.
- **Frontend Test**:
  - `practice-chat.test.mjs`: `8/8 passed`.
  - `call-room.test.mjs`: `22/22 passed` (đã khắc phục lỗi encoding ký tự tiếng Việt và truyền catalog assignment).
- **Frontend Typecheck & Build**:
  - `npm run typecheck`: 0 lỗi.
  - `npm run build`: Hoàn thành thành công, sinh static/dynamic cho toàn bộ 52 routes.
