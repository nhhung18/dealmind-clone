# Schema cơ sở dữ liệu

> Code-first: **model SQLAlchemy trong [`src/backend/db/models/`](../../src/backend/db/models/)
> là nguồn sự thật**. Migration Alembic sinh từ model bằng autogenerate. Tài liệu
> này giải thích thiết kế; mô tả từng bảng và từng cột ở [`db-tables.md`](db-tables.md).

## Quy trình sửa schema

```bash
# 1. Sửa model trong src/backend/db/models/*.py
# 2. Sinh migration (DATABASE_URL trỏ tới DB đã ở head)
./.venv/Scripts/python.exe -m alembic revision --autogenerate -m "mô tả ngắn"
# 3. ĐỌC LẠI file vừa sinh trong src/backend/db/migrations/versions/ (xem mục Giới hạn)
# 4. Cập nhật docs/architecture/db-tables.md cho bảng/cột vừa đổi
# 5. Áp và kiểm tra model khớp DB và khớp tài liệu
./.venv/Scripts/python.exe -m alembic upgrade head
./.venv/Scripts/python.exe -m alembic check        # phải báo "No new upgrade operations detected"
PYTHONPATH=src ./.venv/Scripts/python.exe -m pytest tests/test_db_schema.py
```

`test_data_dictionary_matches_models` báo đỏ nếu `db-tables.md` thiếu, thừa cột
hoặc ghi sai «Bắt buộc» so với model.

Giới hạn của autogenerate — phải viết tay trong migration:

- CHECK trên **bảng đã có sẵn** (bảng mới thì có).
- Trigger, function (quy tắc nghiệp vụ ở mục cuối).
- Thứ tự: bảng mới tham chiếu một constraint vừa thêm vào bảng cũ thì phải dời
  lệnh sửa bảng cũ lên trước.
- Khoá ngoại vòng (`use_alter=True`) bị bỏ khỏi `create_table` mà không được tạo
  lại — phải thêm `op.create_foreign_key` sau khi đủ bảng.

Tên constraint theo quy ước trùng tên Postgres tự đặt (`users_pkey`,
`users_email_key`, `users_tenant_id_fkey`…), nên 4 bảng RAG tạo bằng
`rag_schema.sql` khớp model mà không bị đòi đổi tên.

Migration hiện có:

| Revision | Nội dung |
| --- | --- |
| `0001` | Baseline viết tay: schema RAG như `rag_schema.sql`, dùng `IF NOT EXISTS` nên chạy được trên DB đã ingest |
| `0002` | Toàn bộ bảng ứng dụng, sinh từ model + phần viết tay (CHECK bảng cũ, khoá vòng, trigger) |
| `0003` | `auth_sessions` — phiên đăng nhập (autogenerate, không sửa tay) |
| `0004` | Phạm vi nền tảng: `tenants.is_active`, `team_projects` (và cờ `is_tenant_owner` đã bỏ ở `0009`) |
| `0005`–`0006` | Ghim bài luyện/ảnh chụp công bố, ghim rubric và lỗi chấm điểm |
| `0007` | `session_turns.score` — điểm từng câu trả lời của sale (autogenerate + CHECK viết tay) |
| `0008` | `documents.original_path` — khoá MinIO của file gốc tài liệu (autogenerate, không sửa tay) |
| `0009` | Vai trò `company_admin` (CHECK `users.role`), bỏ `users.is_tenant_owner` — viết tay, downgrade đổi quản trị công ty về lead có cờ |
| `5643bdfeefca` | Vận hành nền tảng: 10 bảng trong `platform.py`, migration autogenerate nối tiếp `0009`; không đổi dữ liệu công ty hiện hữu |

