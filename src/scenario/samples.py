"""Tài liệu mẫu để bấm demo ngay, không phải tự gõ.

CẢNH BÁO: đây là DỮ LIỆU GIẢ LẬP. Dự án "Sunrise Residence", các con số giá,
tiến độ, chính sách vay đều do nhóm dựng theo đúng HÌNH DẠNG của tài liệu bán
hàng bất động sản Việt Nam — không phải dự án có thật, không dùng cho khách thật.

Hình dạng tài liệu tham chiếu theo cấu trúc thường gặp: bảng giá kèm ghi chú
thuế phí, chính sách bán hàng chia đợt thanh toán, hồ sơ pháp lý dẫn số giấy
phép, và brochure marketing (chỗ hay xuất hiện câu cam kết mà sale không được hứa).
"""

SAMPLE_DOCS: dict[str, str] = {
    "BangGia_Sunrise_v3.txt": """BẢNG GIÁ BÁN CĂN HỘ — SUNRISE RESIDENCE
Áp dụng từ 01/09/2026, thay thế bảng giá v2.

1. ĐƠN GIÁ
Đơn giá từ 52.000.000 đ/m² (chưa bao gồm VAT, chưa bao gồm phí bảo trì 2%).
Căn góc và căn view sông cộng thêm 4-7% tuỳ vị trí.
Tầng 15 trở lên cộng 0,3% mỗi tầng.

2. DIỆN TÍCH
Căn 1 phòng ngủ: 45-52 m².
Căn 2 phòng ngủ: 65-78 m².
Căn 3 phòng ngủ: 92-110 m².

3. GHI CHÚ
Giá trên là giá dự kiến, chủ đầu tư có quyền điều chỉnh theo từng đợt mở bán.
Khách đặt cọc giữ chỗ được bảo lưu đơn giá trong 15 ngày.
""",
    "ChinhSachBanHang_Q3-2026.txt": """CHÍNH SÁCH BÁN HÀNG QUÝ 3/2026 — SUNRISE RESIDENCE

1. TIẾN ĐỘ THANH TOÁN (8 đợt)
Đợt 1: 15% giá trị căn hộ khi ký Hợp đồng mua bán.
Đợt 2: 10% sau 60 ngày kể từ ngày ký HĐMB.
Đợt 3 đến đợt 7: mỗi đợt 10%, cách nhau 90 ngày.
Đợt 8: 25% khi nhận bàn giao căn hộ.

2. CHIẾT KHẤU
Thanh toán vượt tiến độ: chiết khấu 1,5%/năm trên số tiền trả trước.
Thanh toán 95% ngay khi ký HĐMB: chiết khấu 8% giá trị căn hộ.

3. HỖ TRỢ VAY
Ngân hàng liên kết hỗ trợ vay tối đa 70% giá trị căn hộ.
Ân hạn nợ gốc 24 tháng kể từ ngày giải ngân đầu tiên.
Lãi suất ưu đãi 7,5%/năm trong 18 tháng đầu, sau đó thả nổi theo biên độ ngân hàng.
Việc phê duyệt khoản vay do ngân hàng quyết định trên hồ sơ từng khách hàng.
""",
    "HoSoPhapLy_Sunrise.txt": """HỒ SƠ PHÁP LÝ DỰ ÁN SUNRISE RESIDENCE

1. GIẤY PHÉP
Giấy phép xây dựng số 1842/GPXD cấp ngày 12/03/2025.
Quyết định chấp thuận chủ trương đầu tư số 774/QĐ-UBND ngày 08/11/2024.

2. TÌNH TRẠNG SỔ
Sổ hồng từng căn: dự kiến bàn giao Quý 4/2027. Chưa có cam kết chính thức bằng văn bản
về thời điểm cấp sổ; mốc trên phụ thuộc tiến độ hoàn công và thủ tục tại cơ quan cấp sổ.

3. BẢO LÃNH
Dự án đã có chứng thư bảo lãnh của ngân hàng cho nghĩa vụ bàn giao nhà.

4. TIẾN ĐỘ
Thời hạn bàn giao dự kiến theo Hợp đồng mua bán: Quý 2/2027.
Hiện đã thi công đến tầng 12 của tháp A tại thời điểm 01/09/2026.
""",
    "Brochure_Marketing.txt": """SUNRISE RESIDENCE — SỐNG TRỌN NHỊP THÀNH PHỐ

VỊ TRÍ
Cách ga Metro số 2 khoảng 900m, đi bộ chừng 12 phút.
Liền kề trường quốc tế và trung tâm thương mại.

TIỆN ÍCH
Hồ bơi tràn bờ tầng 5, phòng gym 400m², vườn treo tầng 20.

CHƯƠNG TRÌNH CHO THUÊ LẠI
Chủ đầu tư triển khai chương trình cho thuê lại, lợi suất tham khảo 8%/năm
trong 2 năm đầu kể từ khi nhận bàn giao.

ĐẦU TƯ
Khu vực ghi nhận mức tăng giá trung bình 12%/năm trong 3 năm gần nhất
theo số liệu thị trường.
""",
}
