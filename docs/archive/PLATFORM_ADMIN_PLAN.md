# Hoàn thiện quản trị nền tảng

> Lưu trữ ngày 18/10/2026: kế hoạch/báo cáo lịch sử, không phải nguồn trạng thái hiện tại.
> Đối chiếu [STATUS.md](../STATUS.md) và [UI_FLOW.md](../UI_FLOW.md); checklist cũ không chứng minh tính năng đã hoàn tất.

Baseline: `e0714e1` trên `dev`, đã fetch và đối chiếu `origin/dev` ngày 2026-10-10.
Chủ dự án yêu cầu Codex tự triển khai, không gọi Antigravity.

> Cập nhật 2026-10-11: MFA đã được gỡ theo yêu cầu chủ dự án. Các mục MFA bên dưới
> ghi kế hoạch ban đầu; trạng thái hiện tại ở [STATUS.md](../STATUS.md) và
> [hướng dẫn vận hành](../PLATFORM_ADMIN_OPERATIONS.md).

## Contract

- Giữ vai trò `admin` và `company_admin`; platform không được đọc tài liệu, hội thoại
  hoặc sửa điểm của công ty. Tenant nghiệp vụ luôn lấy từ tài khoản/API key.
- API cũ giữ tương thích. API mới ở `/api/v1/platform/*`, bảo mật cá nhân ở
  `/api/v1/auth/*`. Giao diện ghi chỉ báo thành công sau phản hồi backend.
- Công ty cũ không tự hết hạn hoặc có hạn mức mới. Hạn mức rỗng là không giới hạn;
  giá dịch vụ chưa cấu hình hiển thị chưa định giá, không hiển thị chi phí bằng 0.
- Tiền thanh toán lưu số nguyên đơn vị nhỏ nhất; chi phí AI dùng Decimal USD.
  Giá và lượng tiêu thụ của từng lần gọi được lưu để lịch sử không đổi theo bảng giá mới.
- Khóa/ngừng công ty thu hồi phiên; mở lại không làm token cũ sống lại.
- Admin nền tảng có mức quyền owner/support/billing/viewer riêng, không thêm vai trò
  nghiệp vụ. Tài khoản admin hiện hữu là owner để không khóa chủ hệ thống.
- MFA dùng TOTP, secret mã hóa bằng khóa server; không tự tạo hoặc ghi secret vào repo.
  Lời mời có thời hạn, dùng một lần; không tự gửi email khi chưa có dịch vụ gửi.
- Không chạy xóa dữ liệu thật trong task. Chính sách lưu giữ mặc định tắt. Xóa công ty
  phải qua yêu cầu có xác nhận và thời gian chờ ít nhất 7 ngày; giữ nhật ký và tài chính.

## Thứ tự và nghiệm thu

1. Model, migration cộng thêm, API hồ sơ/vòng đời công ty, gói/hạn mức/thanh toán,
   nhật ký platform, thông báo, onboarding và quản lý đội platform.
2. Đo sử dụng, giới hạn backend, giám sát lỗi/tác vụ, hỗ trợ qua request ID;
   không đưa nội dung của khách hàng vào telemetry.
3. Đăng nhập có hạn chế sai, MFA, đổi mật khẩu, quản lý phiên, lời mời kích hoạt.
4. Nối UI thực cho mọi nhóm; tìm kiếm/lọc/phân trang công ty; xác nhận thao tác ảnh hưởng.
5. Chính sách dữ liệu, công cụ bảo trì và báo cáo backup; tài liệu vận hành.
6. Test phân quyền, quota đồng thời, tiền, expiry, MFA/replay, invitation/replay,
   trạng thái thất bại và tenant isolation. Áp migration, alembic check, pytest,
   ruff, frontend typecheck/build và kiểm tra giao diện khi khả dụng.

## Phạm vi cần cấu hình khi triển khai

Khóa mã hóa MFA, bảng giá AI, ngân sách/gói thực, SMTP và cổng thanh toán thuộc môi
trường của chủ nền tảng. Giao diện phải phân biệt chưa cấu hình với đã hoạt động.
