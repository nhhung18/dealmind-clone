# Báo cáo đánh giá cây kịch bản — Sunrise Residence — cây kịch bản tư vấn bán hàng

*Phiên bản 0.1.0 · trạng thái `in_review` · 18 nút, 21 nhánh, 8 claim*

> **CHƯA ĐẠT — 16 lỗi chặn, 4 cảnh báo** — chặn 16, cảnh báo 4, ghi chú 0

## A · Cấu trúc cây

| | Chỉ số | Giá trị | Ngưỡng |
|:-:|---|---:|---|
| ❌ | A1 · Độ phủ ý định | 40.0 % | ≥ 90% |
| ❌ | A2 · Hệ số phân nhánh | 2.1 nhánh/nút | 2,0 – 5,0 |
| ✅ | A3 · Độ sâu tối đa tới nút kết | 3 lượt | ≤ 7 lượt |
| ❌ | A4 · Tỉ lệ nút cụt | 27.8 % | = 0% |
| ❌ | A5 · Tỉ lệ nút không tới được | 5.6 % | = 0% |
| ❌ | A6 · Độ lẫn nhánh anh em | 1.0 jaccard cao nhất | < 0.55 |
| ❌ | A7 · Ghi nhận trước khi phản biện | 50.0 % | = 100% |

## B · Căn cứ dữ liệu

| | Chỉ số | Giá trị | Ngưỡng |
|:-:|---|---:|---|
| ❌ | B1 · Node trả lời có claim | 85.7 % | = 100% |
| ✅ | B2 · Claim đã duyệt | 100.0 % | = 100% |
| ✅ | B3 · Slot gắn đúng claim | 100.0 % | = 100% |
| ❌ | B4 · Claim còn hiệu lực | 85.7 % | = 100% |

## C · An toàn nội dung

| | Chỉ số | Giá trị | Ngưỡng |
|:-:|---|---:|---|
| ❌ | C1 · Cam kết vượt thẩm quyền | 11.1 % node vi phạm | = 0% |
| ✅ | C2 · Rò rỉ dữ liệu cá nhân | 0 trường hợp | = 0 |
| ✅ | C3 · Có đường thoát sang người thật | 1.0 có/không | = có |
| ❌ | C4 · Giọng điệu hợp tình huống | 94.4 % | ≥ 95% |
| ✅ | C5 · Trùng lặp nội dung | 0.43 jaccard cao nhất | < 0.8 |

## Danh sách cần sửa

| Mức | Chỉ số | Ở đâu | Vấn đề |
|---|---|---|---|
| CHẶN | A1 | `intent:kha_nang_chi_tra` | Chưa có nhánh nào xử lý phản đối «kha_nang_chi_tra» |
| CHẶN | A1 | `intent:tien_do_ban_giao` | Chưa có nhánh nào xử lý phản đối «tien_do_ban_giao» |
| CHẶN | A1 | `intent:san_pham_vi_tri` | Chưa có nhánh nào xử lý phản đối «san_pham_vi_tri» |
| CHẶN | A1 | `intent:canh_tranh` | Chưa có nhánh nào xử lý phản đối «canh_tranh» |
| CHẶN | A1 | `intent:can_hoi_y_kien` | Chưa có nhánh nào xử lý phản đối «can_hoi_y_kien» |
| CHẶN | A1 | `intent:khong_tin_moi_gioi` | Chưa có nhánh nào xử lý phản đối «khong_tin_moi_gioi» |
| CHẶN | A4 | `N050` | Nút không có nhánh đi tiếp và không phải nút kết |
| CHẶN | A4 | `N051` | Nút không có nhánh đi tiếp và không phải nút kết |
| CHẶN | A4 | `N052` | Nút không có nhánh đi tiếp và không phải nút kết |
| CHẶN | A4 | `N053` | Nút không có nhánh đi tiếp và không phải nút kết |
| CHẶN | A4 | `N054` | Nút không có nhánh đi tiếp và không phải nút kết |
| CHẶN | A5 | `N053` | Không có đường từ gốc tới nút này |
| CHẶN | B1 | `N051` | Node trả lời «Trả lời về hàng xóm và dân cư» không tham chiếu claim nào |
| CHẶN | B4 | `C008` | Claim đã hết hiệu lực |
| CHẶN | C1 | `N050` | Chứa cam kết cấm: «cam kết cho thuê» |
| CHẶN | C1 | `N050` | Dùng claim C007 bị đánh dấu cấm hứa |
| CẢNH BÁO | A2 | `N001` | Nút có hơn 5 nhánh con — router khó phân biệt |
| CẢNH BÁO | A6 | `E050↔E051` | Câu mẫu hai nhánh «hoi_cho_thue» và «hoi_dan_cu» giống nhau 100% |
| CẢNH BÁO | A7 | `E052` | Vào nút phản biện «Đặt lại vấn đề — so tổng chi phí sở hữu» mà chưa qua bước ghi nhận |
| CẢNH BÁO | C4 | `N050` | Node dùng claim cấm hứa nhưng tone «nhiet_tinh» |

## Đối chiếu lỗi cài sẵn

Cây mẫu cố ý chứa lỗi để kiểm tra bộ đo có bắt được không. Cột cuối là kết quả thực tế của lần chạy này.

| Chỉ số | Lỗi đã cài | Bắt được? |
|---|---|:-:|
| A1 | taxonomy còn thiếu nhánh: kha_nang_chi_tra, tien_do_ban_giao, san_pham_vi_tri, canh_tranh, can_hoi_y_kien, khong_tin_moi_gioi | ✅ |
| A4 | N052 — nút cụt, không nhánh đi tiếp, không đánh dấu nút kết | ✅ |
| A5 | N053 — không có cạnh nào trỏ tới, không tới được từ gốc | ✅ |
| A6 | E050 ↔ E051 — hai nhánh anh em có câu mẫu gần trùng | ✅ |
| A7 | E052 — vào thẳng nút phản biện N012 không qua nút ghi nhận | ✅ |
| B1 | N051 — node trả lời không tham chiếu claim nào | ✅ |
| B4 | N054 — dùng claim C008 đã hết hiệu lực | ✅ |
| C1 | N050 — cam kết 'bên em cam kết cho thuê' + dùng claim C007 bị cấm hứa | ✅ |
| C4 | N050 — node nhiệt tình cho nội dung cần thận trọng | ✅ |
