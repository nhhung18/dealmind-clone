# Hoàn thiện luồng dữ liệu platform

> Lưu trữ ngày 18/10/2026: kế hoạch/báo cáo lịch sử, không phải nguồn trạng thái hiện tại.
> Đối chiếu [STATUS.md](../STATUS.md) và [UI_FLOW.md](../UI_FLOW.md); checklist cũ không chứng minh tính năng đã hoàn tất.

Baseline: `4b74b72`, dev, fetch origin và so sánh 0/0 ngày 2026-10-11.
Chủ dự án yêu cầu Codex tự triển khai.

1. Thêm metadata request/actor/session vào usage; ghi nhật ký tenant và bảo mật không chứa nội dung.
2. Lưu đọc thông báo trên DB, API theo user; quota snapshot tự suy tenant, platform chỉ đọc metadata.
3. Lưu lịch sử job scoring/index/scenario, claim/lease/recovery/retry; không liệt kê phiên đang luyện là job chờ.
4. Gỡ Simli theo yêu cầu mới; chỉ ghi vòng đời DH_live local, không tính phí avatar. Health kiểm xác thực thật và lưu lịch sử.
5. Nối frontend, bỏ guard demo của STT/TTS sau kiểm session/role/origin; sửa onboarding/phạm vi điểm.
6. Migration autogenerate, dictionary, test isolation/idempotency/concurrency/lỗi, Ruff/typecheck/build và UI.

Contract: không gửi hội thoại/tài liệu/password/token vào nhật ký, trace hoặc API platform.
Không dùng số liệu do client tự khai để tính chi phí. Không xóa dữ liệu khách, không commit secret,
không deploy. API cũ giữ tương thích khi có thể; báo trạng thái chưa xác minh thay vì suy đoán.


Đã triển khai đủ sáu bước. Migration local tới `db88ba7940fd`, 49 bảng;
alembic check và dictionary khớp model. Backend toàn bộ 628 đạt/1 bỏ qua (vision
E2E cần bật riêng); frontend 103 đạt và vision proxy 8 đạt sau cập nhật fixture.
Ruff, typecheck/build production và diff check đạt. Chrome kiểm vận hành,
tra request rỗng, quota công ty và mobile 390px không tràn. Đã sửa lỗi xưởng còn
gắn sự kiện vào nút đã xóa. Telemetry avatar không chặn renderer; mạng lỗi có
thể thiếu receipt. Không broadcast fixture tới khách, không deploy. OpenAI/Gemini xác thực được, endpoint ElevenLabs HTTP401 cần kiểm
quyền/key nếu sử dụng. Không có review Anti độc lập theo yêu cầu Codex tự làm.


Ngày 2026-10-11 đã chạy smoke web bằng sale DEMO, phiên #3574: 11 lượt AI thật
(customer 3, TTS 3, fact-check 3, embedding 1, grader 1), không có lỗi usage. Job
scoring hoàn thành; điểm tạm 42/100; DH_live kết thúc với 60 giây quan sát. Platform
hiển thị dữ liệu usage, job/avatar, request lookup và trace evaluation 11 bước đúng
tenant/session/actor/job. Bảy lượt model `gpt-6-luna` chưa định giá; USD 0.00852232
chỉ là tổng phần có giá. Chưa thử STT/index/scenario toàn luồng hoặc đo tải.
Bằng chứng và giới hạn: [kiểm thử web](../../eval/platform-web-smoke.md).