| `cf9a0077d201` | Autogenerate: metadata request/actor/session/job trong usage; thêm `notice_reads`, `platform_jobs`, `service_health`, `avatar_sessions` |
| `475c85640523` | Autogenerate: provider avatar và usage nullable để hỗ trợ renderer local |
| `db88ba7940fd` | Default avatar mới là `dh_live`; viết tay thay server default do autogenerate không so sánh default. Không sửa bản ghi cũ |
| `7b981b4c2b54`, `3bc46207151e` | Đăng ký Stripe theo tenant, chụp giá/tham chiếu người đăng ký cùng tenant; seed Free/Standard/Enterprise nếu mã chưa tồn tại, không đổi gói công ty cũ |
| `fef2d0eeb852` | Migration dữ liệu: Standard 10 giờ STT/tháng, Enterprise 50 giờ; chỉ sửa khóa voice_seconds_month của hai gói, giữ giá và các hạn mức khác |
| `13c393f3b580` | Snapshot nâng cấp Stripe trên tenant_subscriptions.upgrade; nullable, giữ nguyên đăng ký và dữ liệu hiện có |
| `8cdfae97e99f` | Hộp thư cá nhân `notifications`, FK kép tenant/người gửi/người nhận và index đếm chưa đọc; không thay đổi platform notices |
| `b470c91a820e` | Catalog FinOps: Standard/Enterprise giá, storage, ngân sách chung mới; bỏ trần phiên/STT mặc định, thêm Scale hợp đồng. Bổ sung/sửa rate mặc định cho lượt gọi mới; giữ override, giá thuê bao đã ký và snapshot usage |
| `d9a6f10b7c42` | Khôi phục quota phiên/STT, thêm TTS ký tự, lượt xử lý kịch bản và token ingestion trong JSONB limits; giữ giá và cấu hình riêng. Không thêm bảng/cột |
| `10f1894b0301` | Nguồn thanh toán trong platform_payments: manual/stripe_live/stripe_test/stripe_unknown; chỉ backfill manual khi có audit payment.record, giữ Stripe cũ chưa rõ đến khi đối soát. Index ngày trả/ngày ghi nhận phục vụ lịch sử phân trang |
| `4ecd8cf93fd3` | Thêm tenant_settings.hide_rubric_from_trainee, mặc định false; giữ dữ liệu và cách hiển thị hiện có |
| `971b2a630df7` | Nối hai nhánh c84f2e67a913 và 4ecd8cf93fd3 thành một head; không thêm thao tác schema hoặc dữ liệu |
| `fcc6aeeece13` | Rubric có published_at/source, tiêu chí con trong rubric_axes.criteria; điểm trục nullable kèm not_assessed_reason và CHECK. Backfill rubric cũ là đã áp dụng; downgrade bị chặn khi còn điểm trục chưa đánh giá để không biến chúng thành 0 |
| `7a14d9efeba6` | Rubric 1–30 tiêu chí tùy công ty, thang số nguyên 0–1000 hoặc binary 0/1, thứ tự và total_scale. Giữ điểm cũ/thang 100, backfill thứ tự bốn trục cũ; thay CHECK viết tay, chặn downgrade nếu có rubric động |
| `170b8fd21216` | Nối hai nhánh current/showcase `b91f3c7d2e40` và rubric `7a14d9efeba6` sau khi lấy stash thành một head; merge revision không thêm thao tác schema hoặc dữ liệu |
| `5b5be88a7195` | Thêm name/deleted_at nullable cho rubric; API lấy tên tài liệu làm mặc định cho bản cũ. Xoá mềm giữ tham chiếu phiên/điểm, chặn downgrade khi có bản đã xoá để tránh đưa chúng trở lại danh sách |

Migration dữ liệu `c84f2e67a913`: giá catalog sau đo mixed-model, guard nội bộ
3/35/105/305 USD; thêm rate Terra/GPT-4.1/cache-write còn thiếu và audit định giá.
Giữ giá/rate riêng, quota công khai, snapshot usage và thuê bao đã ký. Không đổi schema.

`notifications` lưu thông báo cá nhân theo tenant và recipient. Category dùng text + CHECK
(`assignment`, `feedback`, `review`, `scoring`, `system_alert`); `is_read` nhất quán với
`read_at`. Index hộp thư sắp theo `(created_at DESC, id DESC)` và index partial
`NOT is_read` theo tenant/recipient phục vụ badge. Xóa người nhận xóa thông báo;
xóa người gửi chỉ đặt `sender_id` NULL, giữ tenant và nội dung.

Dispatcher gửi sau khi nghiệp vụ đã commit, trong Session/transaction riêng; lỗi ghi
chỉ log loại lỗi, không rollback nghiệp vụ. Đây là giao nhận best-effort: tiến trình
dừng giữa hai commit hoặc lỗi DB có thể mất thông báo, chưa có outbox/retry bền vững.
API `/api/v1/notifications` hỗ trợ `limit` (1–100), `offset` và `unread`; luôn suy ra
tenant/recipient từ phiên xác thực. PATCH `/{id}/read` và POST `/mark-all-read` giữ
thời điểm đọc đầu tiên; GET `/unread-count` trả tổng chưa đọc, không phụ thuộc trang.

