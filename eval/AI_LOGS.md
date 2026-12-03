# AI Logs — DealMind

Cập nhật **18/10/2026**. Bằng chứng gồm [năm trace mẫu đầy đủ](TRACE_EXAMPLES.md),
bản xuất metadata lịch sử và các log gọi AI đã lưu trong repo.
Không cần quyền vào tài khoản cloud để đọc các file đính kèm.

## Ảnh màn hình Langfuse thật

Chụp trực tiếp trên Langfuse Cloud ngày **18/10/2026**, project `dealmind`.
Không chỉnh sửa nội dung ảnh; chỉ chọn các cột kỹ thuật và thu gọn sidebar trước
khi chụp để không hiển thị email tài khoản hoặc metadata không cần thiết.

**Tổng quan toàn project, không lọc tenant:** giao diện chọn `Past 1 day`, hiển thị
khoảng **3,99K observation**, trang 1, 50 dòng/trang. Ảnh chỉ là phần bảng đang
hiển thị trong 24 giờ gần nhất, không phải bản xuất toàn bộ lịch sử hay bằng chứng
mọi tenant đều có hoạt động trong khoảng này.

![Danh sách log Langfuse toàn project trong 24 giờ](screenshots/langfuse-overview-20261018.jpg)

**Trace chi tiết:** `7cc6fe83b211f40022291bf1b27bcee4`, tenant DEMO. Ảnh cho thấy
cây evaluation/fact-check/retrieval/scoring và bước grader dùng `gpt-4.1-mini`:
4.449 token vào, 795 token ra, chi phí ghi 0,0030516 USD, độ trễ khoảng 4,67 s.
Trace này cũng là nguồn của bản xuất JSON ở mục 2, giúp đối chiếu ảnh và dữ liệu.
Ảnh chi tiết được chụp bổ sung trong đợt hoàn thiện hồ sơ, đưa con trỏ ra ngoài
vùng chụp; không sửa nội dung hoặc dựng lại dữ liệu trace.

![Cây trace và thông số grader thực tế](screenshots/langfuse-trace-detail-20261018.jpg)

Ảnh tổng quan có phạm vi rộng hơn JSON mẫu DEMO. Hai ảnh ở trên là thao tác đọc
log đã có. Bộ năm trace mới dưới đây có gọi AI thật và được ghi riêng phạm vi.

## 1. Năm trace có input/output đầy đủ

[Bảng ví dụ, kết quả và liên kết cloud](TRACE_EXAMPLES.md) chứa năm trace độc lập,
20 observation, chụp ngày 18/10 lúc 17:47 UTC+7. Mỗi trace có input, retrieval
với chunk nguồn, lời gọi LLM và output; đã xuất lại từ API Langfuse sau khi chạy.

![Trace mới có input/output](screenshots/langfuse-trace-input-output-20261018.jpg)

Dùng dữ liệu mẫu công khai của repo, chạy service fact-check local với
`gpt-4.1-mini`/`text-embedding-3-small`, môi trường `test`. Có ghi usage local
và log mới trên Langfuse theo phê duyệt trần 0,11 USD; accounting ghi 0,00408402 USD.
4/5 ca khớp ground truth; một nhận định chủ quan trả NOT_FOUND thay vì UNVERIFIABLE,
được giữ nguyên trong bằng chứng. Chưa phải nghiệm thu HTTP/chat/voice hay benchmark
người dùng thật. Tracing mặc định của ứng dụng tiếp tục chỉ ghi metadata.

## 2. Bản xuất metadata lịch sử từ Langfuse Cloud

[langfuse_demo_metadata_20261018.json](results/langfuse_demo_metadata_20261018.json)
được đọc từ API observations v2 của Langfuse Cloud EU lúc **09:52 UTC+7 ngày
18/10/2026**, lọc `application=dealmind`, `tenant_id=DEMO`, giới hạn 3 observation.
Đây là metadata của các lời gọi có sẵn; thao tác xuất không phát sinh lời gọi AI mới.

