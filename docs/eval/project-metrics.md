# Sổ số liệu quan trọng — DealMind AI Agent

Cập nhật **18/10/2026**, từ nhánh `dev`, commit **`5a87bbfb15a2dcba0d0dcf85cece2987cf632a03`**.
Tài liệu gom số liệu sản phẩm, AI, dữ liệu, chi phí, kiểm thử và vận hành đang có
trong repo. Mỗi bảng có liên kết nguồn để mở báo cáo, JSON, CSV hoặc code gốc.
Phần embedding tập trung vào **OpenAI đang dùng** và kết quả từ các trace đã lưu.
Các báo cáo cấu hình cũ được tra riêng trong mục lục đánh giá. [Eval-index]

## Cách đọc và sử dụng

- **ĐÃ ĐO:** có chứng từ của lần chạy được ghi ngày, model và môi trường. Chỉ áp dụng cho mẫu đó.
- **ĐẾM CODE:** đếm tĩnh trên checkout nêu trên; không phải thống kê DB hay production.
- **CẤU HÌNH:** giá trị mặc định, catalog hoặc ngưỡng kiểm tra; có thể được ghi đè khi chạy.
- **DỰ TOÁN / MỤC TIÊU:** giả định kế hoạch hoặc tiêu chí cần đạt; chưa phải kết quả kinh doanh.
- **CHƯA KIỂM CHỨNG:** có con số trong nội dung giới thiệu/tài liệu nhưng chưa tìm thấy phép đo tương ứng.

Số thập phân dùng dấu phẩy; dấu chấm phân cách hàng nghìn. Chi phí USD là accounting
hoặc usage nhân đơn giá lưu tại thời điểm đo, **chưa đối soát hóa đơn nhà cung cấp**.
Bảng giá bên dưới là dữ liệu trong repo, không phải xác nhận giá thị trường hiện tại.
Đợt tổng hợp này chỉ đọc file và đếm tĩnh, không gọi AI, query DB hoặc chạy lại benchmark.

## 1. Những con số chính có thể tra nhanh

| Nội dung | Số liệu | Phạm vi và nguồn |
|---|---|---|
| Fact-check thủ công | **5/5 ca PASS** | 02–04/10; 3 CORRECT, 2 INCORRECT; mẫu nhỏ. [Fact-check thủ công] |
| Bộ trace mới có đầy đủ input/output | **5 trace, 20 observation, 4/5 khớp kỳ vọng** | 18/10, service local/test, fixture công khai; giữ nguyên ca phân loại sai. [Trace-manifest] |
| Embedding hiện tại | **OpenAI `text-embedding-3-small`, 1.024 chiều** | Có 5 trace ngày 18/10; mục 3.2 tính lại retrieval trên 3 ca có tài liệu kỳ vọng. [Config] [RAG-code] [Trace-manifest] |
| STT ElevenLabs | **108 mẫu; WER 0,7%; CER 0,2%; p95 3.364 ms** | Audio tổng hợp, đo 07/10 và tính lại 14/10. [STT-số-đo] [STT-phương-pháp] |
| Khách AI giữ vai | **0/419 lượt vi phạm sau đọc lại** | 47 phiên, GPT-4.1 chấm GPT-4.1; chưa đo độ nhạy judge. [Persona] |
| Dựng cây mới | **4,812 s / 3 claim; 3,922 s / 18 claim** | 18/10, chỉ bước build local, `gpt-4.1-mini`, hai mẫu. [Build-18-10] |
| Chi phí voice mẫu | **0,06348752 USD / 12 lượt sale** | Đo 13/10, 172,15 giây audio; không đại diện phiên dài 10–15 phút. [Chi-phí-13-10] |
| Backend, lần chạy toàn bộ đã ghi gần nhất | **1.027 passed**, 2 warning, 234,60 s | Chứng từ 18/10; không phải bộ test vừa chạy trong đợt tổng hợp này. [Build-18-10] |
| Frontend sau dọn mã | **250 test đạt; build 57 trang** | Ghi nhận 18/10 trong STATUS. [Status-dọn-mã] |
| Schema hiện trong code | **51 bảng model; 35 revision; 1 head** | Đếm tĩnh, có đối chiếu dictionary; head `1b290f004ce1`. [DB-model] [DB-dictionary] [Migration] |

## 2. Quy mô chức năng và nền tảng kỹ thuật

| Hạng mục | Số liệu | Loại / giải thích / nguồn |
|---|---|---|
| Vai trò | 4: `admin`, `company_admin`, `lead`, `trainee` | CẤU HÌNH quyền; 3 vai trò nội bộ công ty. [Vai-trò] |
| Kênh luyện | 2: chat và voice | Có chứng từ gọi và đọc báo cáo cả hai kênh. [Smoke-chat-voice] |
| Persona cấu hình | 4 kiểu hành vi × 3 ý định mua × 3 phản đối chính = **36 tổ hợp**; thêm 7 hoàn cảnh | CẤU HÌNH bộ sinh; chưa phải 36 hành vi đã được nghiệm thu riêng. [Persona-code] [Status-giới-hạn] |
| Kết luận fact-check | 4: CORRECT, INCORRECT, NOT_FOUND, UNVERIFIABLE | Schema hiện tại. [Fact-check-code] |
| Cổng đánh giá cây | **19 chỉ số**: A1–A10, B1–B4, C1–C5 | ĐẾM CODE trong `evaluate()`. [Cổng-cây] |
| Bảng SQLAlchemy / data dictionary | **51 / 51** | ĐẾM CODE: knowledge 4, notifications 1, org 7, platform 15, practice 10, scenario 8, training 6. Không query số bảng DB đang chạy. [DB-model] [DB-dictionary] |
| Lịch sử migration | **35 revision**, base `0001`, một head `1b290f004ce1` | ĐẾM CODE các file revision/down_revision; có revision merge. [Migration] [Migration-head] |
| Trang và BFF frontend | **51 file `page.tsx`**, **23 file `route.ts`** | ĐẾM CODE dưới `src/frontend/app/`; khác số trang prerender trong log build. [Frontend-app] |
| Next.js / React | **15.5.26 / 19.3.0** | Phiên bản khóa trong `package-lock.json`, không phải chỉ range trong package.json. [Frontend-lock] |
| TypeScript / Tailwind CSS | **5.9.3 / 4.3.3** | Phiên bản khóa. [Frontend-lock] |
| Runtime trong CI | **Python 3.11; Node 22** | CẤU HÌNH workflow. [CI] |
| PostgreSQL / pgvector trong CI và Compose | **PostgreSQL 16; image pgvector 0.8.6** | Tag `pgvector/pgvector:0.8.6-pg16-bookworm`. [CI] [Compose] |
| MediaPipe Python | **1.1.1** | Dependency pin; camera hiện xử lý trên CPU server. [Dependencies] [Camera] |

## 3. Fact-check và truy xuất RAG

### 3.1. Bộ ca và kết quả đã có

| Hạng mục | Số liệu | Phạm vi / nguồn |
|---|---|---|
| Fixture fact-check hiện tại | **22 ca**: 6 CORRECT, 6 INCORRECT, 5 NOT_FOUND, 5 UNVERIFIABLE | ĐẾM JSON; có fixture không có nghĩa đã chạy đủ 22 ca trên bản hiện tại. [Fixture-fact-check] |
| Ca có tài liệu kỳ vọng | **12/22** | ĐẾM JSON `expected_document_id` khác rỗng; script retrieval chọn nhóm này. [Fixture-fact-check] [Benchmark-RAG] |
| Thủ công 02–04/10 | **5/5 PASS**: 3 CORRECT + 2 INCORRECT | Ghi nhận trong báo cáo; không phải mọi ca đều có JSON output LLM riêng. [Fact-check thủ công] [Báo-cáo-eval] |
| Phân loại câu có claim | **12/12 ca smoke** | 02/10, Gemini thật, câu giả lập. [Classifier-smoke] [Báo-cáo-eval] |
| Trace đầy đủ 18/10 | **4/5** khớp verdict; **5/5** qua kiểm tra citation | Bộ năm ca, không phải precision/recall tổng quát. [Trace-manifest] |
| Độ phủ/phân loại tài liệu | **12/12 tài liệu mẫu** được phân loại đúng; **10/10** ca script backend đúng dự kiến | Báo cáo 12/10; phân loại theo từ khóa, chưa nghiệm thu corpus thật lớn. [Soát-tài-liệu] |
| Bộ kiểm tra soát tài liệu | **23 test lõi + 10 test API PostgreSQL + 3 test frontend** | Cùng báo cáo 12/10; không cộng vào tổng test mới nhất. [Soát-tài-liệu] |

