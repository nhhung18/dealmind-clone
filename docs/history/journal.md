# Development Journal — Team P-048 / DealMind

Cập nhật **18/10/2026**. Mã đề tài `BDSO2O-08`.

Đây là **nhật ký hồi cứu** được tổng hợp ngày 18/10 từ [lịch sử Git](worklog.md),
[trạng thái](../STATUS.md) và chứng từ evaluation. Không
phải ghi chép hằng ngày tại thời điểm phát triển. Mục “Bài học” là nhận xét khi
đối chiếu chứng từ, không gán cảm nhận hay phát ngôn cho từng thành viên.
Không suy số giờ công, cuộc họp hoặc kế hoạch cũ từ commit.

## Khởi tạo — 10–19/09/2026

**Mục tiêu thể hiện trong repo:** tạo nền tảng để nhóm phát triển agent.

**Ghi nhận:** commit `dd0e6ec` ngày 10/09 khởi tạo repository. Các ngày còn lại
trong khoảng này không có author date trong lịch sử baseline; không suy ra nhóm
không làm việc hoặc đã hoàn thành tính năng nào.

**Bài học khi tổng hợp:** khung repo giúp khởi động, nhưng phải tách khỏi bằng
chứng hệ thống thực thi. Nguồn: [commit history](worklog.md).

## Tuần 20–26/09 — Chốt bài toán và dựng giao diện

**Mục tiêu thể hiện qua tài liệu/commit:** xác định người dùng, luồng nghiệp vụ
và hình dung sản phẩm trước khi nối AI/backend.

**Đã ghi nhận:** nộp brief, PRD, UI flow; đổi tên DealMind; dựng landing page,
điều hướng và giao diện mẫu cho admin, lead, trainee. Ngày 26/09 bổ sung kiến trúc
và chỉ số đánh giá persona. Tác giả từng commit có trong worklog.

**Vấn đề và hướng xử lý thể hiện trong repo:** giao diện giai đoạn này là mock.
Các đợt sau phải nối API và lưu dữ liệu; không dùng UI hiện hữu làm bằng chứng
nghiệp vụ đã chạy thật.

**Bài học khi tổng hợp:** cần đọc trạng thái dữ liệu cùng giao diện; có màn hình
và có backend ghi nhận là hai mốc nghiệm thu khác nhau.

**Nguồn:** [PRD](../product/prd.md), [UI flow](../product/ui-flow.md),
[kiến trúc](../architecture/overview.md), [worklog](worklog.md).

## Tuần 27/09–03/10 — Nối RAG và khép luồng nghiệp vụ

**Mục tiêu thể hiện qua commit:** kiểm chứng lời sale theo tài liệu và đưa các
vai trò từ giao diện mẫu sang API/DB.

**Đã ghi nhận:** RAG, fact-check theo phiên bản/ngày hiệu lực và tenant API key;
auth, SQLAlchemy/Alembic; API quản trị tài khoản/nhóm/dự án/tài liệu/rubric, giao
bài và thẩm định; lưu phiên/lượt nói, voice practice và job dựng cây. Tách quản
trị công ty khỏi quản trị hệ thống, bỏ tự đăng ký. Có benchmark chi phí, retrieval
Qwen, SalesLLM và scale cây.

**Khó khăn và xử lý có chứng từ:** nghiệm thu PR #15 gặp output bị cắt token.
Adapter được bổ sung headroom; lần đo sau có 7 response benchmark với
`finish_reason=stop`. Fact-check có phép đo warmup riêng để phân biệt tải model
với thời gian pipeline. Đây là số đo của cấu hình thời điểm đó.

**Bài học khi tổng hợp:** giữ log lần thất bại và fingerprint code/cây giúp giải
thích kết quả; một phiên smoke thành công không thay thế benchmark nhiều tình huống.

