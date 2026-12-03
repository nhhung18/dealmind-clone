# Worklog — Team P-048 / DealMind

Cập nhật **18/10/2026**, dựng lại từ Git và chứng từ trong repo.
Baseline `dev`: `7c9993489f829eb6b7c12dcd7279ebf87c2dff06`.

Đây là **bản tổng hợp hồi cứu**, không phải timesheet. Không gán số giờ công hoặc
coi commit là bằng chứng tính năng hoàn thành. Tên người dưới đây giữ theo author
Git; một người có thể dùng nhiều alias. Ngày lấy từ author date gốc, vì vậy có
thể khác ngày merge hoặc ngày đo. Các bản ghi giờ công cũ không có nguồn xác minh
đã được thay bằng liên kết lịch sử thực tế.

| Ngày | Author Git có commit | Công việc ghi nhận | Commit (gồm merge) |
|---|---|---|---|
| 2026-09-10 | phoenix-mentor[bot] | Khởi tạo repository và bộ khung dự án. | 1 |
| 2026-09-20 | Tai Nguyen Van, minhnd1307-tech, nhhung18 | Nộp brief, PRD, UI flow; thử hook AI log. | 7 |
| 2026-09-21 | minhnd1307-tech | Dọn thông điệp thử log khỏi README. | 1 |
| 2026-09-23 | Hung Nguyen, Tai Nguyen Van, nhhung18 | Đổi tên DealMind, chuẩn hóa PRD và worklog. | 5 |
| 2026-09-24 | Tai Nguyen Van | Landing page, cấu trúc frontend và điều hướng theo vai trò. | 12 |
| 2026-09-25 | Tai Nguyen Van | Giao diện mẫu cho admin, lead và trainee. | 8 |
| 2026-09-26 | Tai Nguyen Van, minhnd1307-tech | Kiến trúc, sơ đồ và định nghĩa chỉ số đánh giá persona. | 4 |
| 2026-09-27 | Minh Nguyen, minhnd1307-tech | Docker/dev script, RAG, fact-check theo phiên bản và ngày hiệu lực. | 4 |
| 2026-09-28 | Minh Nguyen, Tai Nguyen Van, minhnd1307-tech, nhhung18 | Cấu hình pgAdmin, tenant API key và cập nhật UI mẫu. | 9 |
| 2026-09-29 | Minh Nguyen, Tai Nguyen Van, ThucNguyen1705, minhnd1307-tech | Nối fact-check, Windows AI log, gợi ý hội thoại, đo chi phí LLM. | 23 |
| 2026-09-30 | Minh Nguyen, Tai Nguyen Van, minhnd1307-tech, nhhung18 | Auth, SQLAlchemy/Alembic, data dictionary, voice API và benchmark Qwen. | 22 |
| 2026-10-01 | Minh Nguyen, Tai Nguyen Van, minhnd1307-tech, nhhung18 | API quản trị/lead/trainee, dữ liệu seed, lưu phiên; kiểm ổn định SalesLLM. | 46 |
| 2026-10-02 | Minh Nguyen, ThucNguyen1705, minhnd1307-tech, nhhung18 | Thiết kế UI, voice practice, chọn persona, job sinh cây và phép đo scale. | 20 |
| 2026-10-03 | Minh Nguyen, Tai Nguyen Van, ThucNguyen1705, minhnd1307-tech, nhhung18 | Quản lý kịch bản/thẩm định, tách admin công ty, bỏ tự đăng ký; cập nhật avatar/vision. | 29 |
| 2026-10-04 | Hung Nguyen, Minh Nguyen, Tai Nguyen Van, minhnd1307-tech, nhhung18 | Bổ sung sơ đồ HTML, ca kiểm thử thủ công, MinIO cho tài liệu và ghi âm. | 17 |
| 2026-10-07 | Hung Nguyen, Tai Nguyen Van, ThucNguyen1705, minhnd1307-tech, nhhung18 | Đổi embedding sang OpenAI, hướng dẫn GCP/CI-CD, ElevenLabs và tách luồng xử lý. | 15 |
| 2026-10-08 | Minh Nguyen, Tai Nguyen Van, minhnd1307-tech | Xem tài liệu trong trình duyệt, hướng dẫn deploy và tích hợp avatar. | 8 |
| 2026-10-09 | Minh Nguyen, minhnd1307-tech | Cập nhật DH Live và kiểm thử call room; tài liệu review code. | 4 |
| 2026-10-10 | Minh Nguyen, Tai Nguyen Van, ThucNguyen1705, minhnd1307-tech | Golden dataset/báo cáo persona, log web, deploy có backup, runner tự host và avatar. | 18 |
| 2026-10-11 | Minh Nguyen, minhnd1307-tech | Kiểm thử platform/security/maintenance, usage và giao diện tracing/thông báo. | 5 |
| 2026-10-12 | Minh Nguyen, ThucNguyen1705, minhnd1307-tech | Langfuse metadata-only, usage chart/health, soát và phân loại tài liệu dự án. | 14 |
| 2026-10-13 | Hung Nguyen, Minh Nguyen, Tai Nguyen Van, minhnd1307-tech, nhhung18 | Billing/usage tests, lịch sử chat, revision ping, CI deploy, audio và thông báo. | 32 |
| 2026-10-14 | Minh Nguyen, Tai Nguyen Van, minhnd1307-tech | Đồng ý media/vision, kiểm thử tích hợp, readiness/backup, request log và ghi âm toàn cuộc. | 18 |
| 2026-10-15 | Hung Nguyen, Minh Nguyen, Tai Nguyen Van, ThucNguyen1705, minhnd1307-tech, nhhung18 | Thiết kế lại UI, tài liệu hỗ trợ, giọng điệu, phân tích camera, request log và showcase accounts. | 30 |
| 2026-10-16 | Hung Nguyen, Minh Nguyen, Tai Nguyen Van, ThucNguyen1705, minhnd1307-tech, nhhung18 | Sửa CI/call room, tài khoản lead dùng thử, marketing và giọng khách theo tính cách. | 31 |
| 2026-10-17 | Minh Nguyen, ThucNguyen1705, minhnd1307-tech | Rubric tùy chỉnh/import sheet/phiên bản, editor cây, hướng dẫn sử dụng và mục lục evaluation. | 12 |
| 2026-10-18 | minhnd1307-tech | Dựng cây từ claim hợp lệ, AI viết lời thoại theo lô, lưu phạm vi intent và kiểm chứng builder. | 1 |