`notice_reads` khóa chính `(notice_id, user_id)`, FK kép `(tenant_id, user_id)` và
cascade theo thông báo/user. `avatar_sessions` FK kép tới phiên luyện cùng tenant;
thời gian quan sát do server tính qua heartbeat, không dùng để tính phí.
`platform_jobs` có unique index khi queued/running theo tenant/kind/target, claim
nguyên tử và lease năm phút. Snapshot payload/result chỉ phục vụ worker và API
lead đã kiểm quyền; API platform luôn loại hai cột này. Hết lease chuyển failed,
không tự chạy lại provider. Metadata usage không có FK tới phiên/job để giữ lịch
sử khi dọn nghiệp vụ. Dữ liệu trước migration không được suy đoán ID để backfill.

## Nguyên tắc thiết kế

- **Cô lập tenant bằng khoá ngoại.** Mọi bảng có `tenant_id`, và khoá ngoại luôn đi
  kèm nó — `(tenant_id, user_id) → users(tenant_id, id)` — nên một dòng không thể
  trỏ sang dữ liệu tenant khác, kể cả khi code API quên lọc.
- **Không lưu số tính được.** Điểm trung bình, trục yếu nhất, «lâu không dùng»,
  số tháng làm việc, trạng thái chặng, tiêu chí chứng nhận, kappa đều tính khi
  đọc — giống cách frontend đang tính từ `lib/demo/`.
- **Chụp lại theo phiên bản.** Claim, nút và nhánh gắn với `scenario_versions`;
  phiên luyện gắn với đúng phiên bản đã dùng. Tài liệu đổi sau đó không làm sai
  lịch sử chấm.
- **Trích dẫn không mất khi ingest lại.** `rag.ingest_directory` xoá và tạo lại
  chunk, nên claim và fact-check giữ nguyên câu trích (`source_span`,
  `evidence_quote`); `chunk_id` chỉ bị đặt NULL (`ON DELETE SET NULL (chunk_id)`).
- **Trạng thái là `text` + CHECK**, không dùng ENUM, để thêm giá trị không cần
  migration khoá bảng. Dữ liệu đọc/ghi nguyên khối (báo cáo cổng đo, ngưỡng điểm
  của rubric, chân dung khách đã bốc) để `jsonb`.

## Sơ đồ quan hệ

Rút gọn: chỉ các quan hệ chính, bỏ `tenant_id` và quan hệ tới `tenants`.

```mermaid
erDiagram
    projects ||--o{ documents : ""
    documents ||--o{ doc_chunks : ""
    teams ||--o{ users : "thành viên"
    users ||--o| teams : "trưởng nhóm"

    projects ||--o{ scenarios : ""
    scenarios ||--o{ scenario_versions : "mỗi lần sinh cây"
    scenario_versions ||--o{ scenario_claims : ""
    scenario_versions ||--o{ tree_nodes : "ô = sale nói"
    scenario_versions ||--o{ tree_edges : "nhánh = khách nói"
    tree_nodes ||--o{ node_claims : ""
    scenario_claims ||--o{ node_claims : ""
    scenario_versions ||--o{ gate_reports : "cổng đo"
    documents ||--o{ scenario_claims : "trích từ"

    scenario_versions ||--o{ practice_sessions : "chỉ bản đã duyệt"
    users ||--o{ practice_sessions : "sale luyện"
    customer_personas ||--o{ practice_sessions : ""
    practice_sessions ||--o{ session_turns : ""
    session_turns ||--o{ fact_checks : ""
    practice_sessions ||--o| session_scores : ""
    session_scores ||--o{ session_axis_scores : "tiêu chí rubric ghim"
    session_axis_scores ||--o{ score_evidence : ""
    session_axis_scores ||--o{ score_overrides : "lead chỉnh"
    practice_sessions ||--o{ review_queue : ""
    rubric_versions ||--o{ rubric_axes : ""

    training_stages ||--o{ stage_lessons : ""
    assignments ||--o{ practice_sessions : ""
```

## Bảng theo màn hình

51 bảng, chia 7 file model.

