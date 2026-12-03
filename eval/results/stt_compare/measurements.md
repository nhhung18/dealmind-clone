# Số đo thô — STT ElevenLabs

Sinh tự động bởi `python eval/stt_compare.py report` từ `raw.jsonl`. Báo cáo: `REPORT.md`.

| Dịch vụ | Nhóm | n | WER | CER | Giữ đúng số | p50 (ms) | p95 (ms) | RTF | GPU p50 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ElevenLabs Scribe v2 | tat_ca | 108 | 0.7% | 0.2% | 100% | 2297 | 3364 | 0.33 | — |
| ElevenLabs Scribe v2 | sach | 36 | 0.3% | 0.1% | 100% | 2139 | 3878 | 0.33 | — |
| ElevenLabs Scribe v2 | on | 36 | 0.3% | 0.1% | 100% | 2372 | 3138 | 0.33 | — |
| ElevenLabs Scribe v2 | dien_thoai | 36 | 1.4% | 0.5% | 100% | 2312 | 3110 | 0.32 | — |
| ElevenLabs Scribe v2 | do_dai_ngan | 27 | 0.0% | 0.0% | — | 1627 | 2201 | 0.42 | — |
| ElevenLabs Scribe v2 | do_dai_vua | 45 | 0.0% | 0.0% | 100% | 2166 | 2727 | 0.38 | — |
| ElevenLabs Scribe v2 | do_dai_dai | 36 | 1.2% | 0.4% | 100% | 2814 | 3878 | 0.26 | — |

| Dịch vụ | Lời gọi | Lỗi | Audio đã gửi (s) | Chi phí ElevenLabs (USD) | Cùng chữ mọi lần | Cùng nguyên văn (kể cả dấu câu) |
|---|---:|---:|---:|---:|---:|---:|
| ElevenLabs Scribe v2 | 114 | 0 | 784.7 | 0.048 | 36/36 | 23/36 |

## Đoạn không có lời (mong đợi: rỗng)

- ElevenLabs Scribe v2 · `im_lang` → "" (rejected=None)
- ElevenLabs Scribe v2 · `tieng_on` → "" (rejected=None)
- ElevenLabs Scribe v2 · `im_lang` → "" (rejected=None)
- ElevenLabs Scribe v2 · `tieng_on` → "" (rejected=None)
- ElevenLabs Scribe v2 · `im_lang` → "" (rejected=None)
- ElevenLabs Scribe v2 · `tieng_on` → "" (rejected=None)

## Từng câu (biến thể sạch)

| Câu | ElevenLabs WER | Lời chuẩn |
|---|---:|---|
| s01 | 0% | Dạ em chào anh, em là Minh bên dự án Sunrise Riverside ạ. |
| s02 | 0% | Anh cho em xin năm phút được không ạ? |
| s03 | 0% | Dạ vâng, em hiểu ạ. |
| s04 | 0% | Căn hộ hai phòng ngủ diện tích 68 mét vuông, giá từ 3 tỷ 2 ạ. |
| s05 | 0% | Dự án đã có sổ hồng riêng từng căn, bàn giao quý tháng tư năm 2026. |
| s06 | 0% | Ngân hàng hỗ trợ vay tối đa 70% giá trị căn hộ, ân hạn nợ gốc 24 tháng. |
| s07 | 0% | Phí quản lý là 15 nghìn đồng một mét vuông mỗi tháng ạ. |
| s08 | 0% | Chủ đầu tư cam kết thuê lại với lợi nhuận 8% mỗi năm trong 3 năm đầu. |
| s09 | 0% | Dạ anh ơi, nếu anh thanh toán sớm 95% thì được chiết khấu thêm 5%, cộng với ưu đãi tặng gói nội thất trị giá 150 triệu, tổng lại anh tiết kiệm được gần 400 triệu so với thanh toán theo tiến độ ạ. |
| s10 | 0% | Về pháp lý thì dự án đã có giấy phép xây dựng, đã nghiệm thu phần móng và được ngân hàng Vietcombank bảo lãnh tiến độ, nên anh hoàn toàn yên tâm về việc bàn giao đúng hạn ạ. |
| s11 | 0% | Vị trí dự án cách trung tâm quận 1 khoảng 15 phút di chuyển, gần trường học quốc tế, bệnh viện và trung tâm thương mại, rất phù hợp cho gia đình có con nhỏ như anh chị. |
| s12 | 3% | Em gửi anh bảng tính dòng tiền qua Zalo nhé, anh xem thử phương án vay 20 năm, mỗi tháng trả khoảng 18 triệu, thấp hơn tiền thuê nhà hiện tại của anh ạ. |

## Bản chép lời mẫu (biến thể sạch, lần 1)