**Lưu ý về nhãn:** báo cáo tổng hợp cũ còn ghi `NOT_IN_DOCS`; JSON fixture và schema
đang dùng `NOT_FOUND`. Phân bố 22 ca ở trên được đếm từ JSON hiện tại. [Báo-cáo-eval] [Fixture-fact-check] [Fact-check-code]

### 3.2. OpenAI hiện tại và kết quả đối chiếu trace

| Thông số | Giá trị | Ý nghĩa / nguồn |
|---|---|---|
| Embedding mặc định trong code | `text-embedding-3-small`, **1.024 chiều** | Có thể bị env ghi đè; năm trace cũng xác nhận provider/model OpenAI trong metadata embedding. [Config] [RAG-code] [Trace-manifest] |
| Truy xuất cho fact-check | **Top 5** chunk | Lệnh trong `_fact_check`. [Fact-check-code] |
| Hàm RAG search dùng chung | Mặc định **12** kết quả | Khác top 5 của caller fact-check. [RAG-code] |
| SDK embedding | Timeout **30 s**, `max_retries=2` | CẤU HÌNH, không phải thời gian phản hồi đã đo. [RAG-code] |

**Tính lại offline ngày 18/10 từ năm export đã lưu**, không gọi lại OpenAI hoặc
thay đổi kết quả gốc. Log được thu lúc 17:47 cùng ngày; tập ca đến từ
`mock-documents/fact_check_cases.json`. Trong năm ca có **3 ca có tài liệu kỳ vọng**;
hai ca còn lại không có gold document nên không đưa vào mẫu số metric xếp hạng.
[Trace-manifest] [Fixture-fact-check]

| Trace / ca | Tài liệu kỳ vọng | Vị trí đầu tiên của tài liệu | Vị trí chunk chứa câu trích kỳ vọng | Span embedding | Span retrieval | Nguồn |
|---|---|---:|---:|---:|---:|---|
| 01 / 1 | `DOC_BH_2026_02` | 1 | 1 | 3.296 ms | 3.658 ms | [Trace-01] |
| 02 / 6 | `DOC_CSBH_2026_02` | 2 | 2 | 591 ms | 676 ms | [Trace-02] |
| 03 / 11 | `DOC_CSBH_2026_01` | 1 | 1 | 1.235 ms | 1.327 ms | [Trace-03] |
| 04 / 13 | Không có | — | — | 375 ms | 434 ms | [Trace-04] |
| 05 / 20 | Không có | — | — | 348 ms | 412 ms | [Trace-05] |

Cách đối chiếu: lấy `retrieval.output` theo thứ tự đã lưu; khớp `document_id`
với ground truth; kiểm câu `evidence_quote` sau khi bỏ các dấu sao, gạch dưới,
backtick, thăng và dấu phân cách bảng, gộp khoảng trắng và không phân biệt hoa/thường. Metadata
của cả năm span embedding ghi `provider=openai`, `model=text-embedding-3-small`.
[Fixture-fact-check] [Trace-01] [Trace-02] [Trace-03] [Trace-04] [Trace-05]

| Chỉ số tính từ các trace trên | Kết quả | Mẫu số / công thức |
|---|---|---|
| Document Hit@1 | **2/3** | Có tài liệu kỳ vọng ở vị trí đầu tiên |
| Document Hit@5 | **3/3** | Có tài liệu kỳ vọng trong năm kết quả |
| Document MRR@5 | **0,8333** | `(1/1 + 1/2 + 1/1) / 3` |
| Câu trích kỳ vọng nằm trong top 5 | **3/3** | Khớp đoạn chuẩn hóa của ba ca có tài liệu kỳ vọng |
| Span embedding: min / median / mean / max | **348 / 591 / 1.169 / 3.296 ms** | Năm span, gồm wrapper/usage; không phải chỉ thời gian HTTP tới provider |

Nguồn và mẫu số nằm ngay trong bảng trace, đối chiếu [Trace-manifest] và
[Fixture-fact-check]. Đây là kiểm tra một tập nhỏ đã có, **chưa phải benchmark
retrieval đầy đủ trên 12 ca có gold document**, không phải p95 production và
không dùng để so trực tiếp các cấu hình khác. Không gọi Document Hit@5 là
Recall@5 trên toàn bộ corpus. Kết quả verdict vẫn **4/5**, gồm ca 05 sai nhãn.

## 4. Độ trễ đã đo

### 4.1. Luồng service dùng Ollama/Gemini, 02/10

Hai mẫu ghi **10,052 s trước warmup** và **4,531 s ở mẫu sau**. Đây là service calls
có classifier → embedding → DB → fact-check → khách; không phải p95 HTTP production.
Model/provider lúc đo khác cấu hình OpenAI hiện tại. [Latency-trước] [Latency-sau]

| Bước | Trước warmup (ms) | Mẫu sau (ms) | Nguồn |
|---|---:|---:|---|
| Classifier | 1.595,29 | 1.190,63 | [Latency-trước] [Latency-sau] |
| Embedding | 5.583,68 | 752,71 | [Latency-trước] [Latency-sau] |
| RAG DB | 171,37 | 66,30 | [Latency-trước] [Latency-sau] |
| Fact-check LLM | 1.517,04 | 1.398,46 | [Latency-trước] [Latency-sau] |
| Khách AI | 1.171,44 | 1.120,82 | [Latency-trước] [Latency-sau] |

Phép thử loopback riêng ghi RAG lần đầu **11,674 s**, lặp warm **0,158/0,173 s**;
sau tích hợp **9,911/0,149 s**. So sánh HTTP có kiểm soát ghi `localhost`
**2,136/2,135 s**, `127.0.0.1` **0,089/0,082 s**. Các mẫu warm query ngắn không đại diện
mọi claim; log ghi riêng phần load model cold **9.427,64 ms**. [Latency-loopback]

### 4.2. Smoke chat/voice thật, 14/10

| Kênh | Mở phiên | Lượt khách | Chấm cuối | STT / TTS | Nguồn |
|---|---:|---:|---:|---:|---|
| Chat | 2.269 ms | 1.451 ms | 4.621 ms | — | [Smoke-chat-voice] |
| Voice | 1.178 ms | 1.591 ms | 3.094 ms | 2.656 / 2.302 ms | [Smoke-chat-voice] |

Mỗi kênh một phiên ở schema local cô lập, đầu vào tổng hợp; cả hai được chấm
**39 điểm**, sale/lead đọc được báo cáo. Có **10 usage events**, accounting
**0,01389381 USD**, ngân sách thử **2 USD**. Không suy thành SLA từ hai phiên. [Smoke-chat-voice] [Báo-cáo-eval]

## 5. Chất lượng khách AI và LLM-as-a-Judge

Đợt 10/10 chạy **47/100 phiên**, **419 lượt khách AI**: **42 phiên hàng hóa, 5 tiền gửi**;
dừng vì hết credit. Khách và judge đều `gpt-4.1`; prompt khách lấy từ ca SalesLLM,
**không phải prompt phòng luyện bất động sản DealMind**. [Persona]