| Nhóm (file model) | Bảng | Màn frontend dùng |
| --- | --- | --- |
| **Tri thức** (`knowledge.py`) | `tenants`, `projects`, `documents`, `doc_chunks` | Admin: Dự án, Kho tài liệu · Sale: Tài liệu sản phẩm · Fact-check |
| **Tổ chức** (`org.py`) | `users`, `teams`, `tenant_settings` | Admin: Tài khoản & phân quyền, Cơ cấu đội nhóm, Cấu hình chung |
| | `auth_sessions` | Đăng nhập, đăng xuất (`/api/v1/auth/*`) |
| | `rubric_versions`, `rubric_axes` | Admin: Khung đánh giá |
| **Kịch bản** (`scenario.py`) | `customer_personas` | Admin: Kịch bản & chân dung khách |
| | `scenarios`, `scenario_versions`, `scenario_claims`, `tree_nodes`, `node_claims`, `tree_edges`, `gate_reports` | Lead: Kịch bản của nhóm (tài liệu → claim → cây → cổng đo → duyệt) · Sale: Kho kịch bản |
| **Huấn luyện** (`training.py`) | `training_stages`, `stage_lessons`, `lesson_completions` | Sale: Lộ trình huấn luyện |
| | `document_reads` | Sale: Tài liệu sản phẩm (đã đọc) · tiêu chí chứng nhận |
| | `assignments` | Lead: Giao bài luyện |
| | `certifications` | Sale/Lead: Chứng nhận dự án, Tiến độ chứng nhận |
| **Luyện & chấm** (`practice.py`) | `practice_sessions`, `session_turns` | Sale: Phòng luyện tin nhắn, Phòng gọi thoại |
| | `fact_checks` | Cảnh báo nói sai trong phòng luyện và báo cáo |
| | `session_scores`, `session_axis_scores`, `score_evidence` | Sale: Báo cáo phiên, Lịch sử & tiến bộ · Lead: Thẩm định phiên |
| | `score_overrides`, `feedback` | Lead: Góp ý & chỉnh điểm · Sale: Góp ý của trưởng nhóm · Admin: Chất lượng chấm điểm (kappa) |
| | `review_queue` | Lead: Hàng đợi duyệt |
| | `audit_log` | Admin: Nhật ký hệ thống |
| **Nền tảng** (`platform.py`) | `service_plans`, `company_profiles`, `platform_payments`, `service_rates`, `usage_events` | Admin hệ thống: vòng đời, hạn mức, thanh toán, sử dụng/chi phí |
| | `notice_reads`, `platform_jobs`, `service_health`, `avatar_sessions` | Đồng bộ đã đọc, lịch sử tác vụ, kiểm tra provider, vòng đời DH_live |
| | `platform_audit`, `platform_notices` | Nhật ký toàn nền tảng, thông báo theo tenant |
| | `user_security`, `login_throttles`, `activation_tokens` | Chống đăng nhập sai, kích hoạt và bảo mật cá nhân; cột MFA cũ không còn sử dụng |
| **Thông báo cá nhân** (`notifications.py`) | `notifications` | Chuông thông báo: bài luyện, góp ý, thẩm định, điểm số; tách biệt broadcast nền tảng |

Ánh xạ trạng thái của màn lead «Kịch bản của nhóm»:

| Trên màn hình | Trong DB |
| --- | --- |
| Qua cổng đo | `scenario_versions.status = 'approved'` và `gate_passed = true` |
| Lead duyệt dù còn lỗi | `status = 'approved'`, `gate_passed = false`, có `approval_note` |
| Chưa đạt — chưa duyệt | `status = 'draft'` |
| Phiên bản sale đang luyện | `scenarios.live_version_id` |

## Quy tắc nghiệp vụ do database chặn

Có test cho từng quy tắc trong [`tests/test_db_schema.py`](../tests/test_db_schema.py).

| Quy tắc | Cơ chế |
| --- | --- |
| Duyệt khi cổng đo chưa đạt thì phải có lý do | CHECK `scenario_versions_approval_check` |
| Cây đã duyệt không sửa được claim, nút, nhánh | Trigger `forbid_change_to_frozen_tree` |
| Bản đã duyệt không quay về nháp | Trigger `forbid_unapprove` |
| Sale chỉ luyện được cây đã duyệt | Trigger `require_approved_version` |
| Không trỏ sang dữ liệu tenant khác | Khoá ngoại kép `(tenant_id, …)` |
| Fact-check kết luận đúng/sai phải có tài liệu và câu trích | CHECK `fact_checks_cited_check` |
| `live_version_id` phải là phiên bản của chính kịch bản đó | Khoá ngoại `(tenant_id, id, live_version_id)` |
| Mỗi tenant một rubric đang dùng; mỗi phiên một mục đang mở trong hàng đợi | Unique index có điều kiện |

Còn kiểm ở tầng ứng dụng: tổng trọng số rubric bằng 100, `teams.lead_id` phải là
người có vai trò lead, claim của cây phải cùng dự án với kịch bản.

## Chưa đưa vào

- Refresh token tự động và khôi phục mật khẩu qua email; khóa đăng nhập sai và đặt lại mật khẩu bởi quản trị đã có.
- API key theo tenant — vẫn đọc từ `FACT_CHECK_API_KEYS` trong `.env`.
- Row-level security — khoá ngoại kép đã chặn trỏ chéo; RLS thêm khi có nhiều
  dịch vụ cùng ghi vào DB.