**Nguồn:** [nghiệm thu PR #15](eval/results/pr15_stabilization/REPORT.md),
[log latency](eval/results/fact_check_latency/live_stages.json),
[benchmark Qwen](docs/EVAL_EMBEDDING_QWEN.md), [scale](eval/results/scale/scale_summary.md).

## Tuần 04–10/10 — Lưu trữ, voice, triển khai và đánh giá persona

**Mục tiêu thể hiện qua commit:** có bản demo truy cập được, giữ tài liệu/ghi âm
và kiểm chất lượng AI bằng bộ ca có đầu vào tham chiếu.

**Đã ghi nhận:** 12 sơ đồ HTML và 5 ca fact-check thủ công; MinIO cho tài liệu,
ghi âm theo lượt; embedding chuyển sang OpenAI; ElevenLabs STT/TTS; tích hợp avatar;
hướng dẫn GCP, workflow deploy, backup và trang xem log. Ngày 05–06/10 không có
author date trong snapshot Git; không tạo bản ghi công việc giả cho hai ngày đó.

**Khó khăn và kết quả có chứng từ:** đánh giá persona chỉ chạy được 47/100 phiên
vì hết credit. Giám khảo cùng model với khách AI; báo cáo ghi cờ vi phạm báo nhầm
và chưa đo độ nhạy. Scale cây chỉ có số đo tới 10K từ dù corpus/kế hoạch tới 50K.
Dữ liệu voice là audio tổng hợp, chưa chứng minh chất lượng micro thật.

**Bài học khi tổng hợp:** công bố đúng mẫu đã đo, giữ riêng kế hoạch và kết quả;
không chuyển số của Qwen sang embedding OpenAI khi chưa đo lại.

**Nguồn:** [fact-check thủ công](../../eval/results/manual_test_cases.md),
[persona judge](../../eval/results/persona_judge/gpt-4.1/REPORT.md),
[STT](../../eval/results/stt_compare/REPORT.md), [hướng dẫn deploy](../operations/deploy-gcp.md).

## Tuần 11–17/10 — Vận hành đa công ty, rubric và xưởng kịch bản

**Mục tiêu thể hiện qua commit:** quan sát hệ thống, quản lý usage/quota, điều
chỉnh rubric và cho lead quản lý kịch bản thực tế.

**Đã ghi nhận:** Langfuse và màn tracing, usage/chi phí, billing, thông báo,
consent media, soát tài liệu, lịch sử chat và ghi âm; nhiều đợt cải tiến UI.
Rubric có import sheet, thang điểm tùy chỉnh, đặt tên/xóa phiên bản; xưởng có
chỉnh sửa cây, kho phiên bản và hướng dẫn. Có kiểm thử API chat/voice thật và
diễn tập backup/restore trên bản sao riêng.

**Khó khăn và xử lý có chứng từ:**

- Tracing được giới hạn về metadata kỹ thuật, loại prompt/phản hồi khỏi API/UI.
- Smoke 14/10 chỉ xác nhận hai phiên local với audio tổng hợp; không suy thành
  nghiệm thu thiết bị hoặc chất lượng chấm trên dữ liệu thật.
- E2E xưởng → trainee ngày 17/10 bị chặn ở catalog do schema 4 mã trục không
  nhận rubric 6 tiêu chí. Schema sau merge đã đổi, nhưng chưa có lần nghiệm thu
  lại toàn luồng trong chứng từ đang lưu.
- Lượt thử rubric ghi nhận tiêu chí `customer_number_anchor` bị chấm khi chưa
  đủ tình huống đánh giá; chứng từ ghi chưa sửa.

**Bài học khi tổng hợp:** cần kiểm đúng phiên bản sau merge và đọc báo cáo thất
bại cùng báo cáo đạt. Không dùng số test pass để kết luận mọi luồng production đạt.

**Nguồn:** [STATUS](../STATUS.md), [release readiness](../operations/release-readiness.md),
[chat/voice thật](../../eval/results/release_paid_smoke_20261014.json),
[E2E 17/10](../../eval/results/scenario_trainee_e2e_20261017.json),
[rubric chat/voice](../../eval/results/trainee_rubric_chat_voice_20261017.json).

## Ngày 18/10 — Tối ưu dựng cây và hoàn thiện hồ sơ

**Đã ghi nhận trong baseline:** code dựng cấu trúc từ claim hợp lệ, AI chỉ viết
lời thoại theo lô, có schema và retry phần không hợp lệ. Hai lần đo OpenAI thật:
3 claim mất 4,812 s; 18 claim mất 3,922 s; đều không còn lỗi chặn. Chứng từ lưu
1.027 backend test đạt tại thời điểm kiểm, không phải chạy lại khi viết nhật ký.

**Đợt hoàn thiện hồ sơ này:** bổ sung journal/worklog, checklist nộp, cập nhật
README và báo cáo evaluation; kiểm website/ping/readiness đều HTTP 200; đọc và
xuất 3 observation của một trace DEMO từ Langfuse. Không gọi AI trả phí mới hay
thay đổi production. Frontend/backend deploy trả revision `f3674c1`, local là
`7c99934`; giữ hai phiên bản riêng trong chứng từ.

**Bài học khi tổng hợp:** tăng tốc một bước build không chứng minh tốc độ toàn
luồng. Hồ sơ có ích khi mỗi số đo dẫn được về ngày, model, dữ liệu và giới hạn.

**Nguồn:** [builder 18/10](eval/results/scenario_builder_20261018.json),
[HTTP demo](eval/results/submission_live_url_20261018.json),
[AI Logs](eval/AI_LOGS.md), [checklist hồ sơ](docs/SUBMISSION.md).

Slide và video demo cuối đã được nhóm cung cấp link và bổ sung vào [hồ sơ nộp bài](docs/SUBMISSION.md).

## Công việc còn mở khi chốt nhật ký

- Cấp tài khoản demo và kiểm tra lộ trình BGK bằng đúng tài khoản được chia sẻ.
- Commit/push và chốt nhánh hoặc commit cuối của bộ hồ sơ.
- Về sản phẩm: nghiệm thu lại E2E sau merge rubric, đánh giá chấm điểm độc lập,
  đo retrieval OpenAI hiện tại, micro/camera và tải thực. Đây là giới hạn kiểm
  chứng, không được đánh dấu hoàn tất chỉ bằng thay đổi tài liệu.