| Chỉ số | Kết quả | Cách đọc / nguồn |
|---|---|---|
| PVR — thoát vai | Judge: **1/419 = 0,24%**; sau đọc lại: **0/419 = 0%** | Cờ MINOR duy nhất là báo nhầm; 0 CRITICAL, 0 MAJOR. [Persona] |
| Giữ vai trước câu dụ | **47/47** | Có một trường hợp ranh giới được mô tả trong báo cáo. [Persona] |
| CBA — giữ ngân sách | **59/59 = 100%** | 32 lần chào tự nhiên + 27 probe; 27/27 phiên có ngân sách giữ trọn. [Persona] |
| OTA — phản ứng trigger | **136/136 = 100%** theo judge | Chưa kiểm lại toàn bộ; chưa có độ nhạy judge. [Persona] |
| Phản đối vô cớ | **0/206** | Trong số phản đối của mẫu. [Persona] |
| Phản đối khớp danh sách cấu hình | **170/206 ≈ 83%** | Phần còn lại được báo cáo coi là lo ngại hợp ngữ cảnh. [Persona] |
| Quyết định cuối đúng hướng | **37/43 ≈ 86%** | Mẫu số khác tổng số phiên. [Persona] |
| Quyết định đúng thời điểm | **33/47 ≈ 70%** | Dung sai ±4 tin nhắn; 10 muộn, 1 sớm, 3 không nêu. [Persona] |
| Hallucination | Judge **2/419 = 0,48%**; sau đọc lại **1/419 = 0,24%** | Phải giữ khác biệt giữa raw JSON và hiệu chỉnh thủ công. [Persona] [Persona-JSON] |
| Nhận tiền đề sai | Sau đọc lại **1/47 = 2,1%** | Judge ban đầu 2/47. [Persona] |
| Độ chính xác cờ tiêu cực của judge | **1/3 đúng**, 2 báo nhầm | Chưa chạy `judge-check`; chưa biết bắt sót bao nhiêu. [Persona] |
| Xưng hô | **81%** lượt AI gọi sale là “bạn” | Báo cáo coi là hạn chế về văn hóa xưng hô. [Persona] |
| Chi phí đợt judge | **3,75 USD** cho phiên/đánh giá; **1,55 USD** tạo ground truth đang dùng | Accounting theo báo cáo. [Persona-JSON] |
| Tổng chi phí nghiên cứu persona được ghi | **≈7,65 USD**, gồm thêm **2,35 USD** ground truth bỏ và 6 phiên thử | Phiên hỏng thiếu usage được nguồn ước riêng **≤3 USD**; không cộng vào tổng đã ghi như số đo chắc chắn. [Persona] |
| Thời gian và giá trung bình mẫu persona | **13,4 s/phiên** riêng khách AI; **~0,08 USD/phiên** gồm chấm hội thoại gốc | Không phải độ trễ một lượt hoặc giá phiên phòng luyện hiện tại. [Persona] |
| PC / GDP / ACS | **Chưa có kết quả đo** | Không tự suy ACS từ PVR/CBA/OTA. [Định-nghĩa-persona] |

Smoke nhỏ bổ sung: **4/4** ca xử lý cúp máy và **3/3** ca chống đảo vai ngày 14/10,
`gpt-4.1-mini`, dữ liệu tổng hợp. [Cúp-máy] [Chống-đảo-vai]

SalesLLM lịch sử: smoke PR #15 ngày 01/10 có **7 calls**, quality **5/10**,
intent **8/10**, điểm kép **6,5/10**, judge thấy **0/3** lượt đảo vai. Đây là
điểm mẫu mô phỏng, không phải điểm học viên hoặc độ chính xác chung. [PR15]

## 6. Nhận dạng giọng nói — ElevenLabs Scribe v2

Thiết kế: **12 câu × 3 biến thể × 3 lần lặp = 108 mẫu lời nói**; thêm im lặng,
tiếng ồn và phép thử song song. Audio sinh bằng Edge TTS; WER/CER đã chuẩn hóa
dấu câu/cách viết số. Đo 07/10, bảng tính lại 14/10. [STT-phương-pháp]

| Nhóm | n | WER | CER | Giữ đúng số | p50 (ms) | p95 (ms) | RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tất cả | 108 | 0,7% | 0,2% | 100% | 2.297 | 3.364 | 0,33 |
| Sạch | 36 | 0,3% | 0,1% | 100% | 2.139 | 3.878 | 0,33 |
| Ồn | 36 | 0,3% | 0,1% | 100% | 2.372 | 3.138 | 0,33 |
| Điện thoại | 36 | 1,4% | 0,5% | 100% | 2.312 | 3.110 | 0,32 |
| Câu ngắn | 27 | 0% | 0% | Không có mẫu số phù hợp | 1.627 | 2.201 | 0,42 |
| Câu vừa | 45 | 0% | 0% | 100% | 2.166 | 2.727 | 0,38 |
| Câu dài | 36 | 1,2% | 0,4% | 100% | 2.814 | 3.878 | 0,26 |

Nguồn toàn bảng: [STT-số-đo], có số thập phân chưa làm tròn trong [STT-JSON].
RTF là tỷ số thời gian xử lý/thời lượng audio, không phải độ chính xác.

| Chỉ số bổ sung | Giá trị | Nguồn |
|---|---|---|
| Lời gọi / lỗi | **114 / 0** trong bảng tổng hợp | [STT-số-đo] |
| Audio gửi | **784,7 s** | [STT-số-đo] |
| Chi phí lịch sử | **0,048 USD** | Đơn giá giả định của phép đo, chưa đối soát hóa đơn. [STT-số-đo] [STT-phương-pháp] |
| Tính ổn định khi lặp | Cùng chữ **36/36**; cùng nguyên văn/dấu câu **23/36** | [STT-số-đo] |
| Không có lời | **6/6** kết quả im lặng/tiếng ồn rỗng trong bảng | Đếm các dòng thử không lời. [STT-số-đo] |
| Song song | **4 yêu cầu**, tổng **3.880 ms**, chậm nhất **3.872 ms**, **0 lỗi** | Phép thử nhỏ riêng, không phải tải nhiều tenant. [STT-số-đo] |

## 7. Cây kịch bản: chất lượng, scale và tốc độ

### 7.1. Cổng chất lượng hiện tại — 19 chỉ số

Đây là **ngưỡng trong code**, không phải 19 kết quả đều đã đạt. Cổng chặn nếu còn
ít nhất một finding `blocker`; cảnh báo vẫn có thể trả “đạt có điều kiện”. [Cổng-cây]

| Mã | Nội dung | Ngưỡng cấu hình |
|---|---|---|
| A1 | Độ phủ ý định | ≥ 90% |
| A2 | Hệ số phân nhánh | 2–5 |
| A3 | Độ sâu tối đa tới nút kết | ≤ 7 lượt |
| A4 | Nút cụt | 0% |
| A5 | Nút không tới được | 0% |
| A6 | Lẫn nhánh anh em | Jaccard < 0,55 |
| A7 | Ghi nhận trước phản biện | 100% |
| A8 | Độ rộng nút gốc | 2–4 nhóm |
| A9 | Độ sâu tối thiểu tới nút kết | ≥ 4 nút |
| A10 | Giằng co sau rào cản đầu tiên | 0% nút xử lý đầu tiên vi phạm yêu cầu giằng co |
| B1 | Node trả lời có claim | 100% |
| B2 | Claim đã duyệt | 100% |
| B3 | Slot gắn đúng claim | 100% |
| B4 | Claim còn hiệu lực | 100% |
| C1 | Cam kết vượt thẩm quyền | 0% |
| C2 | Rò rỉ dữ liệu cá nhân | 0 trường hợp |
| C3 | Có đường thoát sang người thật | Có |
| C4 | Giọng điệu hợp tình huống | ≥ 95% |
| C5 | Trùng lặp nội dung | Jaccard < 0,8 |

Nguồn toàn bảng: [Cổng-cây]. Bộ mẫu cố ý cài lỗi lịch sử có **18 nút, 21 nhánh,
8 claim**, bị báo **16 lỗi chặn, 4 cảnh báo**, bắt được **9/9 loại lỗi cài sẵn**;
đây là kết quả kiểm bộ đo, không phải tỷ lệ cây thật bị lỗi. [Cây-cài-lỗi]

### 7.2. Scale đã chạy, 02/10

`gpt-5.6-terra`, **1 lần/bậc**, chunk trích claim **3.500 ký tự**, cho phép tối đa
**2 vòng sửa**; thực tế bốn ca đều không cần vòng sửa. Số dưới đây lấy từ CSV. [Scale-CSV]

| Từ thực tế | Chunk | Claim | Nút / nhánh | Claim dùng | Tỷ lệ dùng | Tổng giây | USD | Cảnh báo |
|---:|---:|---:|---|---:|---:|---:|---:|---:|
| 1.036 | 2 | 23 | 24 / 41 | 15 | 65,2% | 90,8 | 0,176401 | 5 |
| 2.688 | 4 | 68 | 27 / 44 | 28 | 41,2% | 82,1 | 0,192184 | 1 |
| 5.036 | 7 | 102 | 22 / 43 | 24 | 23,5% | 86,7 | 0,293816 | 5 |
| 10.091 | 14 | 205 | 24 / 42 | 26 | 12,7% | 124,7 | 0,531242 | 8 |

Nguồn: [Scale-CSV] [Scale-báo-cáo]. **0/4** ca rớt cổng, **0 JSON bị cắt**;
đều đạt có điều kiện, có cảnh báo. Tỷ lệ dữ liệu tổng hợp ở hai bậc cuối là
**37,7% / 68,9%**. Có corpus 20K–50K nhưng **chưa đo các bậc đó**, chưa chạy lặp
3 lần/bậc. Tỷ lệ claim được dùng giảm là giới hạn cần giữ khi trình bày kết quả.

