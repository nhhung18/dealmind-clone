# Từ điển dữ liệu

Mô tả từng bảng và từng cột của database DealMind. Tổng quan thiết kế, sơ đồ quan
hệ và quy trình migration nằm ở [`db-schema.md`](db-schema.md).

> **Nguồn sự thật là model** trong [`src/backend/db/models/`](../../src/backend/db/models/).
> Test `test_data_dictionary_matches_models` so file này với model: thêm, bớt hay
> đổi tên cột mà chưa cập nhật ở đây thì test báo đỏ.

Quy ước trong bảng cột:

- **Khoá**: `PK` khoá chính · `FK → bảng` khoá ngoại · `UQ` duy nhất.
- **Bắt buộc**: `có` = `NOT NULL`; `—` = được để trống.
- Mọi khoá ngoại tới bảng khác đều đi kèm `tenant_id`, nên cột FK ghi `→ users`
  nghĩa là `(tenant_id, cột) → users(tenant_id, id)`.
- `now()` = thời điểm ghi dòng; `gen_random_uuid()` = UUID ngẫu nhiên do Postgres sinh.
- Kiểu `timestamptz` luôn lưu kèm múi giờ.

**Mục lục**

1. [Tri thức & dự án](#1-tri-thức--dự-án): `tenants`, `projects`, `documents`, `doc_chunks`
2. [Tổ chức & cấu hình](#2-tổ-chức--cấu-hình): `users`, `auth_sessions`, `teams`, `team_projects`, `tenant_settings`, `rubric_versions`, `rubric_axes`
3. [Xưởng kịch bản](#3-xưởng-kịch-bản): `customer_personas`, `scenarios`, `scenario_versions`, `scenario_claims`, `tree_nodes`, `node_claims`, `tree_edges`, `gate_reports`
4. [Huấn luyện](#4-huấn-luyện): `training_stages`, `stage_lessons`, `lesson_completions`, `document_reads`, `assignments`, `certifications`
5. [Luyện tập & chấm điểm](#5-luyện-tập--chấm-điểm): `practice_sessions`, `session_turns`, `fact_checks`, `session_scores`, `session_axis_scores`, `score_evidence`, `score_overrides`, `review_queue`, `feedback`, `audit_log`
6. Nền tảng: gói dịch vụ, sử dụng, vận hành và broadcast hệ thống
7. [Thông báo cá nhân](#7-thông-báo-cá-nhân): `notifications`

---

## 1. Tri thức & dự án

Model: [`knowledge.py`](../src/backend/db/models/knowledge.py). Bốn bảng này có từ
trước (RAG + fact-check); migration `0002` chỉ thêm cột.

### `tenants`

Một công ty/khách hàng dùng DealMind. Dữ liệu nghiệp vụ thuộc về một tenant;
fact-check suy ra tenant từ API key, tài khoản lead/sale từ phiên xác thực.
Admin hệ thống tạo/khoá công ty và cấp tài khoản quản trị công ty qua API platform,
không đọc dữ liệu nội bộ; quản trị công ty (`company_admin`) quản lý đúng tenant của
tài khoản mình — không nhận tenant từ request.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | text | PK | có | | Mã tenant, ví dụ `DEMO` |
| `name` | text | | có | | Tên hiển thị |
| `is_active` | boolean | | có | true | Công ty đang hoạt động; tắt chặn tài khoản lead/sale, không chặn admin hệ thống |

### `projects`

Dự án đang bán của công ty — một đợt mở bán căn hộ, một dòng xe… (Sunrise Residence, The Mira…). Màn Admin › Dự án.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | PK, FK → tenants | có | | Tenant sở hữu |
| `id` | text | PK | có | | Mã dự án, ví dụ `AN_PHUC_RIVERSIDE` |
| `name` | text | | có | | Tên dự án |
| `status` | text | | có | `prep` | `prep` chuẩn bị · `selling` đang mở bán · `closed` đã đóng |
| `created_at` | timestamptz | | có | now() | Lúc tạo |
| `product_type` | text | | — | | Loại sản phẩm lead chọn: `real_estate` bất động sản · `vehicle` ô tô – xe máy · `general` sản phẩm khác. NULL = tự nhận từ tên dự án và tài liệu; quyết định từ khóa phân loại và loại tài liệu bắt buộc |

### `documents`

Tài liệu dự án (bảng hàng, chính sách, pháp lý…) — nguồn để trích claim và
fact-check. Mỗi phiên bản tài liệu có khoảng hiệu lực. Màn Admin › Kho tài liệu,
Sale › Tài liệu sản phẩm.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | PK | có | | Tenant sở hữu |
| `project_id` | text | PK, FK → projects | có | | Dự án của tài liệu |
| `id` | text | PK | có | | Mã tài liệu, lấy từ front matter |
| `title` | text | | có | | Tiêu đề |
| `version` | text | | có | | Phiên bản tài liệu |
| `effective_from` | date | | có | | Hiệu lực từ ngày (≤ `effective_to`) |
| `effective_to` | date | | có | | Hiệu lực đến ngày — fact-check chỉ dùng tài liệu còn hiệu lực vào ngày phiên luyện |
| `source_path` | text | | có | | Bản văn bản đã duyệt: khoá MinIO `uploads/<sha256 tenant>/<id>.md`, hoặc đường dẫn file mẫu khi ingest bằng CLI |
| `original_path` | text | | — | | Khoá MinIO `originals/<sha256 tenant>/<id>.<pdf\|txt\|md>` của file gốc đã tải lên; NULL với tài liệu CLI/cũ |
| `kind` | text | | có | `other` | Loại: `price_list` bảng hàng · `sales_policy` chính sách · `legal` pháp lý · `loan_policy` vay/trả góp · `specs` thông số sản phẩm · `warranty` bảo hành · `reference` tham khảo · `process` quy trình · `other` |
| `index_status` | text | | có | `ready` | Trạng thái lập chỉ mục: `processing` · `ready` · `error` |
| `index_error` | text | | — | | Lý do lỗi khi `index_status = error` |
| `must_read` | boolean | | có | false | Sale bắt buộc đọc (tính vào tiêu chí chứng nhận) |
| `read_minutes` | smallint | | — | | Thời gian đọc ước tính (phút, > 0) |
| `summary` | text | | — | | Tóm tắt hiện trên thẻ tài liệu |
| `uploaded_by` | uuid | FK → users | — | | Người tải lên |
| `updated_at` | timestamptz | | có | now() | Lần cập nhật cuối |

### `doc_chunks`

Đoạn tài liệu đã cắt và nhúng vector — đơn vị mà fact-check truy xuất và trích
dẫn. Ingest lại tài liệu sẽ xoá và tạo lại chunk (id đổi).

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | bigint | PK | có | tự tăng | Mã chunk; `UQ (tenant_id, id)` để bảng khác trỏ kèm tenant |
| `tenant_id` | text | | có | | Tenant sở hữu |
| `project_id` | text | | có | | Dự án |
| `document_id` | text | FK → documents | có | | Tài liệu gốc; xoá tài liệu thì xoá chunk |
| `chunk_index` | integer | | có | | Thứ tự chunk trong tài liệu (`UQ` theo tài liệu) |
| `source_line` | integer | | có | | Dòng bắt đầu trong file gốc — để dẫn nguồn |
| `content` | text | | có | | Nội dung đoạn, kèm tiêu đề mục phía trên |
| `embedding_model` | text | | có | | Model đã nhúng (vd. `text-embedding-3-small`) — chỉ so vector cùng model |
| `embedding` | vector(1024) | | có | | Vector nhúng (pgvector) |

---

## 2. Tổ chức & cấu hình

Model: [`org.py`](../src/backend/db/models/org.py).

### `users`

Tài khoản mọi vai trò. Trạng thái «lâu không dùng», «cần theo dõi», số tháng làm
việc… tính khi đọc, không lưu. Màn Admin › Tài khoản & phân quyền.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant của người dùng |
| `id` | uuid | PK | có | gen_random_uuid() | Mã người dùng |
| `email` | text | UQ | có | | Email đăng nhập, viết thường, duy nhất toàn hệ thống |
| `full_name` | text | | có | | Họ tên |
| `role` | text | | có | | `trainee` sale tập sự · `lead` trưởng nhóm · `company_admin` quản trị nội bộ công ty · `admin` quản trị hệ thống (mọi công ty; `tenant_id` chỉ để thoả khoá ngoại, không hiện trong công ty) |
| `team_id` | uuid | FK → teams | — | | Nhóm đang thuộc; trống = «chưa gán nhóm». Xoá nhóm thì về trống |
| `password_hash` | text | | — | | Mật khẩu đã băm; trống = tài khoản chưa kích hoạt |
| `hired_on` | date | | — | | Ngày vào làm — để tính số tháng kinh nghiệm |
| `is_active` | boolean | | có | true | Tắt = khoá tài khoản |
| `is_test_account` | boolean | | có | false | Tài khoản test phát cho người dùng thử (showcase); token AI giới hạn theo IP (`SHOWCASE_IP_DAILY_TOKENS`) |
| `last_login_at` | timestamptz | | — | | Lần đăng nhập gần nhất (dùng tính «lâu không dùng» > 7 ngày) |
| `created_at` | timestamptz | | có | now() | Lúc tạo tài khoản |

### `auth_sessions`

Phiên đăng nhập do `POST /api/v1/auth/login` tạo. Token chỉ trả
cho client một lần; bảng giữ SHA-256 của nó nên lộ database cũng không dùng lại
được token. Đăng xuất = ghi `revoked_at`.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant của người dùng |
| `id` | uuid | PK | có | gen_random_uuid() | Mã phiên |
| `user_id` | uuid | FK → users | có | | Người đăng nhập; xoá người dùng thì xoá phiên |
| `token_hash` | text | UQ | có | | SHA-256 (hex) của token Bearer |
| `created_at` | timestamptz | | có | now() | Lúc đăng nhập |
| `expires_at` | timestamptz | | có | | Hết hạn (mặc định 8 giờ, `AUTH_SESSION_HOURS`); phải sau `created_at` |
| `revoked_at` | timestamptz | | — | | Lúc đăng xuất; có giá trị = token không dùng được nữa |

### `teams`

Nhóm sale do một trưởng nhóm phụ trách. Màn Admin › Cơ cấu đội nhóm.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant sở hữu |
| `id` | uuid | PK | có | gen_random_uuid() | Mã nhóm |
| `name` | text | UQ theo tenant | có | | Tên nhóm, vd. «Nhóm Lan» |
| `lead_id` | uuid | FK → users | — | | Trưởng nhóm (phải có vai trò `lead` — kiểm ở ứng dụng) |
| `created_at` | timestamptz | | có | now() | Lúc tạo |

### `team_projects`

Phân công nhiều dự án cho một nhóm và nhiều nhóm cho một dự án. Hai khoá ngoại
ghép tenant bảo đảm nhóm và dự án cùng công ty; xoá nhóm/dự án xoá phân công.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | PK | có | | Công ty |
| `team_id` | uuid | PK, FK → teams | có | | Nhóm được giao |
| `project_id` | text | PK, FK → projects | có | | Dự án được giao |
| `briefing_enabled` | boolean | | có | true | Tài liệu hỗ trợ (tờ phao) mặc định cho sale của nhóm ở dự án này; kịch bản có thể ghi đè |

### `tenant_settings`

Cấu hình chung của một tenant — mỗi tenant một dòng. Màn Admin › Cấu hình chung.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | PK, FK → tenants | có | | Tenant |
| `max_session_minutes` | smallint | | có | 20 | Thời lượng tối đa mỗi phiên; hết giờ phiên tự kết thúc và vẫn được chấm |
| `max_sessions_per_day` | smallint | | có | 6 | Số phiên tối đa mỗi sale mỗi ngày (tính cả phiên bỏ dở) |
| `max_turns_per_session` | smallint | | có | 40 | Số lượt tối đa trong một phiên |
| `review_margin` | smallint | | có | 7 | Biên ± quanh ngưỡng đạt; phiên rơi vào khoảng này vào hàng đợi duyệt |
| `review_sample_pct` | smallint | | có | 10 | % phiên rõ ràng vẫn lấy mẫu để người đối chiếu |
| `review_due_days` | smallint | | có | 7 | Hạn duyệt; quá hạn thì điểm tạm tự chốt |
| `factcheck_sensitivity` | text | | có | `medium` | Độ nhạy phát hiện nói sai: `low` · `medium` · `high` |
| `block_without_required_docs` | boolean | | có | false | Chặn luyện dự án chưa đủ tài liệu bắt buộc |
| `min_citations_per_comment` | smallint | | có | 1 | Nhận xét chấm điểm phải dẫn ít nhất bấy nhiêu câu hội thoại |
| `hide_rubric_from_trainee` | boolean | | có | false | Sale chỉ thấy tên trục và điểm, không thấy trọng số/mô tả tiêu chí |
| `updated_by` | uuid | FK → users | — | | Người sửa gần nhất |
| `updated_at` | timestamptz | | có | now() | Lần sửa gần nhất |

### `rubric_versions`

Một phiên bản khung đánh giá. Sửa rubric = tạo phiên bản mới, để phiên cũ vẫn
biết đã chấm theo khung nào. Mỗi tenant chỉ một phiên bản `is_active`. Màn Admin
› Khung đánh giá.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã phiên bản rubric |
| `version` | integer | UQ theo tenant | có | | Số phiên bản (> 0) |
| `name` | text | | — | | Tên khung đánh giá, tối đa 160 ký tự ở API; bản cũ chưa đặt tên lấy tên tài liệu hoặc tên mặc định |
| `deleted_at` | timestamptz | | — | | Thời điểm xoá khỏi danh sách; giữ dữ liệu cho phiên đã ghim, không xoá bản đang dùng |
| `pass_mark` | smallint | | có | 65 | Ngưỡng đạt theo thang tổng; từ 0 đến total_scale |
| `total_scale` | smallint | | có | 100 | Điểm tổng tối đa (1–1000); bản cũ giữ 100 |
| `penalties` | jsonb | | có | `[]` | Luật trừ điểm: `[{rule, effect, note}]` — vd. nói sai thông tin −15 |
| `is_active` | boolean | | có | false | Phiên bản đang dùng để chấm |
| `published_at` | timestamptz | | — | | Lần đầu áp dụng; NULL là bản nháp chưa áp dụng, bản cũ backfill từ created_at |
| `source` | jsonb | | có | `{}` | Nguồn nhập rubric: filename, content, warnings, excluded_metrics; tách khỏi tài liệu RAG |
| `created_by` | uuid | FK → users | — | | Người tạo |
| `created_at` | timestamptz | | có | now() | Lúc tạo |

### `rubric_axes`

1–30 tiêu chí chấm riêng của một phiên bản rubric. Tổng `weight` phải bằng 100 (kiểm ở ứng dụng). Bốn trục cũ là bộ mặc định.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `rubric_id` | uuid | PK, FK → rubric_versions | có | | Phiên bản rubric; xoá rubric thì xoá trục |
| `axis_key` | text | PK | có | | Mã riêng trong rubric, dạng [a-z][a-z0-9_]{0,63}; giữ nguyên mã bản cũ |
| `label` | text | | có | | Tên hiển thị |
| `weight` | smallint | | có | | Trọng số % (0–100) |
| `description` | text | | có | | Trục này đo điều gì |
| `bands` | jsonb | | có | `[]` | Các mức điểm: `[{range, label, desc}]` — Tốt / Đạt / Chưa đạt / Yếu |
| `criteria` | jsonb | | có | `[]` | Tiêu chí con: name, description, source_quote; cùng hướng dẫn điểm của nhóm, không có trọng số riêng |
| `scale_min` | smallint | | có | 0 | Điểm nhỏ nhất (0–999), nhỏ hơn scale_max |
| `scale_max` | smallint | | có | 100 | Điểm lớn nhất (1–1000) |
| `scale_kind` | text | | có | numeric | numeric: số nguyên; binary: 0 Không đạt / 1 Đạt |
| `position` | smallint | | có | 0 | Thứ tự tiêu chí (0–29), backend gán theo danh sách nhập |

---

## 3. Xưởng kịch bản

Model: [`scenario.py`](../src/backend/db/models/scenario.py). Luồng lead: tài liệu
→ trích claim → sinh cây → cổng đo → duyệt. Mỗi lần sinh cây là một
`scenario_versions`; claim, nút, nhánh chụp theo phiên bản và **bất biến sau khi
duyệt** (trigger).

### `customer_personas`

Chân dung khách mà AI đóng vai. Màn Admin › Kịch bản & chân dung khách; sale chọn
khi bắt đầu phiên.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã chân dung |
| `project_id` | text | FK → projects | — | | Dùng riêng cho một dự án; trống = mọi dự án |
| `name` | text | | có | | Tên ngắn, vd. «Khách đầu tư khó tính» |
| `description` | text | | có | | Mô tả cho sale đọc trước phiên |
| `difficulty` | smallint | | có | | Độ khó 1 dễ · 2 vừa · 3 khó |
| `traits` | jsonb | | có | `{}` | Ma trận tính cách: `behavior_style`, `buying_intent`, `primary_objection`, `background`, `xung_ho` |
| `hidden_goal` | text | | — | | Mục tiêu ẩn của khách — sale không thấy, quyết định khi nào khách xuống nước |
| `is_active` | boolean | | có | true | Còn cho chọn |
| `created_by` | uuid | FK → users | — | | Người tạo |
| `created_at` | timestamptz | | có | now() | Lúc tạo |

### `scenarios`

Một kịch bản — một dòng trong danh sách «Kịch bản của nhóm». Nội dung thật nằm ở
các phiên bản.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã kịch bản |
| `project_id` | text | FK → projects | có | | Dự án của kịch bản |
| `team_id` | uuid | FK → teams | — | | Nhóm sở hữu; trống = dùng chung toàn công ty |
| `name` | text | | có | | Tên kịch bản |
| `live_version_id` | uuid | FK → scenario_versions | — | | Phiên bản sale đang luyện; phải là phiên bản của chính kịch bản này |
| `briefing_mode` | text | | có | 'inherit' | Tài liệu hỗ trợ: `inherit` theo dự án của nhóm sale; `on`/`off` kịch bản này ghi đè |
| `created_by` | uuid | FK → users | có | | Người tạo |
| `created_at` | timestamptz | | có | now() | Lúc tạo |
| `archived_at` | timestamptz | | — | | Lúc lưu trữ; có giá trị = ẩn khỏi danh sách |

### `scenario_versions`

Một lần «Sinh cây». Trạng thái trên màn lead: *Qua cổng đo* = `approved` +
`gate_passed`; *Lead duyệt dù còn lỗi* = `approved` + không đạt + có
`approval_note`; *Chưa đạt* = `draft`.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã phiên bản |
| `scenario_id` | uuid | FK → scenarios | có | | Kịch bản cha; xoá kịch bản thì xoá phiên bản |
| `version` | integer | UQ theo kịch bản | có | | Số phiên bản v1, v2… |
| `status` | text | | có | `draft` | `draft` nháp · `approved` đã duyệt · `retired` đã nghỉ. Đã rời `draft` thì không quay lại |
| `source_documents` | jsonb | | có | `[]` | `[{document_id, version}]` dùng khi trích claim — so với `documents` để báo «cây đã cũ» |
| `artifact` | jsonb | | có | `{}` | Snapshot đầy đủ cây đã công bố; dùng trong phiên luyện, bất biến sau duyệt |
| `root_node_key` | text | FK → tree_nodes | — | | Nút mở đầu của cây |
| `built_by` | uuid | FK → users | có | | Người bấm sinh cây |
| `built_at` | timestamptz | | có | now() | Lúc sinh |
| `gate_passed` | boolean | | — | | Kết quả cổng đo gần nhất; trống = chưa chấm |
| `approved_by` | uuid | FK → users | — | | Người duyệt |
| `approved_at` | timestamptz | | — | | Lúc duyệt |
| `approval_note` | text | | — | | Lý do duyệt — **bắt buộc** khi duyệt mà cổng đo chưa đạt |

### `scenario_claims`

Dữ kiện trích từ tài liệu, có câu nguyên văn làm bằng chứng. Lưu cả claim bị loại
để lead thấy lý do.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `version_id` | uuid | PK, FK → scenario_versions | có | | Phiên bản cây |
| `claim_key` | text | PK | có | | Mã trong cây: `C001`, `C002`… (khớp `{{Cxxx}}` trong câu chuẩn) |
| `category` | text | | có | | Nhóm: giá, chiết khấu, pháp lý, vay… |
| `text` | text | | có | | Nội dung claim, viết dạng cụm để ghép vào câu chuẩn |
| `source_span` | text | | có | | Câu **nguyên văn** trong tài liệu — còn nguyên kể cả khi chunk bị ingest lại |
| `project_id` | text | | có | | Dự án của tài liệu nguồn |
| `document_id` | text | FK → documents | có | | Tài liệu nguồn |
| `document_version` | text | | có | | Phiên bản tài liệu lúc trích |
| `chunk_id` | bigint | FK → doc_chunks | — | | Chunk chứa câu nguồn; ingest lại thì về trống |
| `is_forbidden_to_promise` | boolean | | có | false | Sale không được hứa vượt nội dung này (vd. ngày cấp sổ) |
| `rejected_reason` | text | | — | | Trống = claim được giữ; có giá trị = bị loại và lý do |

### `tree_nodes`

Ô trên cây = **câu sale nên nói** (câu chuẩn lead duyệt, dùng để chấm câu sale).

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `version_id` | uuid | PK, FK → scenario_versions | có | | Phiên bản cây |
| `node_key` | text | PK | có | | Mã nút: `N01`, `N02`… |
| `kind` | text | | có | | `root` mở đầu · `probe` khai thác · `answer` trả lời · `acknowledge` ghi nhận · `reframe` đặt lại vấn đề · `close` chốt · `handoff` chuyển người thật · `refuse` từ chối |
| `title` | text | | có | | Tiêu đề ngắn trên ô |
| `template` | text | | có | | Câu chuẩn, chèn claim bằng `{{Cxxx}}` |
| `tone_label` | text | | có | | Giọng điệu, vd. «điềm tĩnh» |
| `tone_level` | smallint | | có | | Cường độ giọng 1–3 |
| `topic` | text | | — | | Chủ đề: giá, pháp lý, vay… |
| `guardrails` | text[] | | có | `{}` | Những câu cấm nói ở nút này — bắt buộc khi nút dùng claim cấm hứa |
| `is_terminal` | boolean | | có | false | Nút kết thúc hội thoại |

### `node_claims`

Claim nào được dùng ở nút nào (nhiều–nhiều).

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `version_id` | uuid | PK | có | | Phiên bản cây |
| `node_key` | text | PK, FK → tree_nodes | có | | Nút |
| `claim_key` | text | PK, FK → scenario_claims | có | | Claim nút dùng |

### `tree_edges`

Nhánh = **câu khách (AI) nói**, dẫn từ nút này sang nút kia. AI đóng khách chọn
một trong các nhánh đi ra.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `version_id` | uuid | PK | có | | Phiên bản cây |
| `edge_key` | text | PK | có | | Mã nhánh: `E01`, `E02`… |
| `source_key` | text | FK → tree_nodes | có | | Nút sale vừa nói |
| `target_key` | text | FK → tree_nodes | có | | Nút sale phải trả lời tiếp |
| `position` | smallint | | có | 0 | Thứ tự các nhánh ra của một nút — bố cục cây phụ thuộc thứ tự này |
| `intent` | text | | có | | Ý định của khách, vd. «đòi thêm chiết khấu» |
| `examples` | text[] | | có | `{}` | Các câu khách mẫu cho nhánh này |

### `gate_reports`

Kết quả mỗi lần chạy cổng đo trên một phiên bản cây. Lưu nguyên khối (jsonb) vì
luôn đọc/ghi cả báo cáo.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã báo cáo |
| `version_id` | uuid | FK → scenario_versions | có | | Phiên bản được chấm |
| `passed` | boolean | | có | | Đạt khi không có lỗi chặn |
| `verdict` | text | | có | | Kết luận một câu hiện trên banner |
| `counts` | jsonb | | có | | `{blocker, warning, info}` |
| `metrics` | jsonb | | có | | `[{group, name, value, threshold, passed}]` — nhóm A cấu trúc, B căn cứ, C an toàn |
| `findings` | jsonb | | có | | `[{severity, where, node, detail}]` — danh sách lỗi bấm được tới nút |
| `evaluated_at` | timestamptz | | có | now() | Lúc chấm |

---

## 4. Huấn luyện

Model: [`training.py`](../src/backend/db/models/training.py). Trạng thái chặng
(xong / đang học / khoá) và tiêu chí chứng nhận tính khi đọc, không lưu.

### `training_stages`

Các chặng của lộ trình huấn luyện (C1 Thuộc sản phẩm → C5 Sẵn sàng ra hiện trường).
Màn Sale › Lộ trình huấn luyện.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã chặng |
| `position` | smallint | UQ theo tenant | có | | Thứ tự chặng |
| `code` | text | UQ theo tenant | có | | Mã hiển thị: C1, C2… |
| `name` | text | | có | | Tên chặng |
| `goal` | text | | có | | Mục tiêu cần đạt |
| `practice_scenario_id` | uuid | FK → scenarios | — | | Kịch bản luyện của chặng |
| `required_sessions` | smallint | | có | | Số phiên đạt cần có (> 0) |
| `min_score` | smallint | | có | | Điểm tối thiểu để phiên được tính (0–100) |

### `stage_lessons`

Bài học trong một chặng; có thể gắn với một tài liệu cụ thể.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã bài |
| `stage_id` | uuid | FK → training_stages | có | | Chặng chứa bài; xoá chặng thì xoá bài |
| `position` | smallint | UQ theo chặng | có | | Thứ tự bài trong chặng |
| `title` | text | | có | | Tên bài |
| `project_id` | text | | — | | Dự án của tài liệu gắn kèm |
| `document_id` | text | FK → documents | — | | Tài liệu gắn kèm (nếu bài là đọc tài liệu) |

### `lesson_completions`

Sale nào đã học xong bài nào.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `user_id` | uuid | PK, FK → users | có | | Sale |
| `lesson_id` | uuid | PK, FK → stage_lessons | có | | Bài đã xong |
| `completed_at` | timestamptz | | có | now() | Lúc hoàn thành |

### `document_reads`

Sale đã đọc tài liệu nào — hiện «đã đọc» và tính tiêu chí chứng nhận.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `user_id` | uuid | PK, FK → users | có | | Sale |
| `project_id` | text | PK | có | | Dự án của tài liệu |
| `document_id` | text | PK, FK → documents | có | | Tài liệu đã đọc |
| `read_at` | timestamptz | | có | now() | Lúc đọc |
| `read_version` | text | | có | chuỗi rỗng | Phiên bản tài liệu đã đọc; chỉ tính khi khớp bản hiện hành |

### `assignments`

Bài luyện lead giao cho sale. Số phiên đã làm = đếm `practice_sessions` có
`assignment_id` này. Màn Lead › Giao bài luyện.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | uuid | PK | có | gen_random_uuid() | Mã bài giao |
| `trainee_id` | uuid | FK → users | có | | Sale được giao |
| `scenario_id` | uuid | FK → scenarios | có | | Kịch bản phải luyện |
| `scenario_version_id` | uuid | FK → scenario_versions | — | | Phiên bản được duyệt lúc giao bài; NULL chỉ cho dữ liệu cũ chưa có bản duyệt |
| `assigned_by` | uuid | FK → users | có | | Lead giao |
| `reason` | text | | có | | Vì sao giao, vd. «trục chốt yếu nhất nhóm» |
| `target_sessions` | smallint | | có | | Số phiên cần làm (> 0) |
| `due_on` | date | | có | | Hạn |
| `created_at` | timestamptz | | có | now() | Lúc giao |
| `closed_at` | timestamptz | | — | | Lúc đóng bài; trống = còn mở |

### `certifications`

Chứng nhận sale đủ điều kiện tư vấn một dự án. Chỉ lưu kết quả đã cấp. Màn Sale
› Chứng nhận dự án, Lead › Tiến độ chứng nhận.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `user_id` | uuid | PK, FK → users | có | | Sale được cấp |
| `project_id` | text | PK, FK → projects | có | | Dự án |
| `certified_at` | timestamptz | | có | now() | Lúc cấp |
| `certified_by` | uuid | FK → users | — | | Người cấp; trống = hệ thống tự cấp khi đủ tiêu chí |
| `revoked_at` | timestamptz | | — | | Lúc thu hồi; có giá trị = không còn hiệu lực |

---

## 5. Luyện tập & chấm điểm

Model: [`practice.py`](../src/backend/db/models/practice.py).

### `practice_sessions`

Một phiên luyện của sale với khách AI (chat hoặc gọi thoại). Chỉ tạo được trên
phiên bản cây **đã duyệt** (trigger). Mã phiên hiện trên UI dạng `#2041`.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã phiên |
| `trainee_id` | uuid | FK → users | có | | Sale luyện |
| `scenario_version_id` | uuid | FK → scenario_versions | có | | Đúng phiên bản cây đã dùng — chấm lại luôn theo cây này |
| `persona_id` | uuid | FK → customer_personas | — | | Chân dung đã chọn; trống = khách bốc ngẫu nhiên |
| `persona` | jsonb | | có | | Chân dung thực tế AI đã đóng (kể cả seed ngẫu nhiên) — để phát lại được |
| `channel` | text | | có | | `chat` phòng tin nhắn · `voice` phòng gọi |
| `mode` | text | | có | `solo` | `guided` có gợi ý · `solo` tự luyện |
| `assignment_id` | uuid | FK → assignments | — | | Bài giao mà phiên này tính vào |
| `rubric_id` | uuid | FK → rubric_versions theo tenant | — | | Phiên bản khung ghim lúc mở phiên; dữ liệu cũ chưa chấm có thể trống |
| `scoring_status` | text | | có | `pending` | `pending` (đang luyện, hoặc đã kết thúc và chờ hậu kiểm chạy nền) · `scored` · `error` (gọi lại kết thúc để thử chấm) · `skipped` |
| `scoring_error` | text | | — | | Thông báo lỗi chấm an toàn, hội thoại đã hoàn thành vẫn được giữ |
| `status` | text | | có | `in_progress` | `in_progress` · `completed` · `abandoned` bỏ dở · `expired` hết giờ |
| `current_node_key` | text | FK → tree_nodes | — | | Nút sale đang phải trả lời |
| `end_node_key` | text | FK → tree_nodes | — | | Nút kết thúc phiên |
| `settings` | jsonb | | có | `{}` | Cấu hình phiên: giọng đọc, tốc độ, cho phép cắt lời… Phòng luyện AI thêm `cheat_sheet` (tờ phao dựng lúc mở phiên: `on`, `facts[{text, source}]`, `truncated`) và `evaluation` (kết quả hậu kiểm: `fact_checked_at`, `claims_checked`, `incorrect`, `customer_unsupported_numbers`, `check_ms`) |
| `started_at` | timestamptz | | có | now() | Lúc bắt đầu |
| `ended_at` | timestamptz | | — | | Lúc kết thúc; trống khi và chỉ khi `in_progress` |

### `session_turns`

Từng lượt nói trong phiên (transcript), kèm số đo thời gian cho phòng gọi.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `session_id` | bigint | PK, FK → practice_sessions | có | | Phiên; xoá phiên thì xoá lượt |
| `turn_no` | integer | PK | có | | Thứ tự lượt (từ 1) |
| `speaker` | text | | có | | `customer` khách AI · `sale` người tập |
| `text` | text | | có | | Nội dung (lượt thoại là bản chép lời) |
| `node_key` | text | | — | | Lượt sale: nút đang được chấm theo |
| `edge_key` | text | | — | | Lượt khách: nhánh AI đã chọn |
| `hint_level` | smallint | | — | | Mức gợi ý sale đã mở ở chế độ guided (0–3) |
| `started_ms` | integer | | — | | Mốc bắt đầu tính từ đầu phiên (ms) — đo khoảng lặng |
| `duration_ms` | integer | | — | | Độ dài lượt nói (ms) — tính tỉ lệ nói |
| `interrupted` | boolean | | có | false | Lượt bị cắt lời |
| `audio_path` | text | | — | | Khoá MinIO `audio/<sha256 tenant>/<phiên>/<lượt>.<webm\|ogg\|m4a\|mp3\|wav>` của ghi âm lượt sale (phòng gọi) |
| `vision` | jsonb | | — | | Kết quả phân tích khuôn mặt do server tạo, chỉ lưu sau consent; không ảnh hưởng điểm rubric |
| `score` | smallint | | — | | Lượt sale: điểm câu trả lời 0–100 do tiến trình hậu kiểm chấm sau khi phiên kết thúc (tô màu ở màn thẩm định, hiện ở báo cáo); NULL = chưa chấm / lượt khách |
| `created_at` | timestamptz | | có | now() | Lúc ghi |

### `fact_checks`

Kết quả kiểm chứng một phát ngôn của sale với tài liệu. Phòng luyện ghi bảng này ở tiến trình
hậu kiểm sau khi phiên kết thúc (`backend/services/evaluation.py`), không ghi trong lúc hội thoại.
Kết luận `CORRECT` / `INCORRECT` **bắt buộc** có tài liệu và câu trích.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã kết quả |
| `session_id` | bigint | FK → practice_sessions | có | | Phiên |
| `turn_no` | integer | FK → session_turns | có | | Lượt chứa phát ngôn |
| `claim` | text | | có | | Phát ngôn được kiểm, vd. «ra sổ trong 6 tháng» |
| `verdict` | text | | có | | `CORRECT` · `INCORRECT` · `NOT_FOUND` · `UNVERIFIABLE` |
| `project_id` | text | | có | | Dự án tra cứu |
| `document_id` | text | | — | | Tài liệu làm bằng chứng |
| `chunk_id` | bigint | FK → doc_chunks | — | | Chunk đã truy xuất; ingest lại thì về trống |
| `source_path` | text | | — | | File nguồn |
| `source_line` | integer | | — | | Dòng trong file nguồn |
| `evidence_quote` | text | | — | | Câu trích làm bằng chứng — còn nguyên khi chunk mất |
| `explanation` | text | | có | | Giải thích kết luận |
| `checked_at` | timestamptz | | có | now() | Lúc kiểm |

### `session_scores`

Điểm tổng của một phiên. Máy chấm trước (`provisional`), người duyệt hoặc quá hạn
thì chốt (`final`).

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `session_id` | bigint | PK, FK → practice_sessions | có | | Phiên |
| `rubric_id` | uuid | FK → rubric_versions | có | | Rubric đã dùng để chấm |
| `total_machine` | numeric(14,10) | | có | | Tổng quy đổi 0–100, giữ 10 chữ số thập phân; báo cáo đổi về total_scale của rubric ghim |
| `total_final` | numeric(14,10) | | — | | Điểm tổng chính thức, giữ độ chính xác như điểm máy; có khi `status = final` |
| `confidence` | text | | có | | Độ chắc của máy: `low` · `medium` · `high` |
| `info_errors` | smallint | | có | 0 | Số lỗi nói sai thông tin trong phiên |
| `status` | text | | có | `provisional` | `provisional` điểm tạm · `final` đã chốt |
| `scored_at` | timestamptz | | có | now() | Lúc máy chấm |
| `finalized_at` | timestamptz | | — | | Lúc chốt |
| `finalized_by` | uuid | FK → users | — | | Người chốt; trống mà đã `final` = tự chốt khi quá hạn |

### `session_axis_scores`

Điểm từng trục của phiên — nguồn cho biểu đồ tiến bộ và bản đồ năng lực.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `session_id` | bigint | PK, FK → session_scores | có | | Phiên |
| `rubric_id` | uuid | FK → rubric_axes | có | | Rubric (cùng `axis_key` trỏ tới trục cụ thể) |
| `axis_key` | text | PK | có | | Mã tiêu chí của đúng rubric ghim cho phiên |
| `machine_score` | smallint | | — | | Điểm nguyên theo thang gốc tiêu chí (0–1000); NULL khi chưa đủ cơ sở đánh giá |
| `final_score` | smallint | | — | | Điểm sau khi người chỉnh (nếu có) |
| `not_assessed_reason` | text | | — | | Lý do chưa đủ cơ sở; CHECK bắt buộc có khi machine_score NULL, khi đó final_score cũng phải NULL |

### `score_evidence`

Đoạn hội thoại được trích làm bằng chứng cho điểm một trục, kèm gợi ý viết lại
cho sale. Màn Lead › Thẩm định phiên, Sale › Báo cáo phiên.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã bằng chứng |
| `session_id` | bigint | FK → practice_sessions | có | | Phiên |
| `turn_no` | integer | FK → session_turns | có | | Lượt được trích |
| `axis_key` | text | FK → session_axis_scores | có | | Trục mà lượt này làm bằng chứng |
| `verdict` | text | | có | | `good` làm tốt · `bad` làm chưa tốt |
| `note` | text | | có | | Nhận xét vì sao |
| `quote` | text | | — | | Trích nguyên văn đã đối chiếu với lượt sale; dữ liệu cũ có thể trống |
| `rewrite` | text | | — | | Gợi ý câu nên nói — chỉ hiện ở báo cáo của sale |

### `score_overrides`

Lead chỉnh điểm một trục. Cặp (điểm máy, điểm người) là dữ liệu tính độ đồng
thuận kappa ở màn Admin › Chất lượng chấm điểm.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã lần chỉnh |
| `session_id` | bigint | FK → session_axis_scores | có | | Phiên |
| `axis_key` | text | FK → session_axis_scores | có | | Trục bị chỉnh |
| `old_score` | smallint | | có | | Điểm trước khi chỉnh |
| `new_score` | smallint | | có | | Điểm sau khi chỉnh |
| `reason` | text | | có | | Lý do chỉnh — không được để trống |
| `overridden_by` | uuid | FK → users | có | | Lead chỉnh |
| `created_at` | timestamptz | | có | now() | Lúc chỉnh |

### `review_queue`

Phiên cần người xem. Mỗi phiên chỉ một mục đang mở. Màn Lead › Hàng đợi duyệt.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã mục |
| `session_id` | bigint | FK → practice_sessions | có | | Phiên cần duyệt |
| `reason` | text | | có | | `borderline` sát ngưỡng · `appeal` sale khiếu nại · `sample` lấy mẫu ngẫu nhiên · `flagged` nghi lách máy chấm |
| `note` | text | | — | | Lời khiếu nại của sale, lý do gắn cờ… |
| `enqueued_at` | timestamptz | | có | now() | Lúc vào hàng đợi |
| `due_at` | timestamptz | | có | | Hạn duyệt — quá hạn thì điểm tạm tự chốt |
| `resolved_by` | uuid | FK → users | — | | Người xử lý; trống mà đã `resolved_at` = tự chốt khi quá hạn |
| `resolved_at` | timestamptz | | — | | Lúc xử lý xong; trống = còn mở |

### `feedback`

Góp ý của lead gửi sale, có thể kèm một lần chỉnh điểm. Màn Lead › Góp ý & chỉnh
điểm, Sale › Góp ý của trưởng nhóm.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã góp ý |
| `from_user` | uuid | FK → users | có | | Người gửi (lead) |
| `to_user` | uuid | FK → users | có | | Người nhận (sale) |
| `session_id` | bigint | FK → practice_sessions | — | | Phiên được góp ý (nếu có) |
| `override_id` | bigint | FK → score_overrides | — | | Lần chỉnh điểm đi kèm (nếu có) |
| `body` | text | | có | | Nội dung góp ý — không được để trống |
| `created_at` | timestamptz | | có | now() | Lúc gửi |
| `read_at` | timestamptz | | — | | Lúc sale đọc; trống = chưa đọc |

### `audit_log`

Nhật ký thao tác quan trọng — chỉ thêm, không sửa. Màn Admin › Nhật ký hệ thống.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | FK → tenants | có | | Tenant |
| `id` | bigint | PK | có | tự tăng | Mã bản ghi |
| `actor_id` | uuid | FK → users | — | | Người thực hiện; trống = hệ thống |
| `kind` | text | | có | | Loại: `score` sửa điểm · `doc` tài liệu · `user` người dùng · `config` cấu hình · `appeal` khiếu nại · `scenario` kịch bản |
| `target_type` | text | | có | | Loại đối tượng bị tác động, vd. `practice_session` |
| `target_id` | text | | có | | Mã đối tượng |
| `detail` | text | | có | | Mô tả cho người đọc |
| `data` | jsonb | | có | `{}` | Dữ liệu chi tiết (giá trị trước/sau…) |
| `created_at` | timestamptz | | có | now() | Lúc ghi |


## Quản trị nền tảng và bảo mật (migration 5643bdfeefca)

### `service_plans`

Gói dịch vụ; giá nguyên theo đồng VND hoặc cent USD. limits là hạn mức mặc định.
Quota công khai trong `limits`: active_users, storage_bytes, sessions_month,
voice_seconds_month, tts_characters_month, scenario_runs_month, ingestion_tokens_month.
budget_usd/concurrent_jobs là guard nội bộ, không trả qua API quota/catalog công ty.
UsageEvent service `scenario_action` đếm thao tác yêu cầu (local, 0 USD); service
`ingestion` giữ token nạp tài liệu riêng với query embedding. units._tts_characters
đếm TTS cho cả hai provider, không dùng tính tiền API; chi phí giữ units/rates thực.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `code` | text | PK | có |  | Mã gói duy nhất |
| `name` | text |  | có |  | Tên hiển thị |
| `currency` | text |  | có | VND | VND hoặc USD |
| `price_minor` | bigint |  | có | 0 | Giá nguyên: đồng VND hoặc cent USD |
| `limits` | jsonb |  | có | '{}' | Hạn mức theo khóa; null không giới hạn, 0 chặn |
| `is_active` | boolean |  | có | true | Cho phép cấp gói mới |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `company_profiles`

Hồ sơ và vòng đời công ty. limits ghi đè từng khóa của gói; thiếu khóa kế thừa, null không giới hạn, 0 chặn. extra_limits cộng vào hạn mức hữu hạn đến extra_until. data_retention_days chỉ áp dụng phiên luyện; null không tự xóa. API xóa có thời gian chờ tối thiểu 7 ngày.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | PK, FK → tenants.id | có |  | Công ty sở hữu/phạm vi dữ liệu |
| `status` | text |  | có | active | Trạng thái vòng đời hoặc xử lý |
| `contact_name` | text |  | — |  | Tên người liên hệ |
| `contact_email` | text |  | — |  | Email liên hệ |
| `contact_phone` | text |  | — |  | Số điện thoại liên hệ |
| `notes` | text |  | — |  | Ghi chú vận hành |
| `status_reason` | text |  | — |  | Lý do thay đổi trạng thái gần nhất |
| `starts_on` | date |  | — |  | Ngày bắt đầu sử dụng UTC |
| `ends_on` | date |  | — |  | Ngày cuối còn được sử dụng UTC |
| `plan_code` | text | FK → service_plans.code | — |  | Gói đang áp dụng |
| `limits` | jsonb |  | có | '{}' | Hạn mức theo khóa; null không giới hạn, 0 chặn |
| `extra_limits` | jsonb |  | có | '{}' | Hạn mức cộng thêm tạm thời |
| `extra_until` | timestamp with time zone |  | — |  | Hạn sử dụng mức cộng thêm |
| `audio_retention_days` | integer |  | — | 30 | Số ngày giữ ghi âm; mặc định công ty mới 30 ngày, null không tự dọn |
| `data_retention_days` | integer |  | — | 365 | Số ngày giữ phiên đã kết thúc; mặc định công ty mới 365 ngày, null không tự dọn |
| `deletion_requested_at` | timestamp with time zone |  | — |  | Lúc yêu cầu xóa công ty |
| `deletion_due_at` | timestamp with time zone |  | — |  | Thời điểm sớm nhất được purge |
| `deleted_at` | timestamp with time zone |  | — |  | Lúc đã purge; giữ tombstone |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `tenant_subscriptions`

Đăng ký Stripe của công ty; giá được chụp lúc Checkout để thay bảng giá không đổi hợp đồng cũ.
FK kép `(tenant_id, created_by)` giữ người đăng ký trong đúng công ty.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `tenant_id` | text | PK, FK → tenants.id | có | | Công ty |
| `customer_id` | text | UNIQUE | có | | Stripe customer |
| `subscription_id` | text | UNIQUE | | | Stripe subscription hiện tại |
| `plan_code` | text | FK → service_plans.code | | | Gói của subscription |
| `status` | text | | có | pending | Trạng thái Stripe |
| `price_minor` | bigint | CHECK > 0 | có | | Giá định kỳ: đồng VND hoặc cent USD |
| `currency` | text | | có | | Tiền tệ đã chốt |
| `paid_until` | timestamptz | | | | Kết thúc kỳ đã thanh toán |
| `cancel_at_period_end` | boolean | | có | false | Tắt gia hạn cuối kỳ |
| `checkout_id` | text | UNIQUE | | | Checkout mới nhất |
| `checkout_url` | text | | | | URL Checkout chờ thanh toán, chỉ trả admin |
| `checkout_expires_at` | timestamptz | | | | Hạn Checkout đang mở |
| `checkout_plan_code` | text | FK → service_plans.code | | | Gói đang đăng ký |
| `upgrade` | jsonb | | | | Giá nâng cấp do admin yêu cầu: plan_code, price_id, price_minor, source_price_id/source_price_minor; giữ snapshot để xác minh hóa đơn và gia hạn |
| `created_by` | uuid | FK kép → users | có | | Admin công ty khởi tạo |
| `created_at` | timestamptz | | có | now() | Thời điểm tạo |

### `platform_audit`

Nhật ký nền tảng và bảo mật, không chứa hội thoại/tài liệu. Giữ sau xóa công ty; không có API sửa/xóa.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | Định danh duy nhất |
| `operator_id` | uuid | FK → users.id | — |  | Người thao tác; null nếu hệ thống hoặc đã bị xóa |
| `tenant_id` | text | FK → tenants.id | — |  | Công ty sở hữu/phạm vi dữ liệu |
| `action` | text |  | có |  | Loại sự kiện quản trị/bảo mật |
| `target_id` | text |  | có |  | Định danh đối tượng tác động |
| `reason` | text |  | — |  | Lý do do người thực hiện cung cấp |
| `changes` | jsonb |  | có | '{}' | Metadata trước/sau; không lưu bí mật hoặc hội thoại |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `usage_events`

Lượt gọi dịch vụ: đơn vị đo, đơn giá tại lúc gọi, tiền USD Decimal, mã lỗi và độ trễ. null cost_usd là chưa biết giá. reserved_usd giữ ngân sách trước khi gọi; quá hạn vẫn giữ dự trù đến khi đối soát.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | Định danh duy nhất |
| `tenant_id` | text | FK → tenants.id | có |  | Công ty sở hữu/phạm vi dữ liệu |
| `service` | text |  | có |  | Loại dịch vụ AI |
| `provider` | text |  | có |  | Nhà cung cấp |
| `model` | text |  | có |  | Model thực tế được gọi |
| `units` | jsonb |  | có | '{}' | Lượng dùng theo đơn vị; khi running là lượng dự kiến |
| `rates` | jsonb |  | có | '{}' | Đơn giá chụp lúc gọi |
| `status` | text |  | có | running | Trạng thái vòng đời hoặc xử lý |
| `cost_usd` | numeric(20, 8) |  | — |  | Chi phí USD Decimal; null chưa định giá |
| `reserved_usd` | numeric(20, 8) |  | — |  | Ngân sách dự trù trước khi gọi |
| `latency_ms` | integer |  | — |  | Thời gian gọi tính bằng mili giây |
| `error_code` | text |  | — |  | Tên loại lỗi, không lưu nội dung lỗi riêng tư |
| `expires_at` | timestamp with time zone |  | có |  | Hạn hiệu lực/lease theo UTC |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

| `request_id` | uuid | | — | | Mã yêu cầu backend; lượt cũ chưa có liên kết |
| `actor_id` | uuid | | — | | ID người thực hiện; metadata giữ sau retention |
| `session_id` | bigint | | — | | ID phiên luyện khi có |
| `job_id` | uuid | | — | | ID tác vụ chạy nền khi có |
| `client_ip` | text | | — | | IP người gọi khi lượt đến từ request; trống với tác vụ nền và lượt cũ. Index cùng `created_at` |

### `service_rates`

Lịch sử đơn giá USD trên một đơn vị (không phải một triệu token). Giá mới chỉ áp dụng lượt gọi tiếp theo.

LLM OpenAI hỗ trợ `cache_write_tokens` bên cạnh input/cache-read/output. Token ghi
cache tách khỏi tổng prompt, reasoning đã nằm trong output. Rate Terra/GPT-4.1
được bổ sung bằng migration `c84f2e67a913`; snapshot usage cũ giữ nguyên.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | Định danh duy nhất |
| `service` | text |  | có |  | Loại dịch vụ AI |
| `provider` | text |  | có |  | Nhà cung cấp |
| `model` | text |  | có |  | Model thực tế được gọi |
| `unit` | text |  | có |  | Đơn vị tính giá |
| `usd_per_unit` | numeric(20, 12) |  | có |  | USD trên một đơn vị, tối đa 12 chữ số thập phân |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `platform_notices`

Thông báo toàn nền tảng (tenant_id null) hoặc đúng công ty, trong thời gian hiệu lực và chưa thu hồi.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | Định danh duy nhất |
| `tenant_id` | text | FK → tenants.id | — |  | Công ty sở hữu/phạm vi dữ liệu |
| `title` | text |  | có |  | Tiêu đề thông báo |
| `body` | text |  | có |  | Nội dung thông báo do operator nhập |
| `level` | text |  | có | info | info / warning / critical |
| `starts_at` | timestamp with time zone |  | có |  | Bắt đầu hiển thị |
| `expires_at` | timestamp with time zone |  | có |  | Hạn hiệu lực/lease theo UTC |
| `cancelled_at` | timestamp with time zone |  | — |  | Lúc thu hồi; null còn hiệu lực |
| `created_by` | uuid | FK → users.id | có |  | Người ghi nhận |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `platform_payments`

Thanh toán Stripe đã đối soát hoặc ghi nhận thủ công; unique tenant_id/reference chống trùng.
`source` phân biệt Stripe live/test/chưa rõ và thủ công. Chưa rõ/test không tính vào tiền thu thật.
Không tự gia hạn hay thu tiền. Số tiền gộp chưa trừ phí/hoàn tiền/tranh chấp/thuế.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | Định danh duy nhất |
| `tenant_id` | text | FK → tenants.id | có |  | Công ty sở hữu/phạm vi dữ liệu |
| `reference` | text |  | có |  | Mã giao dịch, duy nhất trong công ty |
| `amount_minor` | bigint |  | có |  | Số tiền nguyên đồng VND hoặc cent USD |
| `refunded_minor` | bigint | CHECK | có | 0 | Tổng tiền đã hoàn đã đối soát, từ 0 đến amount_minor |
| `provider_details` | jsonb | | có | {} | Snapshot subscription, price và gói tại thời điểm ghi hóa đơn |
| `adjustments` | jsonb | | có | {} | Khoản hoàn theo charge và trạng thái tranh chấp; giữ quyền sử dụng để quản trị xử lý |
| `currency` | text |  | có |  | VND hoặc USD |
| `paid_on` | date |  | có |  | Ngày đã thanh toán |
| `period_start` | date |  | có |  | Đầu kỳ dịch vụ |
| `period_end` | date |  | có |  | Cuối kỳ dịch vụ |
| `note` | text |  | — |  | Ghi chú/bằng chứng vận hành |
| `source` | text | CHECK | có | stripe_unknown | manual, stripe_live, stripe_test hoặc stripe_unknown; manual do API ghi, Stripe theo livemode của hóa đơn |
| `created_by` | uuid | FK → users.id | có |  | Người ghi nhận |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `user_security`

MFA seed mã hóa Fernet bằng khóa máy chủ; recovery_hashes chỉ giữ SHA-256. platform_access chỉ áp dụng role admin. Admin cũ chưa có dòng được coi là owner.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `user_id` | uuid | PK, FK → users.id | có |  | Tài khoản sở hữu |
| `tenant_id` | text | FK → users.tenant_id | có |  | Công ty sở hữu/phạm vi dữ liệu |
| `platform_access` | text |  | có | owner | owner / support / billing / viewer; chỉ áp role admin |
| `mfa_secret` | text |  | — |  | Seed TOTP đã mã hóa Fernet |
| `pending_secret` | text |  | — |  | Seed chờ xác nhận đã mã hóa |
| `pending_expires_at` | timestamp with time zone |  | — |  | Hạn xác nhận seed, 10 phút |
| `last_counter` | bigint |  | — |  | Bước thời gian TOTP cuối đã dùng, chống replay |
| `recovery_hashes` | jsonb |  | có | '[]' | SHA-256 mã khôi phục dùng một lần |
| `must_change_password` | boolean |  | có | false | Bắt buộc đổi mật khẩu trước khi vào nghiệp vụ |

### `login_throttles`

Giới hạn thử theo SHA-256 của email chuẩn hóa. Mặc định khóa 15 phút sau 5 lần sai.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `key` | text | PK | có |  | SHA-256 email đã chuẩn hóa |
| `failures` | integer |  | có | 0 | Số lần sai trong cửa sổ |
| `window_started_at` | timestamp with time zone |  | có |  | Bắt đầu cửa sổ tính lỗi |
| `locked_until` | timestamp with time zone |  | — |  | Khóa đăng nhập đến thời điểm này |

### `activation_tokens`

Liên kết đặt mật khẩu một lần, hạn 24 giờ; chỉ lưu hash. Cấp lại vô hiệu liên kết cũ.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `token_hash` | text | PK | có |  | SHA-256 token kích hoạt; không giữ token gốc |
| `tenant_id` | text | FK → users.tenant_id | có |  | Công ty sở hữu/phạm vi dữ liệu |
| `user_id` | uuid | FK → users.id | có |  | Tài khoản sở hữu |
| `expires_at` | timestamp with time zone |  | có |  | Hạn hiệu lực/lease theo UTC |
| `consumed_at` | timestamp with time zone |  | — |  | Lúc đã dùng/hủy; null chưa dùng |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo/ghi nhận |

### `notice_reads`

Receipt theo tài khoản, FK tenant/user; PK notice/user và đọc lại idempotent.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `notice_id` | uuid | PK, FK → platform_notices.id | có |  | Thông báo đã đọc |
| `user_id` | uuid | PK, FK → users.id | có |  | Tài khoản sở hữu |
| `tenant_id` | text | FK → users.tenant_id | có |  | Công ty sở hữu |
| `read_at` | timestamp with time zone |  | có | now() | Lần đọc đầu tiên (UTC) |

### `platform_jobs`

Lịch sử scoring/index/scenario. Unique có điều kiện tenant/kind/target ngăn hai tác vụ đang chờ/chạy cùng đối tượng. Payload/result chỉ dành worker và studio API đúng phạm vi; không xuất platform/cloud trace.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | UUID định danh |
| `tenant_id` | text | FK → tenants.id | có |  | Công ty sở hữu |
| `kind` | text |  | có |  | scoring / index / scenario |
| `target_id` | text |  | có |  | ID đối tượng; index dùng project/document |
| `project_id` | text |  | — |  | Dự án hoặc namespace studio |
| `actor_id` | uuid |  | — |  | ID người khởi tạo |
| `request_id` | uuid |  | — |  | X-Request-ID backend của lần khởi tạo |
| `status` | text |  | có | queued | Trạng thái vòng đời |
| `attempt` | integer |  | có | 1 | Lần chạy trên cùng đối tượng |
| `payload` | jsonb |  | có | '{}' | Đầu vào JSON khôi phục tác vụ; chứa nội dung tenant, không trả API platform/cloud trace |
| `result` | jsonb |  | — |  | Kết quả JSON studio; không trả API platform/cloud trace |
| `error_code` | text |  | — |  | Tên loại lỗi, không lưu exception message |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo (UTC) |
| `started_at` | timestamp with time zone |  | — |  | Bắt đầu (UTC) |
| `finished_at` | timestamp with time zone |  | — |  | Hoàn tất (UTC) |
| `lease_until` | timestamp with time zone |  | — |  | Hạn lease worker; gia hạn mỗi 30 giây |

### `service_health`

Kiểm tra kết nối/xác thực không sinh AI; không lưu khóa hoặc response body.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | UUID định danh |
| `service` | text |  | có |  | Tên provider |
| `status` | text |  | có |  | Trạng thái vòng đời |
| `latency_ms` | integer |  | — |  | Độ trễ (ms) |
| `error_code` | text |  | — |  | Tên loại lỗi, không lưu exception message |
| `checked_at` | timestamp with time zone |  | có | now() | Thời điểm kiểm tra (UTC) |

### `avatar_sessions`

Kết nối DH_live thuộc đúng người dùng/phiên luyện. Heartbeat là số liệu quan sát, không phải hóa đơn. DH_live để trống provider_session_id/usage_event_id; đã gỡ tích hợp token bên ngoài.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | UUID định danh |
| `tenant_id` | text | FK → practice_sessions.tenant_id | có |  | Công ty sở hữu |
| `session_id` | bigint | FK → practice_sessions.id | có |  | Phiên luyện sở hữu kết nối |
| `user_id` | uuid |  | có |  | Tài khoản sở hữu |
| `provider` | text |  | có | dh_live | dh_live chạy tại trình duyệt |
| `usage_event_id` | uuid | FK → usage_events.id | — |  | Liên kết usage nếu có; DH_live để trống |
| `status` | text |  | có | issued | Trạng thái vòng đời |
| `provider_session_id` | text |  | — |  | ID bên ngoài nếu có; DH_live để trống |
| `observed_seconds` | integer |  | có | 0 | Giây quan sát heartbeat, không dùng tính phí |
| `started_at` | timestamp with time zone |  | — |  | Bắt đầu (UTC) |
| `last_seen_at` | timestamp with time zone |  | — |  | Heartbeat cuối (UTC) |
| `ended_at` | timestamp with time zone |  | — |  | Nhận ngắt kết nối (UTC) |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo (UTC) |

## 7. Thông báo cá nhân

### `notifications`

Hộp thư cá nhân, FK kép tenant/người nhận và tenant/người gửi. Category text + CHECK;
index hộp thư theo tenant/recipient/created_at/id và partial index chưa đọc.

| Cột | Kiểu | Khoá | Bắt buộc | Mặc định | Ý nghĩa |
| --- | --- | --- | --- | --- | --- |
| `id` | uuid | PK | có | gen_random_uuid() | Định danh thông báo |
| `tenant_id` | text | FK → tenants.id, users.tenant_id | có |  | Công ty sở hữu |
| `recipient_id` | uuid | FK → users.id | có |  | Người nhận trong cùng công ty; xóa user thì cascade |
| `sender_id` | uuid | FK → users.id | — |  | Người gửi trong cùng công ty; NULL cho hệ thống hoặc user đã xóa |
| `category` | text | CHECK | có |  | assignment / feedback / review / scoring / system_alert |
| `title` | text |  | có |  | Tiêu đề không rỗng |
| `body` | text |  | có |  | Nội dung không rỗng |
| `action_url` | text |  | — |  | Đường dẫn nội bộ tới trang nghiệp vụ |
| `reference_type` | text |  | — |  | Loại đối tượng liên quan |
| `reference_id` | text |  | — |  | ID đối tượng liên quan |
| `is_read` | boolean | CHECK | có | false | Đã đọc; nhất quán với read_at |
| `read_at` | timestamp with time zone |  | — |  | Lần đọc đầu tiên (UTC) |
| `created_at` | timestamp with time zone |  | có | now() | Thời điểm tạo (UTC) |
