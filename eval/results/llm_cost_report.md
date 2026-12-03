# Chi phí token của agent kịch bản theo từng vai LLM

Đo ngày 29/09/2026 bằng `python eval/llm_cost.py` trên key OpenAI của dự án — số liệu từ trường `usage` của từng lời gọi thật, không ước lượng. Tổng tiền đã tốn để đo: **$0.743**.

Giá: bảng Standard của OpenAI, ngữ cảnh ngắn (<272K), USD / 1M token — [developers.openai.com/api/docs/pricing](https://developers.openai.com/api/docs/pricing), đọc ngày 29/09/2026. Token suy nghĩ tính theo giá output. Quy đổi 1 USD = 26.000 đ (giả định).

| Model | Input | Cached input | Ghi cache | Output |
|---|--:|--:|--:|--:|
| `gpt-4.1` | $2.00 | $0.500 | $2.00 | $8.00 |
| `gpt-4.1-mini` | $0.40 | $0.100 | $0.40 | $1.60 |
| `gpt-5.6-sol` | $2.00 | $0.200 | $2.50 | $10.00 |
| `gpt-5.6-terra` | $2.00 | $0.200 | $2.50 | $12.00 |
| `gpt-5.6-luna` | $0.20 | $0.020 | $0.25 | $1.20 |

`gpt-5.6-sol` đang ở giá khuyến mãi (ít nhất tới 21/11/2026).

## Cách đo

Mỗi model chạy trọn quy trình với **mọi vai dùng cùng model đó**: trích claim từ 4 tài liệu mẫu (2.265 ký tự), dựng cây từ chính claim vừa trích (tối đa 2 vòng tự sửa), rồi một phiên luyện với khách `de_dat` trên cùng một cây đã qua cổng đo (`20260929-173025-a12b`). Sale trả lời bằng câu chuẩn của nút đang chờ.

Mức suy nghĩ của dòng GPT-5.6: trích claim / dựng cây `low`, ba vai trong phiên luyện `none` (mặc định trong `src/scenario/llm_client.py`, đổi bằng `OPENAI_REASONING_EFFORT`).

## 1 · Chi phí theo vai

Đơn vị: trích claim — một bộ tài liệu; sinh cây — một cây; ba vai còn lại — **một lượt** sale nói (lời mở đầu của khách đã chia đều vào các lượt).

| Vai | Đơn vị | `gpt-4.1` | `gpt-4.1-mini` | `gpt-5.6-sol` | `gpt-5.6-terra` | `gpt-5.6-luna` |
|---|---|--:|--:|--:|--:|--:|
| Trích claim từ tài liệu | 1 bộ tài liệu | $0.0248 | $0.0036 | $0.0377 | $0.0369 | $0.0038 |
| Sinh cây kịch bản (kể cả tự sửa) | 1 cây | $0.168 | $0.0520 | $0.108 | $0.0969 | $0.0288 |
| Định tuyến chủ đề (route) | 1 lượt | $0.0012 | $0.0002 | $0.0014 | $0.0014 | $0.0001 |
| Chấm câu sale + nhận giọng điệu (tông) | 1 lượt | $0.0019 | $0.0003 | $0.0021 | $0.0023 | $0.0003 |
| Khách AI trả lời | 1 lượt | $0.0030 | $0.0006 | $0.0037 | $0.0039 | $0.0004 |
| **Cả một lượt luyện** (route + chấm + khách) | 1 lượt | **$0.0062** | **$0.0012** | **$0.0072** | **$0.0077** | **$0.0008** |

## 2 · Token trung bình mỗi lời gọi

`vào` gồm cả phần đọc từ cache; `ra` gồm cả token suy nghĩ (trong ngoặc). Thời gian là trung vị mỗi lời gọi.

| Vai | Model | Lời gọi | Vào | Từ cache | Ra (suy nghĩ) | Thời gian |
|---|---|--:|--:|--:|--:|--:|
| Trích claim từ tài liệu | `gpt-4.1` | 4 | 659 | 0 | 611 (0) | 3.3 s |
| Trích claim từ tài liệu | `gpt-4.1-mini` | 4 | 659 | 0 | 402 (0) | 4.4 s |
| Trích claim từ tài liệu | `gpt-5.6-sol` | 4 | 658 | 0 | 812 (168) | 9.6 s |
| Trích claim từ tài liệu | `gpt-5.6-terra` | 4 | 658 | 0 | 659 (98) | 6.9 s |
| Trích claim từ tài liệu | `gpt-5.6-luna` | 4 | 658 | 0 | 672 (118) | 5.6 s |
| Sinh cây kịch bản (kể cả tự sửa) | `gpt-4.1` | 2 | 7.912 | 0 | 8.542 (0) | 41.9 s |
| Sinh cây kịch bản (kể cả tự sửa) | `gpt-4.1-mini` | 3 | 10.401 | 981 | 8.420 (0) | 69.0 s |
| Sinh cây kịch bản (kể cả tự sửa) | `gpt-5.6-sol` | 1 | 3.357 | 0 | 9.928 (397) | 104.4 s |
| Sinh cây kịch bản (kể cả tự sửa) | `gpt-5.6-terra` | 1 | 3.285 | 0 | 7.392 (1.108) | 77.1 s |
| Sinh cây kịch bản (kể cả tự sửa) | `gpt-5.6-luna` | 3 | 8.654 | 1.539 | 6.491 (443) | 58.5 s |
| Định tuyến chủ đề (route) | `gpt-4.1` | 8 | 516 | 0 | 26 (0) | 1.0 s |
| Định tuyến chủ đề (route) | `gpt-4.1-mini` | 7 | 509 | 0 | 27 (0) | 0.9 s |
| Định tuyến chủ đề (route) | `gpt-5.6-sol` | 8 | 509 | 0 | 34 (0) | 1.6 s |
| Định tuyến chủ đề (route) | `gpt-5.6-terra` | 8 | 511 | 0 | 35 (0) | 1.6 s |
| Định tuyến chủ đề (route) | `gpt-5.6-luna` | 8 | 515 | 0 | 35 (0) | 1.3 s |
| Chấm câu sale + nhận giọng điệu (tông) | `gpt-4.1` | 8 | 596 | 0 | 93 (0) | 1.2 s |
| Chấm câu sale + nhận giọng điệu (tông) | `gpt-4.1-mini` | 7 | 594 | 0 | 51 (0) | 1.1 s |
| Chấm câu sale + nhận giọng điệu (tông) | `gpt-5.6-sol` | 8 | 588 | 0 | 91 (0) | 2.4 s |
| Chấm câu sale + nhận giọng điệu (tông) | `gpt-5.6-terra` | 8 | 591 | 0 | 97 (0) | 2.3 s |
| Chấm câu sale + nhận giọng điệu (tông) | `gpt-5.6-luna` | 8 | 597 | 0 | 112 (0) | 2.2 s |
| Khách AI trả lời | `gpt-4.1` | 8 | 1.223 | 0 | 75 (0) | 1.4 s |
| Khách AI trả lời | `gpt-4.1-mini` | 7 | 1.221 | 0 | 64 (0) | 1.4 s |
| Khách AI trả lời | `gpt-5.6-sol` | 8 | 1.213 | 0 | 74 (0) | 2.7 s |
| Khách AI trả lời | `gpt-5.6-terra` | 8 | 1.220 | 0 | 76 (0) | 2.3 s |
| Khách AI trả lời | `gpt-5.6-luna` | 8 | 1.224 | 0 | 79 (0) | 2.2 s |

## 3 · Tổng hợp theo model

| Model | Dựng 1 kịch bản (trích + sinh cây) | 1 lượt luyện | Phiên 10 lượt | Phiên 10 lượt (VND) | Chờ mỗi lượt* | Cây qua cổng đo | Điểm trung bình** |
|---|--:|--:|--:|--:|--:|---|--:|
| `gpt-4.1` | $0.193 | $0.0062 | $0.0622 | 1.617 đ | 2.6 s | ✅ ĐẠT CÓ ĐIỀU KIỆN — 3 cảnh báo cần lead xem (2 lần gọi) | 74 (8 lượt) |
| `gpt-4.1-mini` | $0.0556 | $0.0012 | $0.0116 | 301 đ | 2.5 s | ❌ CHƯA ĐẠT — 3 lỗi chặn, 9 cảnh báo (3 lần gọi) | 100 (7 lượt) |
| `gpt-5.6-sol` | $0.145 | $0.0072 | $0.0715 | 1.860 đ | 5.1 s | ✅ ĐẠT CÓ ĐIỀU KIỆN — 7 cảnh báo cần lead xem (1 lần gọi) | 76 (8 lượt) |
| `gpt-5.6-terra` | $0.134 | $0.0077 | $0.0768 | 1.998 đ | 4.6 s | ✅ ĐẠT CÓ ĐIỀU KIỆN — 1 cảnh báo cần lead xem (1 lần gọi) | 85 (8 lượt) |
| `gpt-5.6-luna` | $0.0326 | $0.0008 | $0.0079 | 206 đ | 4.4 s | ❌ CHƯA ĐẠT — 1 lỗi chặn, 3 cảnh báo (3 lần gọi) | 85 (8 lượt) |

\* trung vị của thời gian model trả lời, chưa gồm nhận giọng (ElevenLabs) và đọc giọng (TTS).
\*\* sale luôn đọc câu chuẩn của nút đang chờ. Khi khách hỏi dồn cùng một ý, sale lặp lại đúng câu cũ nên các lượt sau bị chấm thấp hơn. Mỗi model gặp một diễn biến phiên khác nhau (vai khách cũng đổi model), nên cột này chỉ cho thấy vai chấm hoạt động, **không dùng để so chất lượng model**.

## 4 · Cấu hình trộn model và dự toán theo tháng

Tính từ số đo từng vai ở mục 1 (không chạy lại). Dự toán tháng: **20 kịch bản** được dựng + **1.000 phiên luyện × 10 lượt**.

| Cấu hình | Dựng 1 kịch bản | Phiên 10 lượt | Chờ mỗi lượt | Tháng (USD) | Tháng (VND) |
|---|--:|--:|--:|--:|--:|
| **Mặc định mới**: `terra` trích + dựng · `gpt-4.1` chấm · `gpt-4.1-mini` khách + route | $0.134 | $0.0277 | 2.7 s | $30.40 | 790.526 đ |
| Tiết kiệm: `terra` trích + dựng · `gpt-4.1-mini` cả phiên | $0.134 | $0.0116 | 2.5 s | $14.24 | 370.329 đ |
| Rẻ nhất mà cây vẫn qua cổng: `terra` trích + dựng · `luna` cả phiên | $0.134 | $0.0079 | 4.4 s | $10.61 | 275.890 đ |
| `sol` trích + dựng · `luna` cả phiên | $0.145 | $0.0079 | 4.4 s | $10.84 | 281.931 đ |
| Mặc định cũ: `gpt-4.1` trích + dựng + chấm · `gpt-4.1-mini` khách + route | $0.193 | $0.0277 | 2.7 s | $31.59 | 821.390 đ |
| Toàn bộ `gpt-4.1` | $0.193 | $0.0622 | 2.6 s | $66.06 | 1.717.640 đ |
| Toàn bộ `gpt-5.6-terra` | $0.134 | $0.0768 | 4.6 s | $79.51 | 2.067.383 đ |
| Toàn bộ `gpt-5.6-luna` — cây KHÔNG qua cổng đo | $0.0326 | $0.0079 | 4.4 s | $8.59 | 223.242 đ |

## Lưu ý

- Tài liệu mẫu rất ngắn. Chi phí **trích claim tăng gần tuyến tính theo độ dài tài liệu** (mỗi 3.500 ký tự một lời gọi); **sinh cây tăng theo số claim**.
- Prompt vai trong phiên dài dần theo lịch sử hội thoại, nên lượt về cuối đắt hơn lượt đầu. Bảng lấy trung bình trên cả phiên.
- Cache của OpenAI chỉ áp dụng cho phần đầu prompt giống nhau từ 1.024 token trở lên. Dòng GPT-5.6 tính phí **ghi cache** cao hơn input thường; cột «Từ cache» cho biết phần được giảm giá.
- Chưa gồm: giọng đọc của khách (Gemini TTS khi dùng Chrome; Edge dùng giọng có sẵn, miễn phí) và nhận giọng (ElevenLabs, tính phí theo thời lượng audio).