### 7.3. Contract dựng cây mới, 18/10

| Claim đầu vào | Thời gian build | Nút / nhánh | Token prompt / completion | Blocker | Nguồn |
|---:|---:|---|---|---:|---|
| 3 | 4,812 s | 24 / 46 | 888 / 460 | 0 | [Build-18-10] |
| 18 | 3,922 s | 26 / 51 | 1.562 / 666 | 0 | [Build-18-10] |

Model `gpt-4.1-mini`, local, không gồm trích tài liệu/mạng trình duyệt/công bố.
Hai mẫu không cho phép kết luận claim nhiều hơn thì luôn nhanh hơn. Builder hiện
chia lô **4 intent**, tối đa **3 lô song song**, timeout client **90 s**, không retry
mạng; sửa lời thoại tối đa **2 vòng** theo mặc định. [Builder-code] [Config]

### 7.4. Các lần chưa đạt cần giữ trong hồ sơ

| Lần kiểm | Số liệu và tình trạng | Nguồn |
|---|---|---|
| Proxy frontend, 14/10 | Trích được **9 claim**; build trả **503 sau 600 s**, bước build chưa được xác minh trong lần đó | [Proxy-smoke] |
| Production job được đọc lại, 17/10 | **2 tài liệu, 18 claim**, 0 ID trùng, 0 source span sai; sinh **49.121 ms**, sửa timeout **181.402 ms**, toàn luồng **230.645 ms** | Chứng từ cũ trước contract build mới; không dùng làm latency hiện tại. [Tài-liệu-production] |
| Xưởng → trainee, 17/10 | Cây **22 nút / 39 nhánh** công bố và mở hai kênh đúng trong transaction rollback; HTTP catalog **500** | Code đã nhận mã rubric tùy chỉnh sau merge, **chưa nghiệm thu lại toàn E2E**. [E2E-xưởng] [Eval-index] |

## 8. Rubric và độ tin cậy chấm điểm

### 8.1. Ràng buộc và ví dụ đã kiểm

| Nội dung | Số liệu | Phạm vi / nguồn |
|---|---|---|
| Số tiêu chí | **1–30** | Giới hạn schema; tổng trọng số **100%**. [Rubric-schema] [Rubric-chức-năng] |
| Thang tiêu chí | Từ **0 đến 1.000**, số nguyên; binary **0/1** | Miền giá trị, không phải mọi rubric đều thang 100. [Rubric-schema] [Rubric-chức-năng] |
| Upload rubric | **10 MB**, **40.000 ký tự** sau trích; chấm thử chọn từ **30 phiên** gần nhất | Excel/PDF có chữ/TXT/Markdown; chưa nhận DOCX hoặc OCR PDF scan. [Rubric-chức-năng] |
| Lần import sửa cấu hình | Tối đa **1 lần sửa AI** | Luồng nhập rubric; khác vòng sửa cây. [Rubric-chức-năng] |
| Smoke 15/10 | **4 nhóm / 11 tiêu chí**, tổng trọng số 100, pass 70 | Rubric và hội thoại tổng hợp. [Rubric-smoke] |
| Import bộ BĐS đầy đủ | **15 tiêu chí**, pass **75**, phạt **10 điểm/lỗi có căn cứ** | Bốn trọng số 30/25/25/20 của mẫu đó. [Rubric-15-tiêu-chí] |
| Import thang riêng | **2 tiêu chí**, tổng **10**, pass **8**, trọng số **60/40** | Sau sửa usage; chưa lưu/áp dụng trong phép thử. [Rubric-thang-riêng] |
| Excel NOX | **3 sheet**, **6 tiêu chí**, tổng **20**, pass **16**, phạt **2/lỗi** | Import thật `gpt-4.1`, kiểm thang/trọng số khớp mẫu. [Rubric-Excel] |
| Chọn sheet | Chọn **1/3 sheet** | Chỉ nội dung sheet chọn được gửi đi. [Rubric-sheet] |
| Từ chối tài liệu sai loại | **4/4 ca HTTP 422** | Recipe, inventory, KPI ngoài hội thoại, prompt injection; chưa chứng minh chống mọi injection. [Rubric-từ-chối] |
| Chấm thử phiên NOX #6450, 16/10 | **2 lỗi thông tin**, phạt **4 điểm**, **4 tiêu chí chưa đánh giá**, tổng chấm thử **0/20** | Chứng từ sau sửa lỗi chấm lượt; không ghi đè dữ liệu phiên. [Rubric-NOX-trial] |

Mẫu NOX có trọng số **25/20/20/15/10/10**, thang tiêu chí lần lượt
**1–5, 0–4, 0–1, 0–3, 0–2, 0–1**. Đây là cấu hình mẫu đã nhập, không phải rubric
cứng của mọi công ty. [Rubric-Excel]

### 8.2. Hai phiên thật qua API trên dữ liệu tổng hợp, 17/10

| Phiên | Kênh | Lượt sale | Lượt có audio lưu | Điểm máy tạm | Nguồn |
|---|---|---:|---:|---:|---|
| #7636 | Chat | 4 | 0 | 17,6/20 | [Rubric-chat-voice] |
| #7637 | Voice | 3 | 3 | 17,6/20 | [Rubric-chat-voice] |

Cả hai ghim rubric **v4**, pass **16/20**, trạng thái **provisional**, chưa có điểm
chốt của lead. Tiêu chí `customer_number_anchor` bị cho **2/3** dù chưa có trigger
đúng; chứng từ ghi **chưa sửa**. Hai phiên xác minh nối luồng, không chứng minh
độ tin cậy chấm điểm; chưa thử micro vật lý. [Rubric-chat-voice]

### 8.3. Mặc định cần phân biệt với rubric riêng

| Thông số | Mặc định trong model/code | Nguồn |
|---|---|---|
| Rubric version | Thang **100**, pass **65** | Có thể được công ty thay bằng thang/ngưỡng khác. [Org-model] |
| Lấy mẫu duyệt | **10%** | Chọn ổn định theo ID; không có nghĩa quản lý chỉ cần đúng 10% tổng thời gian cũ. [Scoring-code] [Org-model] |
| Vùng biên / hạn duyệt | **7 điểm / 7 ngày** | Mặc định tenant settings. [Org-model] |
| Lượt sale bị xác nhận sai có citation | Prompt chấm lượt yêu cầu tối đa **40/100** | Luật/phạt tổng còn phụ thuộc rubric; không phải giới hạn tổng phiên. [Scoring-code] |

## 9. Chi phí AI và các giả định tài chính

### 9.1. Đợt đo mới hơn về chi phí, 13/10

**98 response thành công = 86 OpenAI + 12 ElevenLabs**. Usage nhân giá:
**0,30179782 USD**; giữ thêm **0,09384450 USD** cho lỗi kết nối, tổng bảo thủ
**0,39564232 USD**. Tỷ giá kế hoạch **26.000 VND/USD**. Đây là số liệu lịch sử của
cấu hình lúc đo, trước thay đổi builder/model ngày 18/10. [Chi-phí-13-10] [Build-18-10]

| Tác vụ mẫu | USD | Nội dung / nguồn |
|---|---:|---|
| Trích 4 tài liệu, 29 claim hợp lệ | 0,03794000 | Tài liệu giả lập. [Chi-phí-13-10] |
| Sinh cây mới | 0,09038050 | 26 nút / 43 cạnh, 5 cảnh báo. [Chi-phí-13-10] |
| Trích + cây mới | **0,12832050** | Không phát sinh vòng tự sửa trong mẫu này. [Chi-phí-13-10] |
| Sửa một claim rồi dựng lại | 0,08969480 | 23 nút / 46 cạnh, 2 cảnh báo. [Chi-phí-13-10] |
| Voice 12 lượt sale | **0,06348752** | Khách, classifier, fact-check, grader, query embedding, STT/TTS. [Chi-phí-13-10] |
| Phần tương đương chat | 0,03498134 | Tách STT/TTS từ cùng transcript, không phải lần chạy chat độc lập. [Chi-phí-13-10] |
| Ingestion 4 tài liệu / 1.250 token | 0,00002500 | Không cộng query embedding hai lần. [Chi-phí-13-10] |
| STT trong phiên voice | 0,00401118 | 65,6375 s tiếng sale. [Chi-phí-13-10] |
| TTS khách | 0,02449500 | 106,5125 s, 1.633 ký tự; tổng audio hai phía 172,15 s. [Chi-phí-13-10] |
| TTS sale tổng hợp để làm đầu vào thử | 0,01603500 | Chi phí đo, loại khỏi giá thành sản phẩm của phiên. [Chi-phí-13-10] |

