# Đánh giá tính năng soát tài liệu dự án khi lead nộp thiếu hoặc nộp sai

Ngày: 12/10/2026 · Phạm vi: màn **Tài liệu dự án** của lead (`/lead/tai-lieu`) và endpoint
`GET /api/v1/lead/documents/review/{dự án}?on=`.

Số liệu thô: [`coverage_cases.json`](coverage_cases.json) (12 trường hợp, sau khi sửa) và
[`coverage_cases_truoc_khi_sua.json`](coverage_cases_truoc_khi_sua.json).
Mã: `src/backend/services/document_insights.py`.
Mẫu tự thử: `E:\Vin_AI_THUC_CHIEN\mau-thu-tai-lieu-dealmind\` (ngoài repo).

## 1. Kết luận ngắn

- **Hệ thống không chặn.** Lead vẫn lưu được tài liệu, dựng kịch bản và giao bài khi dự án thiếu tài liệu. Tính năng chỉ **cảnh báo** để lead tự bổ sung.
- **Thiếu tài liệu bắt buộc là rủi ro thật**, không chỉ là thiếu thông tin hiển thị. Khi dự án thiếu bảng hàng, chính sách hay pháp lý:
  - fact-check trả `NOT_FOUND` cho câu sale nói về chủ đề đó;
  - phần chấm điểm chỉ trừ điểm khi kết luận là `INCORRECT` **có trích dẫn tài liệu**.

  Hệ quả: **sale nói sai giá, sai chính sách vẫn không bị trừ điểm** (mục 4).
- **Độ phủ giờ tính theo cả nội dung, không chỉ theo loại lead chọn.** Khi đo 12 trường hợp, tôi tìm ra hai lỗ hổng và đã sửa:
  - file không liên quan gán loại "Pháp lý" vẫn được tính là đã có pháp lý;
  - bảng hàng của dự án khác lưu nhầm vào vẫn được tính là đã có bảng hàng.

  Trước khi sửa, cả hai ca đều báo xanh "Đủ tài liệu bắt buộc".

## 2. Hệ thống coi thế nào là "đủ"

| Nhóm | Loại tài liệu | Vì sao |
|---|---|---|
| **Bắt buộc** | Bảng hàng · Chính sách bán hàng · Tiến độ pháp lý | Ba nhóm thông tin rủi ro nhất khi sale nói sai (PRD: F-08, F-18) |
| **Nên có** | Chính sách vay · Quy trình | Khách hỏi nhiều; thiếu thì sale dễ đoán mò |
| Không xét | Tham khảo · Khác | |

Một loại chỉ được tính là **"đã có" tại ngày đang chọn** khi có ít nhất một tài liệu thỏa cả bốn điều kiện:

1. Được gán đúng loại đó.
2. Không bị lỗi xử lý.
3. Còn hiệu lực tại ngày ở ô **"Ngày dùng tài liệu"**.
4. Nội dung đã soát cho thấy tài liệu **liên quan đến dự án và đúng loại**.

Tài liệu đang xử lý (chưa soát được nội dung) tạm được tính theo loại đã chọn.

## 3. Mười hai trường hợp và lead thấy gì

Ví dụ chạy trên dự án **Sunrise Residence**, ngày 12/10/2026, bằng chính các hàm của hệ thống. Bộ đủ gồm 5 file mẫu `01`–`05`. Câu trong ngoặc kép là chữ hiện trên màn hình.

| # | Tình huống (ví dụ) | Khung độ phủ báo | Cảnh báo kèm theo |
|---|---|---|---|
| A | Đủ 5 loại (`01`–`05`) | Xanh: "Đủ tài liệu bắt buộc: Bảng hàng, Chính sách bán hàng, Tiến độ pháp lý" | — |
| B | Thiếu pháp lý (chỉ có `01`, `02`, `04`, `05`) | Vàng: "Dự án còn thiếu tài liệu bắt buộc: Tiến độ pháp lý" | — |
| C | Chỉ có bảng hàng (`01`) | Vàng: thiếu "Chính sách bán hàng, Tiến độ pháp lý" | "Nên bổ sung: Chính sách vay, Quy trình" |
| D | Dự án mới, chưa nộp gì | Vàng: thiếu cả 3 loại bắt buộc | "Nên bổ sung: Chính sách vay, Quy trình" |
| E | Chính sách hết hạn 30/09, chưa nộp bản mới | Vàng: thiếu "Chính sách bán hàng" | "Chỉ còn bản hết hiệu lực tại ngày đã chọn: Chính sách bán hàng" |
| F | Chính sách mới hiệu lực từ 01/11 (chưa tới ngày) | Vàng: thiếu "Chính sách bán hàng" | "Chưa tới ngày hiệu lực: Chính sách bán hàng" |
| G | Pháp lý là PDF scan, lập chỉ mục lỗi | Vàng: thiếu "Tiến độ pháp lý" | Dòng tài liệu báo "Lỗi xử lý" kèm lý do, có nút "Thử lại xử lý" |
| H | Pháp lý vừa lưu, đang xử lý | Tạm tính là đã có (không báo thiếu) | Dòng tài liệu báo "Đang xử lý…". Nếu xử lý lỗi, chuyển sang trường hợp G |
| I | Pháp lý (`03`) lưu nhầm loại "Khác" | Vàng: thiếu "Tiến độ pháp lý" | "Có thể đã có «Tiến độ pháp lý» trong «…» nhưng đang gán loại khác — nhờ quản trị công ty sửa loại." Dòng tài liệu: "Nội dung giống «Tiến độ pháp lý» hơn loại đã chọn «Khác»" |
| J | File công thức bánh mì (`07`) gán loại "Pháp lý" | Vàng: thiếu "Tiến độ pháp lý" | "Chưa tính «Tiến độ pháp lý»: «…» đang gán loại này nhưng nội dung đáng ngờ". Dòng tài liệu (đỏ): "Có vẻ không liên quan đến dự án." |
| K | Bảng hàng **The Mira** (`06`) lưu vào Sunrise | Vàng: thiếu "Bảng hàng" | "Chưa tính «Bảng hàng»…". Dòng tài liệu: "Tài liệu nhắc tới dự án «The Mira» nhưng không nhắc «Sunrise Residence» — có thể đang chọn nhầm dự án." |
| L | Hai bản chính sách: bản cũ hết hạn 30/06, bản mới còn hiệu lực | Không báo thiếu (bản mới đủ) | — |

**Trước khi sửa:** ca **J** và **K** báo xanh "Đủ tài liệu bắt buộc". Ca **I** chỉ báo thiếu, không cho biết nội dung pháp lý thật ra đã có trong một tài liệu bị gán nhầm loại.

### Cảnh báo ngay lúc chọn file (trước khi lưu)

| File mẫu | Hệ thống báo |
|---|---|
| `01`–`05` | Đoán đúng loại, độ tin cậy cao, ô "Loại tài liệu" được chọn sẵn |
| `06_bang_hang_the_mira.md` (đang chọn dự án Sunrise) | Khung vàng: có thể chọn nhầm dự án |
| `07_cong_thuc_banh_mi.txt`, `08_bao_hiem_suc_khoe.txt` | Khung đỏ: "Tài liệu có vẻ không liên quan đến dự án" |
| `09_ghi_chu_ngan.txt` ("Gửi anh bảng giá nhé.") | Khung vàng: nội dung quá ngắn; không chọn sẵn loại |
| `10_thong_bao_su_kien.md` | "Chưa nhận ra loại tài liệu — hãy chọn loại phù hợp" |

Script `chay_thu_soat_tai_lieu.py` chạy qua backend thật cho kết quả **10/10 đúng dự kiến**.

## 4. Nếu lead vẫn để thiếu: hệ quả ở các khâu sau

Các điểm dưới đây kiểm chứng trong code, không phải suy đoán.

| Khâu | Khi dự án thiếu một loại tài liệu | Ví dụ |
|---|---|---|
| **Fact-check** (`services/fact_check.py`) | Không có tài liệu còn hiệu lực thì trả ngay `NOT_FOUND` ("No effective documents found…"). Có tài liệu khác nhưng không nói về chủ đề đó thì mô hình cũng phải trả `NOT_FOUND` ("Không coi việc thiếu bằng chứng là INCORRECT"). | Dự án thiếu bảng hàng. Sale nói "căn A-12 giá 2,9 tỷ" trong khi giá thật 3,42 tỷ → `NOT_FOUND`, không phải `INCORRECT`. |
| **Chấm điểm** (`services/scoring.py`) | Chỉ `INCORRECT` có trích dẫn mới giới hạn lượt đó tối đa 40 điểm, và kích hoạt luật trừ tổng "nói sai thông tin dự án" nếu khung đánh giá của công ty có luật này. `NOT_FOUND` không bị trừ. | Câu báo sai giá ở trên **không bị trừ điểm**, phiên vẫn có thể đạt. |
| **Phòng luyện, tờ phao của khách AI** (`services/cheat_sheet.py`) | Chỉ lấy dòng số liệu từ tài liệu đã sẵn sàng và còn hiệu lực vào ngày phiên. Thiếu tài liệu thì tờ phao thiếu số liệu đó; khách AI được dặn "Tờ phao không nhắc tới → KHÔNG được nói sale sai". | Thiếu chính sách: sale hứa "chiết khấu 15%", khách AI không có căn cứ để hỏi vặn. |
| **Xưởng kịch bản** | Chỉ dựng cây từ tài liệu lead chọn, đã sẵn sàng và còn hiệu lực. | Thiếu pháp lý thì kịch bản không có nhánh hỏi "khi nào có sổ hồng". |
| **Giao bài, chứng nhận** | Không bị chặn. Tiêu chí "đọc đủ tài liệu bắt buộc" dựa trên cờ *bắt buộc đọc* của từng tài liệu, không dựa trên loại. | Dự án thiếu pháp lý vẫn giao bài và cấp chứng nhận được. |

Vì vậy cảnh báo thiếu tài liệu bắt buộc nên được xem là **việc lead phải xử lý trước khi giao bài**, không chỉ là gợi ý.

## 5. Giới hạn còn lại

1. **Chỉ cảnh báo, không chặn.** Nếu muốn chặn giao bài khi thiếu tài liệu bắt buộc, cần thêm luật ở API giao bài. Việc này chưa làm.
2. **Lead chưa tự sửa được loại** của tài liệu đã lưu; chỉ quản trị công ty sửa được. Cảnh báo ca I vì thế hướng dẫn nhờ quản trị công ty.
3. **Phân loại bằng quy tắc từ khóa** tiếng Việt có dấu, không gọi model.
   - Đúng 12/12 tài liệu mẫu đã gán loại.
   - Tài liệu viết không dấu hoặc dùng thuật ngữ lạ có thể bị đoán "Khác", độ tin cậy thấp.
   - "Quy định tiến độ thanh toán" được xếp vào Chính sách bán hàng, trong khi dữ liệu demo gán "Khác".
4. **Soát nội dung tài liệu đã lưu cần lập chỉ mục xong**, tức cần `OPENAI_API_KEY` hợp lệ cho embedding. Khóa sai thì mọi tài liệu mới đều rơi vào trường hợp G.
5. **Ca H:** tài liệu đang xử lý tạm được tính là đã có. Nếu sau đó xử lý lỗi, cảnh báo thiếu mới hiện ra.
6. **Nhầm dự án chỉ phát hiện được khi tài liệu nhắc đúng tên dự án khác** của cùng công ty. Tên quá chung chung (ví dụ "Dự án một") bị bỏ qua để tránh báo nhầm.

## 6. Kiểm tra đã chạy

- 23 test lõi (`tests/test_document_insights.py`): 12 tài liệu mẫu, độ liên quan, nhầm dự án, độ phủ có và không kèm soát nội dung.
- 10 test API trên PostgreSQL thật (`tests/test_api/test_project_documents.py`, database `dealmind_test`): xem trước, soát dự án, phân quyền.
- 3 test giao diện (`src/frontend/tests/project-documents.test.mjs`).
- Ruff `src tests`, TypeScript typecheck và `next build` sạch.
- Script mẫu chạy qua backend thật: 10/10.
- Chưa thử bằng thao tác trên trình duyệt thật.
