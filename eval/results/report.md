# Evaluation Report — DealMind AI Agent

Cập nhật hồ sơ: **18/10/2026**. Báo cáo tổng hợp chứng từ đã lưu, không phải một
lần chạy lại toàn bộ hệ thống. Ngày đo, model và môi trường của từng kết quả được
giữ riêng; phần lớn đầu vào là dữ liệu mẫu/tổng hợp.

## Kết quả và giới hạn

| Hạng mục | Kết quả đã ghi nhận | Bằng chứng / giới hạn |
|---|---|---|
| Fact-check thủ công, 02–04/10 | 5/5 ca ghi nhận PASS: 3 đúng, 2 sai | [Ca kiểm thử](manual_test_cases.md). Mẫu nhỏ; không phải accuracy tổng quát. Không phải cả 5 ca đều có JSON đầu ra LLM riêng. |
| Độ trễ fact-check, 02/10 | 4,531 s; `INCORRECT`, chunk 632 | [Log từng bước](fact_check_latency/live_stages.json). Service calls thật, dùng Ollama/Gemini tại thời điểm đo; không đại diện OpenAI embedding hiện tại hay p95 production. |
| Nhận diện câu có claim, 02/10 | 12/12 ca smoke | [JSON](practice_chat/gate_classifier_smoke.json). Câu giả lập, chưa phải benchmark hội thoại lớn. |
| Retrieval Qwen, 30/09 | Recall@5 100%, MRR@12 0,808 | [Báo cáo](../../docs/EVAL_EMBEDDING_QWEN.md). Model cũ `qwen3-embedding:0.6b`, chưa có báo cáo tương đương cho `text-embedding-3-small`. |
| Persona, 10/10 | 47/100 phiên đã chạy, 419 lượt; báo cáo judge ghi 0 lượt thoát vai | [Báo cáo và giới hạn judge](persona_judge/gpt-4.1/REPORT.md). Chưa dùng prompt phòng luyện DealMind; giám khảo cùng model, chưa đo độ nhạy. |
| Nhận dạng giọng nói, 07/10; tính lại 14/10 | 108 mẫu: WER 0,7%, CER 0,2%, p95 3.364 ms | [Phương pháp và số đo](stt_compare/measurements.md). Audio tổng hợp, chưa thay thế micro/người nói thật. |
| Cây theo kích thước tài liệu, 02/10 | 4 bậc 1K–10K từ, 0/4 rớt cổng; 82–125 s | [Bảng đo](scale/scale_summary.md), [CSV](scale/scale_metrics.csv). 1 lần/bậc; 20K–50K chưa đo. Không coi file corpus 50K là bằng chứng đã chạy 50K. |
| Dựng cây mới, 18/10 | 3 claim: 4,812 s, 24 nút/46 nhánh; 18 claim: 3,922 s, 26 nút/51 nhánh; đều 0 lỗi chặn | [Chứng từ OpenAI thật](scenario_builder_20261018.json). Chỉ đo bước build local, loại thời gian trích tài liệu, mạng trình duyệt và công bố; hai mẫu không phải SLA. |
| Chat + voice API thật, 14/10 | Hai phiên được chấm, sale/lead đọc báo cáo; 10 usage events, 0,01389381 USD ước tính | [Chứng từ](release_paid_smoke_20261014.json). Schema local cô lập, audio tổng hợp; chưa đối soát hóa đơn. |
| Website, 18/10 | `/`, `/api/ping`, `/api/ready` đều HTTP 200 | [Chứng từ HTTP](submission_live_url_20261018.json). Frontend/backend cùng revision `f3674c1`; chưa test nghiệp vụ có đăng nhập trong lượt kiểm này. |
| AI tracing, xuất 18/10 | Đọc Langfuse Cloud thật: 3 observation thuộc cùng 1 trace DEMO | [Bản xuất](langfuse_demo_metadata_20261018.json), [cách đọc](../AI_LOGS.md). Metadata kỹ thuật, không prompt/phản hồi; không phải toàn bộ trace. |
| AI Logs đầy đủ, 18/10 lúc 17:47 | 5 trace độc lập, 20 observation, có input/retrieval/LLM/output; 4/5 ca khớp kỳ vọng | [Bộ ví dụ](../TRACE_EXAMPLES.md), [manifest](trace_examples_20261018/capture-manifest.json). Gọi OpenAI thật trên fixture công khai tại local/test, 0,00408402 USD accounting. Ca chủ quan trả NOT_FOUND thay vì UNVERIFIABLE; chưa sửa. Không phải E2E production hoặc accuracy tổng quát. |

## Dataset và cách chạy lại

- [22 ca fact-check có nhãn kỳ vọng](../../mock-documents/fact_check_cases.json)
  gồm CORRECT, INCORRECT, NOT_IN_DOCS, UNVERIFIABLE. Có dataset không đồng nghĩa
  đã chạy đủ 22 ca trên phiên bản hiện tại.
- [Dataset SalesLLM tiếng Việt và quy trình](../datasets/selling_skill_vi/REPORT.md).
- [Bộ đo scale](../scale/README.md), [corpus STT](stt_compare/corpus.json),
  [bộ kiểm thử cây cố ý cài lỗi](scenario_tree_report.md).

Từ root, sau cấu hình dịch vụ và ingest tài liệu đúng tenant:

```bash
PYTHONPATH=src ./.venv/Scripts/python.exe -m backend.rag_cli eval mock-documents/fact_check_cases.json --tenant-id DEMO
```

Lệnh trên gọi dịch vụ AI và có thể phát sinh phí. Đợt hoàn thiện hồ sơ này chỉ đọc
chứng từ, kiểm HTTP và xuất trace hiện có; không chạy lại benchmark trả phí.

## Chi phí và chứng từ bổ sung

- [So sánh model ngày 29/09](llm_cost_report.md): số liệu lịch sử theo model/tác vụ.
- [Chi phí và định giá ngày 13/10](../../docs/AI_COST_AND_PRICING_REPORT.md):
  cấu hình đo mới hơn, có giả định quy mô; không phải hóa đơn nhà cung cấp.
- [Nghiệm thu text/SalesLLM PR #15](pr15_stabilization/REPORT.md), có fingerprint,
  log lời gọi thành công và lần đầu bị cắt token.
- [Mục lục toàn bộ đánh giá](../../docs/EVAL_INDEX.md) và
  [kiểm chứng phát hành ngày 14/10](../../docs/RELEASE_READINESS.md).

## Phần chưa được chứng minh

Chưa có benchmark retrieval cho embedding OpenAI hiện tại, đánh giá chấm điểm độc
lập trên tập hội thoại lớn, nghiệm thu lại toàn luồng xưởng → trainee sau merge
rubric, hoặc đo tải/SLA. Chứng từ ngày 17/10 còn ghi lỗi chấm `customer_number_anchor`;
không coi là đã sửa chỉ vì tài liệu đã được cập nhật. Các báo cáo lịch sử giữ
nguyên kết quả, kể cả thất bại; xem [STATUS](../../docs/STATUS.md) trước khi demo.