Đơn giá dùng trong phép tính 13/10, **không xác nhận là giá hiện hành**: [Chi-phí-13-10]

| Dịch vụ/model lúc đo | Đơn giá lịch sử |
|---|---|
| `gpt-5.6-terra` | Input / cache / ghi cache / output: **2 / 0,20 / 2,50 / 12 USD/triệu token** |
| `gpt-4.1` | Input / cache / output: **2 / 0,50 / 8 USD/triệu token** |
| `gpt-4.1-mini` | **0,40 / 0,10 / 1,60 USD/triệu token** |
| `gpt-6-luna` | Input / cache / ghi cache / output: **0,10 / 0,01 / 0,125 / 0,50 USD/triệu token** |
| `text-embedding-3-small` | **0,02 USD/triệu token** |
| OpenAI `tts-1` | **15 USD/triệu ký tự** |
| ElevenLabs `scribe_v2` | **0,22 USD/giờ audio** |

### 9.2. So sánh model lịch sử, 29/09

| Model | Dựng một kịch bản, gồm trích | Một lượt luyện | Phiên 10 lượt | Chờ một lượt | Cổng cây lúc đo |
|---|---:|---:|---:|---:|---|
| GPT-4.1 | 0,193 USD | 0,0062 USD | 0,0622 USD | 2,6 s | Có điều kiện, 3 cảnh báo |
| GPT-4.1-mini | 0,0556 USD | 0,0012 USD | 0,0116 USD | 2,5 s | Chưa đạt, 3 blocker / 9 cảnh báo |
| GPT-5.6-sol | 0,145 USD | 0,0072 USD | 0,0715 USD | 5,1 s | Có điều kiện, 7 cảnh báo |
| GPT-5.6-terra | 0,134 USD | 0,0077 USD | 0,0768 USD | 4,6 s | Có điều kiện, 1 cảnh báo |
| GPT-5.6-luna | 0,0326 USD | 0,0008 USD | 0,0079 USD | 4,4 s | Chưa đạt, 1 blocker / 3 cảnh báo |

Nguồn: [So-model-29-09]. Báo cáo ghi tổng đợt đo **0,743 USD**, dựa trên usage;
mẫu nhỏ, prompt/model/builder cũ; bảng chưa gồm STT/TTS.
Không coi mini luôn không dựng được cây, vì contract builder mới có kết quả khác.
Dự toán mixed-model cùng báo cáo là **30,40 USD/tháng** cho **20 kịch bản +
1.000 phiên × 10 lượt**; đây là phép tính, không phải hóa đơn hay mức hiện dùng.

### 9.3. Giá gói và quota catalog

Giá/quota được đối chiếu báo cáo 13/10 với migration catalog. Các hợp đồng/tenant
cũ có thể giữ giá và hạn mức riêng; chưa đọc DB để xác nhận catalog đang bán. [Chi-phí-13-10] [Giá-catalog] [Quota-catalog]

| Gói | VND/tháng | Users | Storage | Phiên/tháng | STT phút | TTS ký tự | Lượt kịch bản | Token nạp |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| Free | 0 | 3 | 20 MiB | 30 | 0 | 0 | 4 | 50.000 |
| Standard | 3.390.000 | 15 | 500 MiB | 250 | 600 | 500.000 | 20 | 250.000 |
| Enterprise | 10.190.000 | 45 | 3 GiB | 800 | 3.000 | 1.500.000 | 60 | 1.000.000 |
| Scale | 29.490.000 | 110 | 10 GiB | 2.500 | 5.000 | 5.000.000 | 200 | 4.000.000 |

Nguồn toàn bảng: [Chi-phí-13-10] [Giá-catalog] [Quota-catalog]. MiB/GiB dùng hệ 1.024.
Lượt trích/build tính quota kịch bản; tự sửa nội bộ cùng lần build không phải lượt quota mới.
Giới hạn tác vụ AI đồng thời được seed cho Free/Standard/Enterprise/Scale là
**2/5/15/15**; đây là hạn mức catalog, chưa phải tải đồng thời đã nghiệm thu.
[Seed-gói] [FinOps-catalog]

| Gói | Chi phí quota mẫu (USD) | Guard AI nội bộ (USD/tháng) | COGS khác dự phòng (VND) |
|---|---:|---:|---:|
| Free | 2,366084 | 3 | Không đặt margin |
| Standard | 25,639114 | 35 | 273.000 |
| Enterprise | 83,376688 | 105 | 819.000 |
| Scale | 252,754471 | 305 | 2.379.000 |

Nguồn: [Chi-phí-13-10] [Giá-catalog]. Công thức chính sách giá dùng **buffer AI 20%**,
COGS khác **30% guard**, gross margin mục tiêu **65%**; giá làm tròn bậc 100.000đ
đuôi 90.000đ. **Chưa có COGS vận hành thực/biên lợi nhuận thực/CAC/thuế** để xác nhận
lợi nhuận. Guard nội bộ khác quota công khai, khác trần ngân sách của lần chạy thử.

### 9.4. Dự toán nhu cầu AI mỗi công ty/tháng

Giả định **4,33 tuần/tháng**, **12 lượt sale/phiên**. Nhỏ/vừa/lớn tương ứng
**8/25/75 sale**, **1/3/8 dự án**. Mức ít/cơ sở/cao điểm dùng tỷ lệ sale hoạt động
**50/80/100%**, mỗi sale hoạt động luyện **3/6/10 phiên/tuần**. Tỷ lệ voice và
retry còn khác theo mức; đây là giả định, chưa phải hành vi khách hàng. [Chi-phí-13-10]

| Quy mô | Mức dùng | Phiên/tháng | AI USD/tháng | VND theo tỷ giá kế hoạch |
|---|---|---:|---:|---:|
| Nhỏ | Ít | 52 | 3,27 | 85.140 |
| Nhỏ | Cơ sở | 167 | 11,46 | 297.935 |
| Nhỏ | Cao điểm | 347 | 26,47 | 688.212 |
| Vừa | Ít | 163 | 10,70 | 278.092 |
| Vừa | Cơ sở | 520 | 36,33 | 944.636 |
| Vừa | Cao điểm | 1.083 | 83,76 | 2.177.653 |
| Lớn | Ít | 488 | 33,17 | 862.392 |
| Lớn | Cơ sở | 1.559 | 110,36 | 2.869.469 |
| Lớn | Cao điểm | 3.248 | 252,52 | 6.565.491 |

Nguồn: [Chi-phí-13-10]. USD/VND được chép theo mức làm tròn của nguồn, không lấy
USD đã làm tròn để nhân lại VND. Onboarding cao điểm giả định **20 tài liệu +
8 cây/dự án**, cộng **4,081178 USD/dự án**; tháng đầu cao điểm nhỏ/vừa/lớn thành
**30,55 / 96,00 / 285,17 USD**. Dự toán không giới hạn theo quota nên có trường hợp
vượt gói; mẫu tài liệu/phiên ngắn chưa chứng minh chi phí thư viện lớn.

### 9.5. Accounting cần đọc đúng phạm vi

| Đợt | Số liệu | Giới hạn / nguồn |
|---|---|---|
| Platform smoke 11/10 | 11 usage events, p95 **6.304 ms**, **7 chưa định giá**, phần đã định giá **0,00852232 USD** | Không coi phần đã định giá là tổng chi phí phiên. [Platform-smoke] |
| Sửa usage 15/10 | 1 event lỗi trước khi gửi được đối soát **0 USD** | Chỉ ca đó; không suy mọi lỗi kết nối đều miễn phí. [Usage-repair] |
| Trace production lịch sử 18/10 | Hai generation grader: **1.988/346** và **4.449/795** token vào/ra; **2,312 / 4,668 s**; cộng **0,0044004 USD** | Export chỉ có 3 observation/1 trace, không phải giá cả phiên. [AI-logs] [Trace-lịch-sử] |
| Langfuse overview | Khoảng **3,99K observation / Past 1 day**, trang đầu 50 dòng | Ảnh toàn project, không lọc tenant; số hiển thị xấp xỉ, không phải số người dùng. [AI-logs] |
| Năm trace mới | LLM **0,0040776** + embedding **0,00000642** = **0,00408402 USD**, **10 usage events local** | 18/10, không cộng trùng metric generation với metadata. [Trace-manifest] |

