# Rubric chấm điểm riêng của công ty

Quản trị công ty mở **Khung đánh giá** tại `/cong-ty/khung-danh-gia`.
Mỗi công ty có một phiên bản đang áp dụng, cùng các bản nháp và lịch sử riêng.

## Luồng sử dụng

1. Chọn **Tạo trên giao diện** / **Chỉnh rubric đang dùng**, hoặc **Tạo từ tài liệu**.
2. Đặt **Tên khung đánh giá** (tối đa 160 ký tự), hiển thị ở khung đang dùng và lịch sử.
   Nhập từ tài liệu điền sẵn tên file bỏ phần mở rộng; bản cũ chưa có tên dùng tên tài liệu
   hoặc “Khung đánh giá bán hàng”. Thêm/bớt 1–30 **tiêu chí chấm riêng** theo công ty. Bốn nhóm nhu cầu/phản đối/chốt/thái độ
   chỉ là bộ gợi ý. Mỗi tiêu chí có tên, mô tả, trọng số và thang riêng: số nguyên
   từ 0 đến 1000 (ví dụ 1–5, 0–10) hoặc Đạt/Không đạt (1/0). Tổng trọng số bằng 100%.
   Mục quan sát bên trong hướng dẫn chấm tiêu chí đó; muốn có điểm/trọng số riêng thì thêm tiêu chí chấm riêng.
3. Chọn thang tổng tối đa (1–1000) và ngưỡng đạt theo thang đó. Các mức phải phủ đủ
   thang tiêu chí, không chồng lấn: có thể ghi `1`, `2–3`, `4–5`.
   Khi đổi thang, sửa lại các mức. Tùy chọn số điểm tổng trừ mỗi lỗi thông tin đã được
   fact-check kết luận INCORRECT kèm trích dẫn tài liệu.
4. Chọn hội thoại hoàn thành trong **Chấm thử trên hội thoại đã lưu**, bấm
   **Chấm thử cấu hình này**. Danh sách gồm 30 phiên gần nhất của công ty. Kết quả
   có điểm tổng, điểm nhóm, trích lời Sale, nhận xét và cảnh báo. Sửa cấu hình sẽ
   bỏ kết quả thử cũ. Chấm thử không ghi đè điểm, lượt nói hoặc hàng đợi duyệt thật.
5. Bấm **Lưu bản nháp mới**. Backend lưu phiên bản mới; rubric đang dùng chưa đổi.
   Có thể đóng trang và mở lại nháp qua **Xem / chỉnh bản sao**.
6. Ở **Bản nháp & lịch sử phiên bản**, chọn **Áp dụng**, xem lại tóm tắt rồi xác nhận.
   Phiên luyện bắt đầu sau đó dùng bản mới. Phiên đang luyện, đang chờ chấm và
   điểm đã lưu tiếp tục dùng rubric ghim lúc bắt đầu. Báo cáo hiện phiên bản đó.
7. Muốn quay lại chuẩn cũ, chọn **Dùng lại** trên phiên bản đã từng áp dụng.
   Chỉnh nội dung luôn tạo phiên bản mới, không sửa đè lịch sử.
8. Bấm **Xoá** ở bản nháp hoặc bản đã từng áp dụng, xem tên/số phiên bản và xác nhận.
   Không xoá được bản đang dùng; cần áp dụng bản khác trước. Bản đã xoá không còn
   trong danh sách và không thể áp dụng lại. Hệ thống giữ rubric/trục cho phiên đã ghim,
   để chấm phiên đang chờ và đọc điểm/báo cáo cũ. Số phiên bản đã xoá không được dùng lại.
   Thao tác chỉ thành công sau khi backend ghi nhận; có nhật ký và kiểm quyền công ty.

