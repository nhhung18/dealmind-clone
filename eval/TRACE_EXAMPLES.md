# Năm trace minh họa đầy đủ — DealMind

Chạy thật ngày **18/10/2026, 17:47 UTC+7**, trên service RAG/fact-check local.
Năm trace độc lập, **20 observation**, đã đọc lại từ Langfuse Cloud để xác nhận
đủ root, quan hệ cha-con, input/output, retrieval và lời gọi LLM.
Đây là dữ liệu mẫu công khai trong repo, không phải năm người dùng thật hoặc
nghiệm thu toàn bộ phòng luyện chat/voice qua HTTP.

![Input và output thật của trace 01](screenshots/langfuse-trace-input-output-20261018.jpg)

## Đọc từng ví dụ

Mỗi JSON export chứa bốn observation: root `fact_check`, `retrieval`, `embedding`
và generation `fact_check`. Root có claim/kết quả; retrieval có query và năm chunk;
generation có toàn bộ messages thực gửi tới LLM cùng phản hồi thực nhận được.
Vector embedding không được xuất; model, token và chi phí embedding có trong metadata.
[Manifest](results/trace_examples_20261018/capture-manifest.json), mục `case_results`,
ghi nhãn kỳ vọng, kết quả thực tế và kiểm tra trích dẫn của từng ví dụ.
Input/output đầy đủ chỉ lưu trong trace JSON để tránh lặp dữ liệu.

| Ví dụ / ca trong fixture | Tình huống | Kỳ vọng → thực tế | Citation | Thời gian root | Export |
|---|---|---|---|---|---|
| 01 / ca 1 | Studio B-09.03: diện tích, giá | CORRECT → CORRECT | `DOC_BH_2026_02`, chunk 625 | 6,604 s | [Trace JSON](results/trace_examples_20261018/trace-01.json) |
| 02 / ca 6 | Tư vấn chiết khấu cũ 10% vào tháng 9 | INCORRECT → INCORRECT | `DOC_CSBH_2026_02`, chunk 632 | 2,217 s | [Trace JSON](results/trace_examples_20261018/trace-02.json) |
| 03 / ca 11 | Chiết khấu 10% tại thời điểm tháng 6 | CORRECT → CORRECT | `DOC_CSBH_2026_01`, chunk 640 | 2,801 s | [Trace JSON](results/trace_examples_20261018/trace-03.json) |
| 04 / ca 13 | Thỏa thuận với trường quốc tế không có trong tài liệu | NOT_FOUND → NOT_FOUND | Không gán chunk | 1,529 s | [Trace JSON](results/trace_examples_20261018/trace-04.json) |
| 05 / ca 20 | Nhận định chủ quan về thiết kế đẹp nhất | UNVERIFIABLE → **NOT_FOUND** | Không gán chunk | 1,467 s | [Trace JSON](results/trace_examples_20261018/trace-05.json) |

**4/5 khớp nhãn kỳ vọng.** Ví dụ 05 là lỗi phân loại được giữ nguyên, chưa sửa
trong đợt bổ sung bằng chứng. Không chạy lại để chọn kết quả đẹp và không đổi
ground truth. Ba kết luận đúng/sai đều dẫn chunk thuộc đúng tập đã truy xuất.
Hai kết luận NOT_FOUND không gán bằng chứng xác nhận/phủ định.
Mẫu này không phải accuracy tổng quát hay phép đo pass@k/pass^k.

## Mở trên Langfuse

Các URL cần quyền xem project `dealmind`; JSON và ảnh trong repo đọc được offline.

| Ví dụ | Trace thật |
|---|---|
| 01 | [4b1227c193997ca4b42be92a6e136b26](https://cloud.langfuse.com/project/cmv3w38g002hcad0f5wf7wl75/traces/4b1227c193997ca4b42be92a6e136b26) |
| 02 | [4b05ec733701e505b05934ab516bf594](https://cloud.langfuse.com/project/cmv3w38g002hcad0f5wf7wl75/traces/4b05ec733701e505b05934ab516bf594) |
| 03 | [ff524fcc5908ae074cebb9a0ed8a56b9](https://cloud.langfuse.com/project/cmv3w38g002hcad0f5wf7wl75/traces/ff524fcc5908ae074cebb9a0ed8a56b9) |
| 04 | [201f11c7f839ecdbe0994f680b0eaa85](https://cloud.langfuse.com/project/cmv3w38g002hcad0f5wf7wl75/traces/201f11c7f839ecdbe0994f680b0eaa85) |
| 05 | [3fd2e31052a58be916c0de4b73c02bf2](https://cloud.langfuse.com/project/cmv3w38g002hcad0f5wf7wl75/traces/3fd2e31052a58be916c0de4b73c02bf2) |

## Phạm vi, chi phí và cách đã thu trace

- [Manifest](results/trace_examples_20261018/capture-manifest.json) ghi thời điểm,
  commit nguồn `ead0c2b`, hash fixture/runner/export và kết quả kiểm tra cloud.
  `runner_sha256` lưu dấu vết bản script đã chạy. Script thu trace dùng một lần
  đã được gỡ theo yêu cầu; năm trace export giữ nguyên nội dung và hash.
- Lần thu trace đã gọi logic `_fact_check` hiện có, với
  `gpt-4.1-mini` và embedding `text-embedding-3-small`. Dùng các ca **1, 6, 11, 13, 20**
  trong [fixture](../mock-documents/fact_check_cases.json).
- Khi thu trace, wrapper chỉ ghi dữ liệu của lời gọi thật; phương thức SDK gốc thực hiện mọi
  lời gọi OpenAI. Retrieval dùng pgvector local; chỉ cho xuất chunk khớp nguyên
  văn tài liệu mẫu trong repo. Không thay thế kết quả model hoặc retrieval.
- Cấu hình `APP_ENV=test`, model và tracing chỉ áp dụng trong tiến trình thu trace.
  Không sửa `.env`, mã chạy ứng dụng hoặc cấu hình production. Cơ chế tracing
  thông thường vẫn giữ `metadata_only_v1`.
- Người dùng phê duyệt trần **0,11 USD** trước khi chạy. Chi phí ghi trong
  `costDetails` của năm generation là **0,0040776 USD**; cộng metadata embedding
  **0,00000642 USD** thành **0,00408402 USD**. Đây là accounting của ứng dụng,
  chưa đối soát hóa đơn OpenAI; không cộng hai nguồn ghi cùng một generation.
- Có ghi 10 usage event ở DB local và tạo log mới trên Langfuse, môi trường `test`,
  tag `submission-evidence`/`synthetic-data`. Không tạo phiên luyện hoặc đổi tài
  liệu/cây đang công bố. Export bỏ actor/request/job/usage ID và metadata SDK chứa key.
- Mỗi trace đủ cây kỹ thuật; nội dung input/output áp dụng cho root, retrieval và
  generation. Không tuyên bố đây là log production lịch sử được khôi phục.

[Ảnh trace production lịch sử được chụp bổ sung](screenshots/langfuse-trace-detail-20261018.jpg)
vẫn là trace `7cc6fe83b211f40022291bf1b27bcee4`, chỉ metadata.
Bộ năm trace mới đáp ứng phần minh họa input → retrieval → LLM → output của
[Chapter 13, checklist AI Logs](https://phoenix.note.transformerlabs.ai/technical-book/chapter-13#checklist-ai-logs);
chưa phải xác nhận toàn bộ rubric evaluation hoặc hồ sơ nộp bài đã hoàn tất.