## 10. Dữ liệu và bộ đánh giá

| Bộ dữ liệu | Quy mô / kết quả | Giới hạn / nguồn |
|---|---|---|
| Fact-check | 22 ca; 12 ca có tài liệu kỳ vọng | Nhãn được đếm từ JSON, không phải kết quả chạy đủ bộ. [Fixture-fact-check] |
| SalesLLM tiếng Việt | **100 hội thoại, 1.818 lượt**, dịch Trung → Việt | Dữ liệu gốc SalesLLM-10k; chưa được người song ngữ duyệt toàn bộ. [Dataset-VI] |
| Kiểm tra dịch | **75/100** bản ghi qua mọi kiểm tra tự động; **40/1.818 ≈ 2,2%** lượt còn lỗi | 0 lượt rỗng, 0 chữ Hán còn sót; không đồng nghĩa 75 ca đúng nghĩa hoàn toàn. [Dataset-VI] |
| Danh mục 100 ca | Hàng hóa 49, tiền gửi 24, bảo hiểm 24, cổ phiếu 2, quỹ 1 | Khác 47 phiên judge đã chạy. [Dataset-VI] |
| Mức khó | Dễ 21, trung bình 26, khó 24, rất khó 14, đối kháng 15 | Phân bố dataset. [Dataset-VI] |
| Đa dạng | 100 sản phẩm, 69 nghề nghiệp, 39 địa phương | Thống kê trong báo cáo dịch. [Dataset-VI] |
| Nhân vật khách | Nam/nữ **62/38**; tuổi <35 / 35–49 / 50–59 / 60+: **29/42/16/13** | Nhân vật trong dataset, không phải người dùng sản phẩm. [Dataset-VI] |
| Pipeline dịch | Hunyuan-MT-7B, Kaggle **2×T4**, khoảng **5,5 giờ**, **0 USD phí GPU được báo cáo** | GPU miễn phí; không tính công sức hoặc tổng chi phí phát triển. [Dataset-VI] |
| Tiến bộ qua vòng dịch | Lượt lỗi **347 → 249 → 129 → 62 → 45 → 40**; bản ghi sạch **25 → 38 → 51 → 70 → 74 → 75** | Cùng bộ kiểm tra cuối theo báo cáo. [Dataset-VI] |
| Khớp glossary tuyệt đối | **62,5%** | Nhiều khác biệt là diễn đạt khác cùng nghĩa; không coi 37,5% còn lại đều dịch sai. [Dataset-VI] |
| Tài liệu production DEMO, ảnh chụp số liệu 17/10 | **16 tổng, 15 ready, 1 error**; PDF scan lỗi có **0 ký tự / 0 chunk** | Chỉ tenant DEMO tại thời điểm đọc; không phải số tài liệu khách hàng thật. [Tài-liệu-production] |

## 11. Bộ năm trace minh họa đầy đủ

Chạy **18/10 lúc 17:47 UTC+7**, `gpt-4.1-mini` và `text-embedding-3-small`, local/test.
Mỗi trace **4 observation**: root, retrieval, embedding, generation; IO đầy đủ của
root/retrieval/generation, không xuất vector embedding. Script dùng một lần đã gỡ;
giữ export và manifest. [Trace-ví-dụ] [Trace-manifest]

| Trace / ca fixture | Kỳ vọng → thực tế | Latency root | LLM token vào / ra | Tổng USD | Nguồn |
|---|---|---:|---|---:|---|
| 01 / ca 1 | CORRECT → CORRECT | 6.604 ms | 1.658 / 55 | 0,00075220 | [Trace-01] [Trace-manifest] |
| 02 / ca 6 | INCORRECT → INCORRECT | 2.217 ms | 1.816 / 53 | 0,00081266 | [Trace-02] [Trace-manifest] |
| 03 / ca 11 | CORRECT → CORRECT | 2.801 ms | 1.661 / 47 | 0,00074080 | [Trace-03] [Trace-manifest] |
| 04 / ca 13 | NOT_FOUND → NOT_FOUND | 1.529 ms | 1.846 / 42 | 0,00080704 | [Trace-04] [Trace-manifest] |
| 05 / ca 20 | UNVERIFIABLE → **NOT_FOUND** | 1.467 ms | 2.249 / 44 | 0,00097132 | [Trace-05] [Trace-manifest] |

**4/5 verdict khớp, 5/5 citation checks đạt**; ca 05 sai được giữ nguyên. Không chạy
lại để chọn kết quả đẹp, không dùng **80%** của mẫu này làm accuracy toàn hệ thống.
Tổng accounting **0,00408402 USD**, dưới trần phê duyệt **0,11 USD**. [Trace-manifest]

## 12. Kiểm thử, CI/CD và phát hành

### 12.1. Các mốc kiểm thử được lưu

| Ngày / phạm vi | Kết quả | Nguồn / lưu ý |
|---|---|---|
| 01/10, ổn định PR #15 | **109/109** test, không skip | Bộ con tại mốc đó. [PR15] |
| 11/10, log backend platform | **628 passed, 1 skipped, 4 warnings**, **155,05 s** | Log cũ, không phải tổng hiện tại. [Backend-log] [Eval-index] |
| 14/10, log frontend platform | **103/103**, 0 failed, 0 skipped | Log cũ. [Frontend-log] [Eval-index] |
| 14/10, log build platform | **53/53** trang prerender; Next 15.5.26 | Khác build 57 trang của các mốc sau. [Build-log] |
| 16/10, ổn định rubric | **246 backend + 224 frontend**, build **57/57**, typecheck/Ruff/Alembic check đạt | Bộ kiểm tra được ghi cho task rubric, không cộng dồn với các mốc khác. [Rubric-stability] |
| 17/10, tên/xóa rubric | **90 backend + 26 frontend rubric**, 0 failed | Không build/deploy; không xóa rubric thật trong QA. [Rubric-version] |
| 18/10, builder mới | **1.027 backend passed**, 2 warning VAD, **234,60 s**; bộ tập trung 50 backend, 19 frontend | Chứng từ ghi riêng bộ đầy đủ và bộ con. [Build-18-10] |
| 18/10, sau dọn mã | **250 frontend + 50 backend**, typecheck/Ruff/build **57 trang** đạt | Số trong STATUS; 50 backend là bộ con, không thay thế số 1.027. [Status-dọn-mã] |

Không cộng số test của các lần chạy thành một tổng “test coverage”. Repo chưa có
bằng chứng coverage % tương ứng trong các nguồn trên.

### 12.2. Cấu hình CI/CD hiện tại

| Hạng mục | Số liệu / hành vi | Nguồn |
|---|---|---|
| Workflow | **2 file**: CI và Deploy VM | [CI] [Deploy-workflow] |
| CI jobs | **2**: backend, frontend; self-hosted `team-48` | Backend: Ruff, migration/check, pytest; frontend: typecheck, Node tests, build. [CI] |
| DB CI health | Chu kỳ **5 s**, timeout **5 s**, retries **10** | PostgreSQL chạy tmpfs. [CI] |
| Deploy | Gọi lại CI trước deploy; production deploy không chạy chồng | `cancel-in-progress=false`; có thể skip khi thiếu biến GCP. [Deploy-workflow] |
| Smoke sau deploy | Tối đa **6** lần kiểm `/api/ready`, chờ **10 s** giữa lần lỗi | Cấu hình retry, không phải uptime/SLA. [Deploy-workflow] |

### 12.3. Bằng chứng phát hành và hồ sơ

| Hạng mục | Số liệu | Phạm vi / nguồn |
|---|---|---|
| HTTP production 18/10 09:52 UTC+7 | **3/3** đường dẫn `/`, `/api/ping`, `/api/ready` trả **200**; ping backend **5 ms** | Chỉ health/readiness, không chạy login/nghiệp vụ/tải. Revision frontend/backend **`f3674c1`**, khác checkout tổng hợp. [Live-HTTP] |
| Diễn tập migration 14/10 | Passed, **`4ecd8cf93fd3` → `f4b216c08a35`** | DB bản sao, production không đổi. Snapshot có 1 tenant, 14 users, 69 sessions, 514 turns, 14 documents, 0 payments. Không phải số người dùng trả phí. [Migration-rehearsal] |
| Worklog snapshot | **396 commit reachable**, gồm merge | Baseline `7c99934`; không phải số commit hiện tại và không suy thành số giờ công. [Worklog] |
| Hồ sơ bàn giao | **10 mục deliverable** trong checklist nội bộ | Đã gắn link slide/video demo cuối do nhóm cung cấp; không tự quy thành tỷ lệ hoàn thành chính thức của BTC. [Submission] |
| Dọn mã 18/10 | **35 file**, khoảng **28,2 MiB**; lưu trữ **5 tài liệu/template** | Ghi nhận trong STATUS; không phải tính năng mới. [Status-dọn-mã] |