Tổng **396 commit**, 27 ngày có author date; xem [toàn bộ commit kèm mã, ngày và tác giả](docs/worklog.md).

## Bằng chứng kết quả

| Mốc | Chứng từ | Kết luận đúng phạm vi |
|---|---|---|
| 01/10 | [Nghiệm thu PR #15](eval/results/pr15_stabilization/REPORT.md) | 109 test; text Gemini và benchmark mẫu đã chạy. |
| 02–04/10 | [Fact-check thủ công](eval/results/manual_test_cases.md), [scale](eval/results/scale/scale_summary.md) | 5 ca thủ công; scale cây mới đo 4 bậc tới 10K từ. |
| 10/10 | [Persona judge](eval/results/persona_judge/gpt-4.1/REPORT.md) | 47/100 phiên; chưa đủ để tuyên bố chất lượng tổng quát. |
| 14/10 | [Release readiness](docs/RELEASE_READINESS.md), [API chat/voice](eval/results/release_paid_smoke_20261014.json) | Kiểm local/backup; giữ riêng kết quả production lịch sử. |
| 17/10 | [Xưởng → trainee](eval/results/scenario_trainee_e2e_20261017.json) | Catalog lỗi trước merge; chưa có lần nghiệm thu lại toàn luồng. |
| 18/10 | [Builder](eval/results/scenario_builder_20261018.json) | Hai mẫu OpenAI thật, đều 0 lỗi chặn; kiểm local. |

## Đợt hoàn thiện hồ sơ 18/10

- Hoàn thiện README, checklist 10 deliverable, journal hồi cứu và bản xuất commit history.
- Chuẩn hóa báo cáo evaluation và thay liên kết ảnh smoke bị mất bằng mô tả đúng trạng thái.
- [Kiểm Live URL](eval/results/submission_live_url_20261018.json): trang chủ/ping/ready 200.
- [Xuất Langfuse](eval/results/langfuse_demo_metadata_20261018.json): 3 observation của 1 trace DEMO, chỉ metadata.
- Không triển khai ứng dụng, đổi tài khoản production hay chạy benchmark AI mới trong đợt này.