- **s01** chuẩn: Dạ em chào anh, em là Minh bên dự án Sunrise Riverside ạ.
  - ElevenLabs Scribe v2: Dạ em chào anh. Em là Minh bên dự án Sunrise Riverside ạ
- **s02** chuẩn: Anh cho em xin năm phút được không ạ?
  - ElevenLabs Scribe v2: Anh cho em xin năm phút được không ạ?
- **s03** chuẩn: Dạ vâng, em hiểu ạ.
  - ElevenLabs Scribe v2: Dạ vâng, em hiểu ạ.
- **s04** chuẩn: Căn hộ hai phòng ngủ diện tích 68 mét vuông, giá từ 3 tỷ 2 ạ.
  - ElevenLabs Scribe v2: Căn hộ hai phòng ngủ diện tích sáu mươi tám mét vuông, giá từ ba tỷ hai ạ.
- **s05** chuẩn: Dự án đã có sổ hồng riêng từng căn, bàn giao quý tháng tư năm 2026.
  - ElevenLabs Scribe v2: Dự án đã có sổ hồng riêng từng căn, bàn giao quý tháng tư năm 2026
- **s06** chuẩn: Ngân hàng hỗ trợ vay tối đa 70% giá trị căn hộ, ân hạn nợ gốc 24 tháng.
  - ElevenLabs Scribe v2: Ngân hàng hỗ trợ vay tối đa bảy mươi phần trăm giá trị căn hộ, ân hạn nợ gốc hai mươi tư tháng
- **s07** chuẩn: Phí quản lý là 15 nghìn đồng một mét vuông mỗi tháng ạ.
  - ElevenLabs Scribe v2: Phí quản lý là mười lăm nghìn đồng một mét vuông mỗi tháng ạ
- **s08** chuẩn: Chủ đầu tư cam kết thuê lại với lợi nhuận 8% mỗi năm trong 3 năm đầu.
  - ElevenLabs Scribe v2: Chủ đầu tư cam kết thuê lại với lợi nhuận tám phần trăm mỗi năm trong ba năm đầu
- **s09** chuẩn: Dạ anh ơi, nếu anh thanh toán sớm 95% thì được chiết khấu thêm 5%, cộng với ưu đãi tặng gói nội thất trị giá 150 triệu, tổng lại anh tiết kiệm được gần 400 triệu so với thanh toán theo tiến độ ạ.
  - ElevenLabs Scribe v2: Dạ anh ơi, nếu anh thanh toán sớm chín mươi lăm phần trăm thì được chiết khấu thêm năm phần trăm, cộng với ưu đãi tặng gói nội thất trị giá một trăm năm mươi triệu. Tổng lại anh tiết kiệm được gần bốn trăm triệu so với thanh toán theo tiến độ ạ.
- **s10** chuẩn: Về pháp lý thì dự án đã có giấy phép xây dựng, đã nghiệm thu phần móng và được ngân hàng Vietcombank bảo lãnh tiến độ, nên anh hoàn toàn yên tâm về việc bàn giao đúng hạn ạ.
  - ElevenLabs Scribe v2: Về pháp lý thì dự án đã có giấy phép xây dựng, đã nghiệm thu phần móng và được Ngân hàng Vietcombank bảo lãnh tiến độ, nên anh hoàn toàn yên tâm về việc bàn giao đúng hạn ạ.
- **s11** chuẩn: Vị trí dự án cách trung tâm quận 1 khoảng 15 phút di chuyển, gần trường học quốc tế, bệnh viện và trung tâm thương mại, rất phù hợp cho gia đình có con nhỏ như anh chị.
  - ElevenLabs Scribe v2: Vị trí dự án cách trung tâm quận một khoảng mười lăm phút di chuyển, gần trường học quốc tế, bệnh viện và trung tâm thương mại, rất phù hợp cho gia đình có con nhỏ như anh chị.
- **s12** chuẩn: Em gửi anh bảng tính dòng tiền qua Zalo nhé, anh xem thử phương án vay 20 năm, mỗi tháng trả khoảng 18 triệu, thấp hơn tiền thuê nhà hiện tại của anh ạ.
  - ElevenLabs Scribe v2: Em gửi anh bản tính dòng tiền qua Zalo nhé. Anh xem thử phương án vay hai mươi năm, mỗi tháng trả khoảng mười tám triệu, thấp hơn tiền thuê nhà hiện tại của anh ạ.

## Gửi song song

| Dịch vụ | Số yêu cầu | Tổng thời gian (ms) | Chậm nhất (ms) | Lỗi |
|---|---:|---:|---:|---:|
| ElevenLabs Scribe v2 | 4 | 3880 | 3872 | 0 |