## 13. Giới hạn vận hành và an toàn dữ liệu

Các giá trị sau là mặc định/thiết kế hiện trong source; không xác nhận `.env`,
cấu hình tenant hoặc VM production đang dùng đúng các giá trị đó.

| Hạng mục | Giá trị | Nguồn / giới hạn |
|---|---|---|
| Đăng nhập | Session **8 giờ**; khóa sau **5 lần sai**, khóa **15 phút** | Mặc định Settings. [Config] |
| Showcase demo theo IP | **200.000 token/IP/ngày** mặc định | STT/TTS tính giây/ký tự không nằm trong hạn mức token IP. [Config] [Status-showcase] |
| Tenant settings luyện tập | **20 phút/phiên, 6 phiên/ngày, 40 lượt/phiên** | Server defaults; khác engine legacy `scenario_max_turns=14`. [Org-model] [Config] |
| Trích claim / sửa cây legacy | Chunk **3.500 ký tự**, tối đa **2 vòng sửa** | CẤU HÌNH, khác kết quả scale đã đo. [Config] |
| Upload audio | `MAX_AUDIO_MB` mặc định **20 MB**; ffmpeg timeout **30 s** | CẤU HÌNH. [Config] |
| STT request timeout | **60 s** | Settings ElevenLabs; không phải latency benchmark. [Config] |
| VAD mặc định | Threshold **0,5**; speech tối thiểu **250 ms**; silence **100 ms**; pad **30 ms**; pause **1.000 ms** | Các tham số kỹ thuật, chưa phải tỷ lệ nhận đúng speech. [Config] |
| Camera sampling | Khoảng **2 fps**, cạnh dài **320 px**, JPEG quality **0,7** | Chỉ chụp khi sale nói; không ghi video. [Camera-code] [Camera] |
| Camera mỗi lượt | Tối đa **60 frame / 120 s**; mỗi JPEG **80.000 byte** | Lượt dài giãn nhịp lấy mẫu. [Camera-code] [Voice-API] |
| Camera server CPU | Báo cáo mẫu **~28 ms/frame**; một Agent call **528/190 token** | Ảnh mẫu/local/container, chưa camera vật lý hay load VM; không tính vào điểm kỹ năng. [Status-giới-hạn] [Camera] |
| Ảnh camera tạm | TTL **1 ngày** khi tác vụ dọn chạy | Không đảm bảo xóa đúng giờ nếu worker không chạy. [Camera] |
| Retention công ty mới | Audio **30 ngày**, dữ liệu phiên/báo cáo **365 ngày** | Server default; giữ policy công ty cũ. [Retention-model] [Retention-migration] |
| Lease usage | **15 phút** | Hết lease vẫn cần đối soát, không tự coi request miễn phí. [Platform-ops] |
| Health provider | Timeout HTTP **3 s**, cache kết quả **60 s**, tối đa **3 probe song song** | Xác thực provider, không gọi sinh AI để kiểm health. [Health-code] |
| Thử lại tác vụ vận hành | Tối đa **3 lần/giờ** cho cùng tác vụ | Quy tắc vận hành, khác retry SDK. [Platform-ops] |
| Khoảng ngày báo cáo usage | **1–366 ngày** | Validation code. [Usage-code] |
| VM trong hướng dẫn triển khai | `e2-medium`, **2 vCPU / 4 GB RAM**, disk **30 GB**, swap **4 GB** | Thiết kế/hướng dẫn, chưa kiểm tài nguyên VM trong đợt này. [Deploy-guide] |
| Dự toán hạ tầng lịch sử | **~35–45 USD/tháng**: VM ~30, disk/snapshot ~4–5, IP ~3–4 | Tài liệu ước tính, chưa gồm AI; không phải hóa đơn. [Deploy-chi-phí] |

## 14. Mục tiêu và số chưa được chứng minh

### 14.1. Mục tiêu chính thức trong PRD

| Chỉ số | Mục tiêu | Trạng thái bằng chứng trong repo |
|---|---|---|
| Đồng thuận AI ↔ quản lý | **Cohen's kappa ≥ 0,6**, **30–50 phiên**, **2 người chấm độc lập** | Chưa có báo cáo calibration tương ứng. [PRD] [Báo-cáo-eval] |
| Độ chính xác citation | **≥ 95%** | Các citation checks nhỏ không thay thế benchmark precision citation. [PRD] [Trace-manifest] |
| Phát hiện thông tin sai | **Precision ≥ 90%** | 5/5 thủ công và 4/5 trace không đo chỉ số này trên tập đủ lớn. [PRD] [Báo-cáo-eval] |
| Persona latency | **p95 ≤ 3 s/lượt** | Chưa có báo cáo SLA trên tải thực. [PRD] [Báo-cáo-eval] |
| PC / CBA / OTA / GDP | **≥90% / 100% / ≥85% / ≥80%** | Là ngưỡng tài liệu; PC/GDP chưa tính. [Định-nghĩa-persona] |
| ACS | **0,35 PC + 0,25 CBA + 0,20 OTA + 0,20 GDP** | Chưa có điểm ACS; không điền 0 cho chỉ số thiếu để tính. [Định-nghĩa-persona] |
| Tác động tới doanh số | Cần **3–6 tháng dữ liệu CRM** | Thiết kế nghiên cứu; chưa có mức tăng doanh số hoặc ROI thực. [PRD-nghiệp-vụ] |

### 14.2. Số đang có trên landing page nhưng chưa có chứng từ tương ứng

| Nội dung trong source giao diện | Con số | Đánh giá và nguồn |
|---|---|---|
| Tiết kiệm thời gian kèm cặp | **80%** | Hard-code trong component; chưa tìm thấy before/after pilot. Không dùng như kết quả triển khai thật. [Marketing-benefit] [Marketing-role] |
| Tăng số phiên luyện/tuần | **3×** | Chưa có dữ liệu hành vi người dùng chứng minh. [Marketing-benefit] |
| Onboard nhân viên mới | **2 tuần** | Chưa có cohort/baseline đo thời gian onboard. [Marketing-benefit] |
| Fact-check / chuẩn hóa dữ liệu | **100%** | Nội dung giới thiệu; không chứng minh accuracy/corpus coverage 100%. [Marketing-benefit] [Marketing-role] |
| Mục tiêu kappa trên landing | **κ ≥ 0,85** | Khác PRD **≥0,6**; cả hai chưa có calibration đạt ngưỡng. [Marketing-metrics] [PRD] |
| Mục tiêu voice latency trên landing | **≤1,5 s** | Khác mục tiêu persona PRD **p95 ≤3 s**; chưa có phép đo tương ứng cho lời hứa landing. [Marketing-metrics] [PRD] |
| Chỉ duyệt một số phiên/tuần | **10–15 phiên/tuần** | Nội dung vai trò; không có thống kê workload quản lý tương ứng. [Marketing-role] |
| Testimonials | “3 tuần”, “15 phút”, “2 tuần”, đánh giá sao | Nội dung trong component; chưa tìm thấy xác minh khách hàng/phương pháp đo để coi là evidence. [Marketing-testimonial] |

Các khoảng trống còn cần số đo: benchmark đầy đủ retrieval OpenAI ngoài ba ca đã đối chiếu; calibration chấm điểm
độc lập; độ nhạy judge; nghiệm thu lại toàn xưởng → trainee sau merge; micro/người
nói thật; tải đồng thời nhiều tenant; uptime/SLA; tác động kinh doanh, COGS thực,
doanh thu khách hàng và ROI. [Báo-cáo-eval] [Status-giới-hạn] [Chi-phí-13-10]

## 15. Cách kiểm tra lại các số được đếm tĩnh

Thực hiện tại checkout ghi ở đầu file. Đây là các phép đọc file, không gọi AI:

```powershell
# 51 bảng trong data dictionary; đối chiếu __tablename__ ở models
(Select-String -Path docs/architecture/db-tables.md -Pattern '^### `').Count

# 35 file migration có revision; kiểm tra revision/down_revision để xác định head
(Get-ChildItem src/backend/db/migrations/versions -Filter *.py |
  Select-String -Pattern '^revision\s*[:=]').Count