Modal soạn thảo hiển thị danh sách tiêu chí gọn; mở từng tiêu chí để sửa tên,
mô tả, trọng số và thang điểm. Hành vi quan sát và mức điểm có mục mở riêng.
Nguồn, cảnh báo và văn bản đối chiếu được thu gọn, vẫn giữ đầy đủ nội dung.
Điểm/ngưỡng đạt, quy tắc trừ điểm và chấm thử nằm bên phải trên desktop,
xếp một cột trên màn hình hẹp. Chân modal luôn hiện tổng trọng số và nút lưu.
Ô chưa hợp lệ tự mở các mục chứa nó trước khi trình duyệt yêu cầu sửa.

## Nhập từ tài liệu

- Excel `.xlsx`, PDF có chữ, TXT UTF-8, Markdown: tối đa 10 MB và 40.000 ký tự sau trích xuất.
- Khi tải Excel, hệ thống đọc danh sách tab trước, chưa gọi AI. Chọn một hoặc nhiều tab
  chứa định nghĩa tiêu chí/mức điểm/cấu hình tổng rồi bấm **Đọc N tab đã chọn**.
  Mỗi tab hiển thị số dòng/cột, trạng thái ẩn và số ô công thức. Không chọn sẵn tab;
  phiếu đã chấm và bảng theo dõi nhân viên thường không cần đưa vào rubric.
  Chỉ nội dung các tab được chọn gửi sang AI và lưu vào văn bản nguồn của bản đề xuất.
- Có thanh tiến trình không xác định phần trăm khi đọc danh sách tab và khi tạo đề xuất.
  Dải màu xanh chạy lặp lại khi chờ; nếu hệ điều hành yêu cầu giảm chuyển động,
  giữ dải tĩnh và dòng trạng thái. Không hiển thị phần trăm AI hoàn thành khi chưa có số đo.
  Chỉ mở form khi backend trả bản đề xuất hợp lệ; lỗi sẽ dừng thanh và giữ lựa chọn tab để thử lại.
- Excel đọc bảng ở các sheet được chọn (kể cả sheet ẩn), giữ tên sheet/tọa độ ô và phần trăm
  như 25%, không bắt buộc mẫu cột cố định. Ô gộp giữ nội dung ở ô đầu; không đọc ảnh/biểu đồ.
  Tối đa 20 sheet, 2.000 dòng/50 cột mỗi sheet, 50.000 ô và 20 MB sau giải nén.
  Công thức hoặc ô lỗi trong tab được chọn bị từ chối kèm vị trí: dùng **Paste Values** trên bản sao trước khi tải.
  Công thức trong tab không chọn không chặn nhập; giới hạn an toàn file/giải nén/số ô vẫn kiểm toàn workbook.
  Không tự tính công thức hay lấy giá trị cache có thể cũ. `.xls`/`.xlsb` cần lưu thành `.xlsx`;
  `.xlsm` hoặc workbook chứa macro không được nhận. File mã hóa cần lưu bản không khóa.
  PDF scan cần OCR trước; hiện chưa hỗ trợ DOCX.
- AI tạo đề xuất trong form, chưa tự lưu hoặc áp dụng. Tiêu chí từ nguồn kèm
  trích dẫn đã kiểm tra là đoạn nguyên văn; tiêu chí đề xuất/nhập tay được ghi rõ
  chưa có trích dẫn. Có văn bản nguồn để đối chiếu, chưa có số trang PDF.
  Nếu AI trích sai nguyên văn, hệ thống bỏ trích dẫn đó và cảnh báo tiêu chí cần
  được xem lại như một đề xuất, không trình bày nó là nội dung có căn cứ từ nguồn.
- Tài liệu không có tiêu chí chấm hội thoại (ví dụ công thức nấu ăn, tồn kho hoặc
  chỉ KPI doanh thu/số cuộc gọi) trả lỗi 422 “Không tìm thấy tiêu chí chấm hội thoại”.
  Đây là từ chối nội dung, không yêu cầu AI sửa để bịa tiêu chí; không tạo bản nháp.
  Giao diện dừng tiến trình và hiện lý do. Nhận diện liên quan vẫn do AI thực hiện;
  mẫu thử không chứng minh đúng tuyệt đối cho mọi tài liệu mơ hồ hoặc chỉ thị độc hại.
