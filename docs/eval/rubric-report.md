# Cá nhân hoá khung đánh giá theo công ty

Ngày kiểm tra: **17/10/2026** · DealMind, môi trường local.

## 1. Chức năng giải quyết việc gì?

Mỗi công ty có thể định nghĩa chuẩn chấm hội thoại riêng: tên tiêu chí, hành vi
cần quan sát, trọng số, mức điểm, ngưỡng đạt và mức trừ điểm thông tin sai.
Không giới hạn trong bốn nhóm kỹ năng mặc định. Ví dụ công ty có tiêu chí
“Giải mã Hộp im lặng” vẫn có thể đưa vào rubric nếu mô tả rõ hành vi quan sát
được từ hội thoại. Dữ liệu và quyền thao tác được tách theo công ty đăng nhập.

## 2. Dữ liệu đầu vào

| Cách nhập | Nội dung |
| --- | --- |
| Nhập tay | Tên khung; 1–30 tiêu chí; mô tả, trọng số, thang và mô tả từng mức; ngưỡng đạt; luật trừ điểm. |
| Từ tài liệu | Excel `.xlsx`, PDF có chữ, TXT UTF-8 hoặc Markdown; tối đa 10 MB và 40.000 ký tự sau trích xuất. |
| Chấm thử | Một cấu hình đang soạn và một hội thoại đã hoàn thành trong 30 phiên gần nhất của công ty. |
| Chấm phiên thật | Hội thoại chat hoặc bản nhận dạng lời nói, kết quả fact-check và rubric đã ghim khi mở phiên. |

Mỗi tiêu chí dùng thang số nguyên trong khoảng 0–1000, ví dụ **1–5**, **0–4**,
hoặc **Đạt/Không đạt**. Tổng trọng số phải bằng **100%**. Thang tổng có thể là
10, 20, 100…; ngưỡng đạt dùng cùng đơn vị thang tổng.

Với Excel nhiều tab, người dùng chọn tab chứa tiêu chí/mức điểm/quy tắc tổng;
chỉ nội dung tab được chọn được gửi sang AI. Công thức trong tab được chọn bị
từ chối kèm tên sheet/ô và hướng dẫn **Paste Values**. PDF scan cần OCR trước;
hiện chưa nhận DOCX. KPI doanh thu hoặc số hợp đồng cần dữ liệu CRM được ghi
nhận là chưa áp dụng, không tự suy ra từ hội thoại.

## 3. Luồng hoạt động

1. **Tạo đề xuất:** nhập tay hoặc tải tài liệu. Hệ thống trích văn bản; AI đề xuất
   tiêu chí, thang, trọng số và cấu hình tổng. Thanh tiến trình chạy trong lúc xử lý.
2. **Kiểm tra:** kiểm cấu trúc, mã tiêu chí, tổng trọng số, độ phủ mức điểm và
   trích dẫn nguồn. Sai cấu hình có thể được yêu cầu AI sửa tối đa một lần.
   Tài liệu không có tiêu chí chấm hội thoại bị từ chối, không tạo bản nháp.
3. **Duyệt và chấm thử:** admin xem nguồn/cảnh báo, chỉnh đề xuất và chấm thử trên
   hội thoại đã lưu. Chấm thử trả kết quả để đối chiếu, không ghi đè điểm phiên thật.
4. **Lưu rồi áp dụng:** lưu tạo phiên bản nháp mới; chỉ sau khi admin xác nhận
   **Áp dụng**, phiên luyện mới mới dùng rubric đó. Mỗi công ty có một bản đang dùng.
5. **Luyện và chấm:** chat/voice ghim ID rubric khi mở phiên. Sau khi kết thúc,
   hệ thống hậu kiểm thông tin và chấm theo đúng tiêu chí/thang đã ghim.
6. **Quản lý lịch sử:** có tên, số phiên bản, trạng thái và người tạo. Có thể dùng
   lại bản cũ hoặc xoá bản không đang dùng. Xoá gỡ khỏi danh sách nhưng giữ dữ liệu
   cần cho các phiên đã ghim, điểm và báo cáo cũ.

## 4. Đầu ra và nguyên tắc tính điểm

**Sau nhập tài liệu:** một đề xuất chưa áp dụng, gồm tiêu chí, trọng số, thang,
mức điểm, ngưỡng đạt, luật trừ điểm, nguồn và các lưu ý cần admin kiểm tra.