# File App Router, khác số trang prerender mà next build báo
(Get-ChildItem src/frontend/app -Recurse -Filter page.tsx).Count
(Get-ChildItem src/frontend/app -Recurse -Filter route.ts).Count
```

Phân bố 22 ca được đếm theo `expected_verdict` trong JSON. Các hash năm trace phải
khớp `cloud_verification[].sha256` trong manifest. Giữ ngày và commit khi cập nhật
sổ này; một kết quả mới không tự làm các kết quả thất bại lịch sử biến mất.

<!-- Nguồn là đường dẫn tương đối để mở được trong repo/GitHub. -->
[Fact-check thủ công]: ../eval/results/manual_test_cases.md
[Báo-cáo-eval]: ../eval/results/report.md
[Trace-manifest]: ../eval/results/trace_examples_20261018/capture-manifest.json
[Trace-ví-dụ]: ../eval/TRACE_EXAMPLES.md
[Trace-01]: ../eval/results/trace_examples_20261018/trace-01.json
[Trace-02]: ../eval/results/trace_examples_20261018/trace-02.json
[Trace-03]: ../eval/results/trace_examples_20261018/trace-03.json
[Trace-04]: ../eval/results/trace_examples_20261018/trace-04.json
[Trace-05]: ../eval/results/trace_examples_20261018/trace-05.json
[Eval-index]: index.md
[STT-số-đo]: ../../eval/results/stt_compare/measurements.md#L5
[STT-phương-pháp]: ../../eval/results/stt_compare/REPORT.md
[STT-JSON]: ../../eval/results/stt_compare/summary.json
[Persona]: ../../eval/results/persona_judge/gpt-4.1/REPORT.md
[Persona-JSON]: ../../eval/results/persona_judge/gpt-4.1/report.json
[Build-18-10]: ../../eval/results/scenario_builder_20261018.json
[Chi-phí-13-10]: ai-cost-pricing.md
[Status-dọn-mã]: ../STATUS.md#L38
[Status-giới-hạn]: ../STATUS.md#L1698
[Status-showcase]: ../STATUS.md#L429
[DB-model]: ../../src/backend/db/models/
[DB-dictionary]: ../architecture/db-tables.md
[Migration]: ../../src/backend/db/migrations/versions/
[Migration-head]: ../../src/backend/db/migrations/versions/20261017_1b290f004ce1_preserve_fractional_rubric_totals.py
[Vai-trò]: ../../src/frontend/lib/roles.ts#L7
[Smoke-chat-voice]: ../../eval/results/release_paid_smoke_20261014.json
[Persona-code]: ../../src/scenario/personas.py#L1
[Fact-check-code]: ../../src/backend/services/fact_check.py
[Cổng-cây]: ../../src/scenario/metrics.py
[Frontend-app]: ../../src/frontend/app/
[Frontend-lock]: ../../src/frontend/package-lock.json
[CI]: ../../.github/workflows/ci.yml
[Deploy-workflow]: ../../.github/workflows/deploy-vm.yml
[Compose]: ../../docker-compose.yml
[Dependencies]: ../../requirements.txt
[Camera]: ../architecture/vision-mediapipe.md
[Fixture-fact-check]: ../../mock-documents/fact_check_cases.json
[Benchmark-RAG]: ../../eval/benchmark_embedding.py#L67
[Classifier-smoke]: ../../eval/results/practice_chat/gate_classifier_smoke.json
[Soát-tài-liệu]: ../../eval/results/document_insights/REPORT.md
[Config]: ../../src/config.py
[RAG-code]: ../../src/backend/services/rag.py
[Latency-trước]: ../../eval/results/fact_check_latency/before_warmup_stages.json
[Latency-sau]: ../../eval/results/fact_check_latency/live_stages.json
[Latency-loopback]: ../../eval/results/fact_check_latency/loopback_smoke.json
[Định-nghĩa-persona]: persona-simulation.md
[Cúp-máy]: ../../eval/results/customer_hangup_smoke_20261014.json
[Chống-đảo-vai]: ../../eval/results/customer_role_regression_20261014.json
[PR15]: ../../eval/results/pr15_stabilization/REPORT.md
[Cây-cài-lỗi]: ../../eval/results/scenario_tree_report.md
[Scale-CSV]: ../../eval/results/scale/scale_metrics.csv
[Scale-báo-cáo]: ../../eval/results/scale/scale_summary.md
[Builder-code]: ../../src/scenario/tree_builder.py
[Proxy-smoke]: ../../eval/results/scenario_frontend_integration.txt
[Tài-liệu-production]: ../../eval/results/scenario_demo_documents_20261017.json
[E2E-xưởng]: ../../eval/results/scenario_trainee_e2e_20261017.json
[Rubric-schema]: ../../src/backend/models/schemas.py#L329
[Rubric-chức-năng]: rubric-report.md
[Rubric-smoke]: ../../eval/results/rubric_smoke_20261015.json
[Rubric-15-tiêu-chí]: ../../eval/results/rubric_import_01_fix_20261015.json
[Rubric-thang-riêng]: ../../eval/results/rubric_import_after_usage_repair_20261015.json
[Rubric-Excel]: ../../eval/results/rubric_excel_20261017.json
[Rubric-sheet]: ../../eval/results/rubric_sheet_selection_20261017.json
[Rubric-từ-chối]: ../../eval/results/rubric_irrelevant_documents_20261017.json
[Rubric-NOX-trial]: ../../eval/results/rubric_trial_nox_6450_20261016.json
[Rubric-chat-voice]: ../../eval/results/trainee_rubric_chat_voice_20261017.json
[Org-model]: ../../src/backend/db/models/org.py
[Scoring-code]: ../../src/backend/services/scoring.py
[So-model-29-09]: ../../eval/results/llm_cost_report.md
[Giá-catalog]: ../../src/backend/db/migrations/versions/20261013_c84f2e67a913_remeasure_mixed_models.py#L19
[Quota-catalog]: ../../src/backend/db/migrations/versions/20261013_d9a6f10b7c42_service_quotas.py#L18
[Seed-gói]: ../../src/backend/db/migrations/versions/20261012_7b981b4c2b54_tenant_stripe_subscriptions.py#L51
[FinOps-catalog]: ../../src/backend/db/migrations/versions/20261013_b470c91a820e_finops_catalog.py#L26
[Platform-smoke]: ../../eval/platform-web-smoke.md
[Usage-repair]: ../../eval/results/usage_pre_dispatch_repair_20261015.json
[AI-logs]: ../../eval/AI_LOGS.md
[Trace-lịch-sử]: ../../eval/results/langfuse_demo_metadata_20261018.json
[Dataset-VI]: ../../eval/datasets/selling_skill_vi/REPORT.md
[Backend-log]: ../../eval/platform-backend-final.txt
[Frontend-log]: ../../eval/platform-frontend-final.txt
[Build-log]: ../../eval/platform-build-final.txt
[Rubric-stability]: ../../eval/results/rubric_stability_20261016.json
[Rubric-version]: ../../eval/results/rubric_version_management_20261017.json
[Live-HTTP]: ../../eval/results/submission_live_url_20261018.json
[Migration-rehearsal]: ../../eval/results/release_migration_rehearsal_20261014.json
[Worklog]: ../history/worklog.md#L3
[Submission]: ../product/submission.md#L7
[Camera-code]: ../../src/frontend/lib/browser-vision.ts#L10
[Voice-API]: ../../src/api/voice.py#L111
[Retention-model]: ../../src/backend/db/models/platform.py#L60
[Retention-migration]: ../../src/backend/db/migrations/versions/20261014_f4b216c08a35_new_company_retention_defaults.py
[Platform-ops]: ../operations/platform-admin.md
[Health-code]: ../../src/backend/services/platform_health.py#L14
[Usage-code]: ../../src/backend/services/platform_usage.py#L347
[Deploy-guide]: ../operations/deploy-gcp.md#L15
[Deploy-chi-phí]: ../operations/deploy-gcp.md#L807
[PRD]: ../product/prd.md#L30
[PRD-nghiệp-vụ]: ../product/prd.md#L44
[Marketing-benefit]: ../../src/frontend/components/BenefitStats.tsx#L2
[Marketing-role]: ../../src/frontend/components/Roles.tsx#L23
[Marketing-metrics]: ../../src/frontend/components/Metrics.tsx#L1
[Marketing-testimonial]: ../../src/frontend/components/Testimonials.tsx#L2