- Trọng số luôn là phần trăm, độc lập với thang tổng: 60%/40% vẫn giữ 60/40 khi
  tổng là 10 điểm. Nếu đề xuất sai cấu trúc hoặc không qua kiểm tra cấu hình,
  backend yêu cầu AI sửa tối đa một lần; vẫn sai thì báo lỗi, không trả bản sai vào form.
  Lỗi hạn mức/kết nối không được thử lại ở bước sửa đề xuất này. Mỗi lượt gọi vẫn tính hạn mức.
- Quản trị cần duyệt trọng số, ngưỡng đạt và mức điểm AI đề xuất khi nguồn thiếu.
  AI giữ tiêu chí, tên và thang điểm trong nguồn, kể cả kỹ năng ngoài bốn nhóm mặc định.
  KPI doanh thu, số cuộc gọi, tỷ lệ chuyển đổi cần dữ liệu ngoài hội thoại được đưa vào
  danh sách chưa áp dụng, kèm lý do. Chưa tích hợp CRM để chấm KPI này.
- Khi bấm Lưu, nguồn, cảnh báo và tiêu chí lưu cùng phiên bản. Tài liệu rubric
  tách khỏi kho RAG sản phẩm, không thay tài liệu fact-check.

## Cách tính điểm

AI đọc mô tả, tiêu chí con và mức điểm của đúng rubric đã ghim. Nhóm có điểm
phải kèm bằng chứng trích đúng lời Sale đã lưu.

Nếu không có cơ hội thể hiện hoặc thiếu dữ liệu, nhóm hiện **Chưa đủ cơ sở đánh giá**
kèm lý do, thay vì nhận 0. Có cơ hội nhưng Sale bỏ lỡ thì vẫn chấm thấp có bằng chứng.
Việc nhận diện cơ hội do AI đánh giá, cần nghiệm thu trên hội thoại thực tế.

Điểm từng tiêu chí lưu và hiển thị theo thang gốc; ví dụ **4/5**, **Đạt**.
Tỷ lệ quy đổi = (điểm − nhỏ nhất) / (lớn nhất − nhỏ nhất). Với thang 1–5,
1 là 0%, 4 là 75%, 5 là 100%; với binary, Không đạt là 0%, Đạt là 100%.
Tổng = trung bình có trọng số của các tỷ lệ đã đánh giá × thang tổng,
trừ mức phạt × số lỗi có bằng chứng, thấp nhất 0. Mức phạt dùng đơn vị thang tổng.
Ví dụ Lắng nghe 4/5, trọng số 60%; Tuân thủ Đạt, trọng số 40% → 8,5/10.
Một lỗi có mức trừ 1 điểm tổng → 7,5/10.

Để giữ tương thích, database lưu tổng quy đổi 0–100, làm tròn một lần sau trừ phạt;
báo cáo đổi về thang tổng đã ghim (tối đa hai chữ số thập phân). Độ phân giải tổng là 1%.
Ví dụ nhóm phản đối trọng số 30% chưa có cơ sở, ba nhóm còn lại đều 80 điểm,
không lỗi thông tin → tổng 80/100, không phải 56/100.
Nếu không đánh giá được nhóm nào có trọng số, hệ thống báo chưa chấm được,
không tạo điểm tổng giả.