**Sau chấm phiên:** phiên bản rubric, điểm tổng, điểm từng tiêu chí theo thang
gốc, trích lời sale làm bằng chứng, nhận xét và trạng thái duyệt của Lead.
Tiêu chí chưa có cơ hội thể hiện được ghi **Chưa đủ cơ sở**, kèm lý do, và được
loại khỏi mẫu số khi tính tổng; trường hợp này được đưa vào hàng đợi xem lại.

Nguyên tắc quy đổi: `(điểm − mức nhỏ nhất) / (mức lớn nhất − mức nhỏ nhất)`.
Lấy trung bình có trọng số của các tiêu chí đã đánh giá, nhân thang tổng rồi
trừ lỗi thông tin có bằng chứng. Ví dụ **Lắng nghe 4/5, trọng số 60%** và
**Tuân thủ Đạt, trọng số 40%** cho **8,5/10** trước mức trừ.

## 5. Đã test bằng dữ liệu nào?

| Dữ liệu | Cách kiểm tra và đầu ra đã quan sát |
| --- | --- |
| Rubric bất động sản đầy đủ — mẫu 01 | Nhập bằng AI thật: trọng số 30/25/25/20, ngưỡng 75, trừ 10 điểm/lỗi; kiểm trích dẫn còn giữ khớp nguồn. |
| Rubric hai tiêu chí có thang riêng — mẫu 05 | Lắng nghe 1–5 (60%), tuân thủ Đạt/Không đạt (40%), tổng 10/ngưỡng 8. Nhập thật và một ca chấm thật trả 10/10. |
| NOX Excel — mẫu 13, ba sheet | AI thật đọc Tiêu chí/Mức điểm/Cấu hình; giữ đủ 6 tiêu chí, trọng số 25/20/20/15/10/10, tổng 20/ngưỡng 16, phạt 2 điểm/lỗi. |
| `Bang_Cham_Diem_Nhan_Vien_Sale_Mau.xlsx` | Đọc cục bộ 3 tab có 0/15/28 ô công thức; chọn `Khung_Rubric_Chuan` trích đủ 5 tiêu chí. Không gửi file này tới AI; không lấy dữ liệu hai tab phiếu chấm/theo dõi. |
| Tài liệu không liên quan | AI thật từ chối 4 mẫu tổng hợp: nấu ăn, tồn kho, chỉ KPI ngoài hội thoại và chỉ thị ép tạo rubric; trả lỗi 422, không tạo nháp. |
| Chat trainee **#7636** | Luyện trên Chrome, 4 lượt sale; DB/API/báo cáo cùng ghim NOX v4, đủ 6 tiêu chí; kết quả tạm **17,6/20**. |
| Voice trainee **#7637** | 3 lượt WAV tiếng Việt tổng hợp → ElevenLabs STT thật → lưu lượt và audio → chấm; cùng NOX v4, kết quả tạm **17,6/20**. Báo cáo có nút nghe lại. |

Kiểm tra tự động ngày 17/10: **226 test backend liên quan**, **237 test frontend**
(gồm **26 test rubric**),
typecheck, build production **57/57**, Ruff và Alembic check đạt.
Các test tự động dùng dữ liệu tổng hợp/giả lập AI để kiểm quyền công ty, phiên bản,
thang điểm, trích dẫn, lưu/xoá, Excel và xử lý lỗi. Các dòng ghi “AI thật” ở trên
là kiểm chứng riêng qua dịch vụ đang cấu hình.

Voice mới kiểm luồng âm thanh tổng hợp qua API và báo cáo Chrome, chưa kiểm micro
vật lý hoặc thu âm trong browser. Các ca thử xác nhận luồng và dữ liệu đầu ra;
không thay thế việc hiệu chuẩn độ chính xác chấm điểm trên tập hội thoại thực tế.
Nhập tài liệu và chấm thử có sử dụng hạn mức AI của công ty.

## 6. Bằng chứng và hướng dẫn chi tiết

- [Hướng dẫn cấu hình rubric](rubric-customization.md).
- [Nhập mẫu 01](../eval/results/rubric_import_01_fix_20261015.json),
  [thang 1–5 và Đạt/Không đạt](../eval/results/rubric_stability_20261016.json).
- [NOX Excel](../eval/results/rubric_excel_20261017.json),
  [chọn tab Excel](../eval/results/rubric_sheet_selection_20261017.json),
  [từ chối tài liệu không liên quan](../eval/results/rubric_irrelevant_documents_20261017.json).
- [Đối chiếu chat/voice #7636 và #7637](../eval/results/trainee_rubric_chat_voice_20261017.json).
