# Quy tắc làm việc với AI

## Kiểm tra đồng bộ GitHub trước khi thay đổi file

Quy tắc kiểm tra đồng bộ GitHub **chỉ áp dụng cho các tác vụ có thay đổi file** (chỉnh sửa, tạo mới, xóa file trong codebase).

Đối với các **tác vụ chỉ hỏi đáp về dự án, tra cứu thông tin, giải thích code/kiến trúc hoặc bất kỳ tác vụ nào không làm thay đổi file**: AI **không cần kiểm tra commit mới**, có thể trả lời trực tiếp ngay.

### Quy trình khi thực hiện task có thay đổi file:

1. **Kiểm tra remote trên GitHub**: Trước khi thực hiện thay đổi file, chạy kiểm tra ở nhánh hiện tại xem trên GitHub có commit nào mới không (chạy `git fetch` và so sánh HEAD của nhánh hiện tại với branch tương ứng trên remote/upstream).
2. **Yêu cầu người dùng pull**: Nếu remote có commit mới, AI phải dừng lại ngay, thông báo chi tiết danh sách commit mới cho người dùng và yêu cầu người dùng pull code về (`git pull`).
3. **Chỉ làm việc sau khi đồng bộ**: Tuyệt đối không được thực hiện bất kỳ thao tác sửa đổi hay triển khai tác vụ nào cho đến khi người dùng đã pull code và nhánh hiện tại đã được đồng bộ hoàn toàn với remote.

## Bắt buộc cập nhật trạng thái

Sau mỗi thay đổi đối với code, test, schema, dependency hoặc cấu hình chạy, AI
phải cập nhật `docs/STATUS.md` trong cùng task trước khi kết thúc.

Khi cập nhật:

1. Sửa đúng mục **Đã hoạt động**, **Đang mô phỏng** hoặc **Chưa triển khai** nếu
   trạng thái chức năng thay đổi.
2. Thêm một dòng vào **Thay đổi gần đây**, ghi ngày, kết quả và kiểm tra đã chạy.
3. Chỉ ghi điều đã được xác minh; nếu chưa chạy được kiểm tra, ghi rõ `chưa kiểm tra`.
4. Giữ tối đa 10 dòng gần nhất trong **Thay đổi gần đây**; xóa dòng cũ nhất khi
   vượt giới hạn để file luôn ngắn.
5. Không cập nhật status cho thay đổi chỉ sửa văn phong tài liệu.