Phiên có nhóm chưa đủ cơ sở được chuyển Lead xem lại. Lead có thể duyệt hoặc sửa
điểm nhóm đã đánh giá; không nhập điểm cho nhóm chưa đủ cơ sở. Biểu đồ và trung
bình bỏ giá trị chưa đánh giá khỏi mẫu số. Phiên cũ không tự chấm lại khi đổi rubric.
Dashboard năng lực, tiến bộ và xét cấp chứng nhận mới chỉ gộp phiên thuộc rubric đang dùng;
đổi phiên bản sẽ bắt đầu tập thống kê mới. Điểm ở thống kê/danh sách là điểm quy đổi /100,
không dùng để kết luận hai rubric khác nhau tương đương. Lịch sử vẫn mở được báo cáo gốc.
Lịch sử phiên hiển thị phiên bản và ngưỡng đạt quy đổi của chính rubric đã ghim;
không tô màu theo ngưỡng hiện tại. Ngưỡng quy đổi giữ phần lẻ (ví dụ 151/200 = 75,5/100),
không làm tròn xuống khiến phiên chưa đạt được hiển thị là đạt.
Tab **Theo tiêu chí** trên báo cáo hiển thị bằng chứng cho mọi mã tiêu chí riêng,
kể cả khi công ty không dùng mã mặc định `objection`.

## Giới hạn vận hành

Nhập tài liệu và chấm thử dùng model grader của backend, tính vào hạn mức AI công ty.
Grader gửi số lượt sale gốc để tránh chấm nhầm lượt khách. Nếu AI trả JSON/điểm/bằng chứng
không hợp lệ, hệ thống yêu cầu sửa tối đa một lần rồi kiểm tra lại đầy đủ; lần sửa cũng dùng
hạn mức AI và có thể tăng thời gian chờ. Vẫn sai thì báo lỗi, không lưu điểm sai.
Chấm thử dùng fact-check đã lưu, chưa chạy lại theo tài liệu sản phẩm mới.
Điểm thử và điểm cũ có thể thuộc các rubric khác nhau.
Hiện hỗ trợ số nguyên, tổng có trọng số và một luật trừ thông tin đã kiểm chứng.
Thang có điểm lẻ, công thức đặc thù, điều kiện loại trực tiếp hoặc KPI CRM chưa có bộ thực thi riêng.
AI phải cảnh báo các phần này để quản trị xem lại; chưa được coi là đã tự động hóa đúng chính sách gốc.

Chỉ quản trị công ty truy cập được; tenant lấy từ phiên đăng nhập. Bản đầu cấu hình
một mức trừ điểm tổng cho lỗi thông tin đã kiểm chứng. Luật văn bản cũ chưa được
thực thi được hiển thị rõ và không chuyển sang nháp mới. Chống thao túng máy chấm
tiếp tục gắn cờ cho Lead.

Migration `fcc6aeeece13` giữ rubric/điểm hiện có, đánh dấu rubric cũ đã từng áp dụng.
Downgrade bị chặn nếu còn điểm nhóm NULL để giữ ý nghĩa “chưa đủ cơ sở”.
Migration `7a14d9efeba6` thêm thang gốc/thang tổng/thứ tự, bỏ CHECK bốn mã cố định;
giữ điểm và thang 100 của rubric cũ. Downgrade bị chặn khi còn rubric động.

Mẫu thử mới: `Downloads/DealMind_Rubric_Mau/05_Rubric_Tieu_Chi_Rieng_Thang_5_Va_Dat.md`
(hai tiêu chí, thang 1–5 và Đạt/Không đạt, tổng 10). Bản trong repo ở
[`mock-documents/rubrics/`](../mock-documents/rubrics/05_Rubric_Tieu_Chi_Rieng_Thang_5_Va_Dat.md).

Mẫu Excel [13_Rubric_NOX_Excel.xlsx](../mock-documents/rubrics/13_Rubric_NOX_Excel.xlsx)
có 3 sheet: Tiêu chí, Mức điểm, Cấu hình. Sáu tiêu chí NOX có trọng số 25/20/20/15/10/10,
thang gốc riêng, tổng 20/ngưỡng 16, phạt 2 điểm mỗi lỗi thông tin có bằng chứng.
Bản để thử tải lên nằm ở `C:\Users\Admin\Downloads\DealMind_Rubric_Mau\13_Rubric_NOX_Excel.xlsx`.