Ba observation thuộc **cùng một trace** `7cc6fe83b211f40022291bf1b27bcee4`:

| Observation | Vai trò | Model | Token vào / ra | Thời gian từ start/end | Chi phí ghi trong trace (USD) |
|---|---|---|---|---|---|
| `57a7240c187ea584` | Span `scoring`, cha của hai bước grader | — | — | 7,046 s | Không có giá riêng |
| `fd029d89f417013c` | Generation `grader` | gpt-4.1-mini | 1.988 / 346 | 2,312 s | 0,0013488 |
| `875ab748c3b3af4e` | Generation `grader` | gpt-4.1-mini | 4.449 / 795 | 4,668 s | 0,0030516 |

Các bước bắt đầu khoảng 09:27 UTC+7 ngày 18/10; metadata ghi môi trường
`production`, tenant `DEMO`, privacy `metadata_only_v1`. `level=DEFAULT` và có
`endTime` cho cả ba bước. Tổng chi phí ghi ở **hai generation** là 0,0044004 USD;
không cộng thêm span cha, không coi đây là giá của toàn bộ trace/phiên hay hóa đơn.

Bản xuất không có prompt, phản hồi, credential, thông tin người dùng hoặc nội dung
tài liệu. Đây là **JSON export**, không phải ảnh dashboard và không phải toàn bộ
cây trace. Cách theo dõi trong ứng dụng: tài khoản platform owner/support mở
`/admin/ai-tracing`, lọc công ty DEMO và ngày 18/10/2026, tìm trace ID bên trên.
Người có quyền có thể mở tiếp console Langfuse bằng liên kết trong giao diện.

## 3. Log AI và chứng từ thực thi đã có

| Ngày | Bằng chứng | Có thể đối chiếu |
|---|---|---|
| 01/10 | [7 lời gọi benchmark Gemini](results/pr15_stabilization/benchmark_calls.json), [manifest](results/pr15_stabilization/manifest.json), [báo cáo](results/pr15_stabilization/REPORT.md) | Model, token, `finish_reason`, fingerprint code/cây; có cả log lần đầu bị cắt token. |
| 02/10 | [Fact-check từng bước](results/fact_check_latency/live_stages.json) | Classifier → embedding → RAG DB → fact-check → customer, tổng 4,531 s; `INCORRECT`, chunk 632. |
| 14/10 | [Chat + voice thật](results/release_paid_smoke_20261014.json) | 10 usage events: customer, fact-check, grader, TTS, STT; provider/model/token/đơn giá/thời gian/trạng thái. |
| 18/10 | [Dựng cây OpenAI thật](results/scenario_builder_20261018.json) | Hai mẫu 3/18 claim, token, số lần thử, lỗi chặn, artifact hash và fingerprint source. |

Các log trên là lượt đo lịch sử, không phải phép chạy lại ngày hoàn thiện hồ sơ.
Chi phí là ước tính tại thời điểm đo. Xem [mục lục đánh giá](../docs/EVAL_INDEX.md)
để đọc phương pháp, dataset và giới hạn của từng phép đo.

## 4. Log dùng AI trong quá trình phát triển

Repo còn có hook ghi log Codex/Antigravity và công cụ nộp log khóa học:
[log_codex_hook.ps1](../scripts/log_codex_hook.ps1),
[log_antigravity.py](../scripts/log_antigravity.py),
[submit_log.py](../scripts/submit_log.py).
Đây là log hỗ trợ lập trình, khác log thực thi agent trong sản phẩm ở mục 1–3.

`.ai-log/*.jsonl` và archive được ignore có chủ đích. Chúng có thể chứa prompt,
đường dẫn transcript và định danh cá nhân nên không đưa nguyên log local vào bộ
hồ sơ public. Sự tồn tại của hook không chứng minh dashboard khóa học đã nhận
đủ log; đợt này không thực hiện upload log hoặc xác nhận trạng thái dashboard đó.
