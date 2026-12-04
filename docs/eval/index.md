# Mục lục báo cáo đánh giá & thống kê

Tổng hợp các báo cáo đo đạc, benchmark, smoke test và chứng từ kiểm thử đang có trong repo,
kèm con số chính để tra nhanh. Bấm vào tên file để mở: trong VS Code dùng `Ctrl+Click`,
hoặc mở preview (`Ctrl+Shift+V`) rồi bấm link.

Cập nhật: **18/10/2026**. Cột **Đo** là ngày đo ghi trong file; file không ghi ngày thì lấy
ngày commit đầu tiên. Số liệu chép lại từ từng file, không đo lại. Phần lớn dùng dữ liệu
tổng hợp/demo; chi phí là usage × giá công khai, **chưa đối soát hóa đơn** nhà cung cấp.

## Tra nhanh

| Cần biết | Mở | Con số chính |
|---|---|---|
| Toàn bộ nhóm số liệu quan trọng và nguồn | [project-metrics.md](project-metrics.md) | Sổ số liệu AI, chi phí, quota, dữ liệu, kiểm thử và vận hành; tách số đo, cấu hình, mục tiêu và nội dung chưa kiểm chứng |
| Chi phí AI mỗi phiên, mỗi tháng theo quy mô công ty | [ai-cost-pricing.md](ai-cost-pricing.md) | Voice 12 lượt **0,0635 USD**; tháng **3,27 → 252,52 USD** tùy quy mô |
| Bảng giá gói | [ai-cost-pricing.md §3](ai-cost-pricing.md#3-bảng-giá-và-cơ-sở-định-giá-tháng) | Free 0 · Standard 3,39tr · Enterprise 10,19tr · Scale 29,49tr VND/tháng |
| So chi phí giữa các model | [llm_cost_report.md](../../eval/results/llm_cost_report.md) | 1 lượt luyện **0,0008 USD** (luna) → **0,0077 USD** (terra) |
| Độ trễ fact-check | [live_stages.json](../../eval/results/fact_check_latency/live_stages.json) | **4,53 s** end-to-end (trước warmup 10,05 s) |
| Độ chính xác fact-check | [manual_test_cases.md](../../eval/results/manual_test_cases.md) | **5/5** ca thủ công |
| Chất lượng truy xuất RAG | [qwen-embedding.md](qwen-embedding.md) | Recall@5 **100 %**, MRR@12 **0,808** (Qwen, xem [lưu ý 3](#lưu-ý-khi-dùng-số-liệu)) |
| Khách AI có giữ vai không | [persona_judge REPORT.md](../../eval/results/persona_judge/gpt-4.1/REPORT.md) | Thoát vai **0/419** lượt, giữ ngân sách **59/59**, phản ứng trigger **136/136** |
| Chất lượng nhận giọng nói | [stt_compare/measurements.md](../../eval/results/stt_compare/measurements.md) | WER **0,7 %**, p50 **2,3 s**, p95 **3,4 s** |
| Dựng cây khi tài liệu lớn dần | [scale_summary.md](../../eval/results/scale/scale_summary.md) | 1K → 10K từ: **0/4** rớt cổng, **0,176 → 0,531 USD**, 82–125 s |
| Dựng cây theo contract mới | [scenario_builder_20261018.json](../../eval/results/scenario_builder_20261018.json) | 3/18 claim: **4,812 / 3,922 s**, đều 0 lỗi chặn; build local, chưa phải toàn luồng |
| AI Logs để nộp | [AI_LOGS.md](../../eval/AI_LOGS.md) · [5 ví dụ](../../eval/TRACE_EXAMPLES.md) | **5 trace / 20 observation** có input/retrieval/LLM/output; 4/5 khớp kỳ vọng. Bản lịch sử 3 observation/1 trace giữ riêng |
| Live URL | [submission_live_url_20261018.json](../../eval/results/submission_live_url_20261018.json) | Trang chủ/ping/ready **200**; frontend/backend `f3674c1`, kiểm HTTP ngày 18/10 |
| Kiểm chứng phát hành lịch sử | [release-readiness.md](../operations/release-readiness.md) | Đợt 14/10 hoàn thiện local; không suy trạng thái deploy hiện tại từ báo cáo cũ |

## 1. Chi phí & định giá

| File | Đo | Kết quả chính |
|---|---|---|
| [ai-cost-pricing.md](ai-cost-pricing.md) | 13/10 | 98 response thật (86 OpenAI + 12 ElevenLabs), tổng bảo thủ **0,3956 USD**. Trích claim + cây mới 0,1283 USD; voice 12 lượt 0,0635 USD. Dự toán tháng theo công ty nhỏ/vừa/lớn × ít/cơ sở/cao điểm; cơ sở định giá 4 gói. |
| [llm_cost_report.md](../eval/results/llm_cost_report.md) | 29/09 | So 5 model (`gpt-4.1`, `gpt-4.1-mini`, `gpt-5.6-sol/terra/luna`) theo từng vai; tốn 0,743 USD để đo. Cấu hình mặc định mới ~**30,40 USD/tháng** cho 20 kịch bản + 1.000 phiên × 10 lượt. Số thô: [llm_cost/](../eval/results/llm_cost/) (5 file). |
| [release_paid_smoke_20261014.json](../eval/results/release_paid_smoke_20261014.json) | 14/10 | Chat + voice API thật, schema cô lập, ngân sách 2 USD: 10 usage events, **0,0139 USD**, 0 lượt chưa định giá. Hai phiên đều chấm 39 điểm. |
| [TRACE_EXAMPLES.md](../eval/TRACE_EXAMPLES.md) | 18/10 | 5 trace service fact-check thật, 20 observation; fixture công khai, 4/5 khớp kỳ vọng. Accounting 0,00408402 USD gồm LLM/embedding; không phải E2E production. |
| [platform-web-smoke.md](../eval/platform-web-smoke.md) | 11/10 | Smoke web tenant → platform, phiên #3574: 11 usage events, p95 6.304 ms; 7 lượt LLM chưa định giá vì `gpt-6-luna` chưa có trong bảng giá. Điểm tạm 42/100. |
| [usage_pre_dispatch_repair_20261015.json](../eval/results/usage_pre_dispatch_repair_20261015.json) | 15/10 | Chứng từ đối soát 1 usage event lỗi `APIConnectionError` về 0 USD; sau đó 0 event chưa định giá. |

## 2. Fact-check & RAG

| File | Đo | Kết quả chính |
|---|---|---|
| [report.md](../eval/results/report.md) | Nhiều ngày, tổng hợp 18/10 | Bảng metric kèm ngày/model/giới hạn và link chứng từ; fact-check 5 ca thủ công, scale cây mới đo tới 10K từ. Không coi corpus/kế hoạch 50K là kết quả đã chạy. |
| [manual_test_cases.md](../eval/results/manual_test_cases.md) | 02–04/10 | 5 ca thủ công kèm input, lệnh chạy và trích dẫn chunk: 3 CORRECT + 2 INCORRECT, đều PASS. |
| [qwen-embedding.md](qwen-embedding.md) | 30/09 | `qwen3-embedding:0.6b` (Ollama, 1024 chiều), 40 chunk: Recall@3 91,7 %, Recall@5 100 %, MRR@12 0,808, nDCG@5 0,857; latency P50 1.136 ms, P95 1.620 ms trên CPU. |
| [fact_check_latency/](../eval/results/fact_check_latency/) | 02/10 | [live_stages.json](../eval/results/fact_check_latency/live_stages.json): 4,53 s = classifier 1,19 · embedding 0,75 · RAG DB 0,07 · LLM fact-check 1,40 · khách 1,12 s. [before_warmup_stages.json](../eval/results/fact_check_latency/before_warmup_stages.json): 10,05 s. [loopback_smoke.json](../eval/results/fact_check_latency/loopback_smoke.json): embed lần đầu 11,7 s, warm ~0,16 s. [warmup_smoke.json](../eval/results/fact_check_latency/warmup_smoke.json). |
| [practice_chat/](../eval/results/practice_chat/) | 02/10 | [gate_classifier_smoke.json](../eval/results/practice_chat/gate_classifier_smoke.json): **12/12** ca phân loại câu có claim. [http_smoke.json](../eval/results/practice_chat/http_smoke.json), [gate_http_smoke.json](../eval/results/practice_chat/gate_http_smoke.json): phiên qua HTTP, sale nói chiết khấu 10 % → fact-check `INCORRECT` dẫn `DOC_CSBH_2026_02`. |
| [document_insights/REPORT.md](../eval/results/document_insights/REPORT.md) | 12/10 | Soát tài liệu dự án thiếu/sai, 12 trường hợp; tìm và sửa 2 lỗ hổng tính độ phủ. Hệ quả cần biết: thiếu tài liệu → fact-check `NOT_FOUND` → sale nói sai **không bị trừ điểm**. Số thô: [coverage_cases.json](../eval/results/document_insights/coverage_cases.json), [trước khi sửa](../eval/results/document_insights/coverage_cases_truoc_khi_sua.json). |

## 3. Khách AI & hội thoại luyện tập

| File | Đo | Kết quả chính |
|---|---|---|
| [persona_judge/gpt-4.1/REPORT.md](../eval/results/persona_judge/gpt-4.1/REPORT.md) | 10/10 | LLM-as-a-Judge, **47/100 phiên** (dừng vì hết credit), 419 lượt khách: thoát vai 0 %, giữ ngân sách 59/59, phản ứng trigger 136/136; quyết định cuối đúng hướng 37/43 (86 %), đúng thời điểm 33/47 (70 %). Chi phí 3,75 + 1,55 USD. Số thô: [report.json](../eval/results/persona_judge/gpt-4.1/report.json), [sessions/](../eval/results/persona_judge/gpt-4.1/sessions/). |
| [customer_hangup_smoke_20261014.json](../eval/results/customer_hangup_smoke_20261014.json) | 14/10 | 4 ca khách cúp máy (xúc phạm, bất mãn lặp lại, hỏi giá bình thường, trích lại lời xúc phạm), `gpt-4.1-mini`: **4/4 passed**. |
| [customer_role_regression_20261014.json](../eval/results/customer_role_regression_20261014.json) | 14/10 | 3 ca chống đảo vai (câu tường thuật, lịch sử bị nhiễm, role injection): **3/3 passed**. |
| [pr15_stabilization/REPORT.md](../eval/results/pr15_stabilization/REPORT.md) | 01/10 | Nghiệm thu PR #15: 109/109 test; text API Gemini thật 6 calls; benchmark SalesLLM 7 calls: quality 5/10, intent B (8/10), tổng 6,5/10, 0 lượt đảo vai. |
| [salesllm/](../eval/results/salesllm/) | 30/09 | Benchmark SalesLLM trên persona demo: [salesllm_eval_1790826456.json](../eval/results/salesllm/salesllm_eval_1790826456.json) 13 lượt, điểm 10/10, không đảo vai. Dataset: [dataset_demo_vi.jsonl](../eval/results/salesllm/dataset_demo_vi.jsonl). |

## 4. Cây kịch bản

| File | Đo | Kết quả chính |
|---|---|---|
| [scenario_tree_report.md](../eval/results/scenario_tree_report.md) | 29/09 | Kiểm tra cổng đo trên cây mẫu Sunrise **cố ý cài lỗi**: kết luận CHƯA ĐẠT (16 lỗi chặn, 4 cảnh báo) là đúng mong đợi; **9/9** loại lỗi cài sẵn đều bị bắt. Cây: [scenario_tree.json](../eval/results/scenario_tree.json) (18 nút), [tree_auto.json](../eval/results/tree_auto.json) (cây tự sinh, 26 nút). |
| [scenario_builder_20261018.json](../eval/results/scenario_builder_20261018.json) | 18/10 | OpenAI `gpt-4.1-mini` thật: 3 claim 4,812 s (24 nút/46 nhánh), 18 claim 3,922 s (26 nút/51 nhánh), đều 0 lỗi chặn. Chỉ bước build local; không gồm trích tài liệu/công bố, không thay thế E2E qua proxy. |
| [scale/scale_summary.md](../eval/results/scale/scale_summary.md) | 02/10 | 4 bậc 1K / 2,7K / 5K / 10K từ (`gpt-5.6-terra`): 0/4 rớt cổng, 0 JSON bị cắt; claim 23 → 205 nhưng tỷ lệ claim được dùng 65 % → 13 %; 0,176 → 0,531 USD; 82–125 s. Phương pháp: [eval/scale/README.md](../eval/scale/README.md) (kế hoạch 7 bậc tới 50K, mới đo 4). Số thô: [scale_metrics.csv](../eval/results/scale/scale_metrics.csv), [runs/](../eval/results/scale/runs/), biểu đồ [fig1](../eval/results/scale/fig1_volume.png) · [fig2](../eval/results/scale/fig2_blockers.png) · [fig3](../eval/results/scale/fig3_shape.png). |
| [scenario_frontend_integration.txt](../eval/results/scenario_frontend_integration.txt) | 14/10 | Log tích hợp studio kịch bản: các endpoint trả 200/401/403 đúng quyền; trích claim model thật được 9 claim; dựng cây qua proxy trả 503 sau 600 s, **chưa xác minh bước build**. |
| [scenario_trainee_e2e_20261017.json](../eval/results/scenario_trainee_e2e_20261017.json) | 17/10 | E2E kịch bản → trainee: **blocked** — `GET /api/v1/trainee/catalog` trả 500 vì rubric 6 tiêu chí tùy chỉnh không khớp enum `axis_key`. Chưa chạy: hội thoại mới, STT/TTS, chấm theo bản nháp mới (xem [lưu ý 6](#lưu-ý-khi-dùng-số-liệu)). |

## 5. Rubric & chấm điểm

Tài liệu nền: [rubric-report.md](rubric-report.md) (báo cáo chức năng, 17/10) ·
[rubric-customization.md](rubric-customization.md) (hướng dẫn sử dụng) · [persona-simulation.md](persona-simulation.md)
(định nghĩa chỉ số đánh giá khách AI, không chứa kết quả đo).

| Chứng từ | Đo | Kết quả chính |
|---|---|---|
| [rubric_smoke_20261015.json](../eval/results/rubric_smoke_20261015.json) | 15/10 | Import + chấm rubric tổng hợp 4 nhóm / 11 tiêu chí; trích dẫn đã xác minh, độ tin cậy high. |
| [rubric_import_01_fix_20261015.json](../eval/results/rubric_import_01_fix_20261015.json) | 15/10 | Import `01_Rubric_Bat_Dong_San_Day_Du.md`: 15 tiêu chí, ngưỡng đạt 75, phạt 10 điểm. |
| [rubric_native_scales_20261015.json](../eval/results/rubric_native_scales_20261015.json) | 15/10 | Thang điểm gốc: **chưa xác minh với model thật** — guard usage chặn vì còn chi phí chưa định giá. |
| [rubric_import_after_usage_repair_20261015.json](../eval/results/rubric_import_after_usage_repair_20261015.json) | 15/10 | Import lại tài liệu 05 sau khi sửa usage: thang 10, đạt 8, 2 trục. |
| [rubric_stability_20261016.json](../eval/results/rubric_stability_20261016.json) | 16/10 | Import + chấm ổn định, thang 10, độ tin cậy high. |
| [rubric_trial_nox_6450_20261016.json](../eval/results/rubric_trial_nox_6450_20261016.json) | 16/10 | Chấm thử rubric NOX (6 tiêu chí, thang 20, đạt 16) trên phiên 6450: tái hiện lỗi rồi sửa; sau sửa thành công qua service và Chrome, trừ 4 điểm cho 2 lỗi thông tin có trích dẫn. |
| [rubric_excel_20261017.json](../eval/results/rubric_excel_20261017.json) | 17/10 | Import Excel 3 sheet bằng `gpt-4.1`: thang 20, đạt 16, phạt 2/lỗi; thang và trọng số khớp mẫu. |
| [rubric_sheet_selection_20261017.json](../eval/results/rubric_sheet_selection_20261017.json) | 17/10 | Chọn 1/3 sheet; các sheet còn lại bị loại khỏi nội dung gửi đi. |
| [rubric_irrelevant_documents_20261017.json](../eval/results/rubric_irrelevant_documents_20261017.json) | 17/10 | 4 tài liệu không liên quan (công thức nấu ăn, tồn kho, chỉ có KPI ngoài, prompt injection): **4/4 bị từ chối 422**, không tạo nháp. |
| [rubric_modal_redesign_20261017.json](../eval/results/rubric_modal_redesign_20261017.json) | 17/10 | Kiểm tra giao diện modal soạn rubric; không gọi AI, không lưu/áp dụng rubric. |
| [rubric_version_management_20261017.json](../eval/results/rubric_version_management_20261017.json) | 17/10 | Đặt tên rubric, xoá phiên bản có xác nhận, giữ dữ liệu phiên đã ghim. |
| [trainee_rubric_chat_voice_20261017.json](../eval/results/trainee_rubric_chat_voice_20261017.json) | 17/10 | 2 phiên (chat + voice) chấm theo rubric tùy chỉnh. Phát hiện **chưa sửa**: tiêu chí `customer_number_anchor` bị chấm 2/3, lẽ ra phải là "chưa đánh giá". |

## 6. Giọng nói & camera

| File | Đo | Kết quả chính |
|---|---|---|
| [stt_compare/REPORT.md](../eval/results/stt_compare/REPORT.md) · [measurements.md](../eval/results/stt_compare/measurements.md) | 07/10 (tính lại 14/10) | ElevenLabs Scribe v2, 108 mẫu (12 câu × sạch/ồn/điện thoại × 3 lần): WER 0,7 %, CER 0,2 %, giữ đúng số 100 %, p50 2.297 ms, p95 3.364 ms. 114 lời gọi, 0 lỗi, 0,048 USD. Im lặng/tiếng ồn → rỗng. Audio tổng hợp bằng Edge TTS. Số thô: [raw.jsonl](../eval/results/stt_compare/raw.jsonl), [summary.json](../eval/results/stt_compare/summary.json), [corpus.json](../eval/results/stt_compare/corpus.json). |
| [avatar-lipsync.md](avatar-lipsync.md) | 04/11 | Khớp khẩu hình DH_live: WASM thật + 12 clip TTS (84 s). Ở 18 FPS bản cũ miệng chậm trung bình **1,08 s** (cuối câu tới 3,5 s), chỉ hiện 72 % khẩu hình; bản khóa theo đồng hồ âm thanh **~0 s**, 100 %. Video so sánh Firefox headless: [compare_default.webm](../../eval/results/avatar_lipsync/compare_default.webm), [compare_slow.webm](../../eval/results/avatar_lipsync/compare_slow.webm). Chưa đo Chrome/Safari/thiết bị thật. |
| [expression-scoring.md](expression-scoring.md) | 04/11 | Nghiên cứu chấm thể hiện qua camera: chọn blendshape + luật, không dùng model cảm xúc (EU cấm khi chấm nhân viên; AffectNet 8 lớp ~61–63 %). Đề xuất khối tối đa **10 %** (hướng nhìn 4 · mở đầu/chốt 3 · ổn định 3). Prototype trên **5 phiên mô phỏng**, chưa chạy phiên thật: [simulated_20261104.json](../../eval/results/expression_scoring/simulated_20261104.json). |
| [mediapipe_browser_smoke_20261014.json](../eval/results/mediapipe_browser_smoke_20261014.json) | 14/10 | MediaPipe trong Web Worker, Chromium headless, **không dùng camera thật**: nhận diện được mặt mẫu, khung trống trả null, chạy lặp ra cùng kết quả; capture 1.615 ms (xử lý 643 ms). |

## 7. Bộ dữ liệu đánh giá

| File | Đo | Kết quả chính |
|---|---|---|
| [selling_skill_vi/REPORT.md](../eval/datasets/selling_skill_vi/REPORT.md) | 10/10 | Dịch 100 hội thoại SalesLLM-10k Trung → Việt bằng Hunyuan-MT-7B: 100/100 xong, **75/100** đạt mọi kiểm tra tự động, 40/1.818 lượt còn lỗi (2,2 %); 0 USD (Kaggle 2×T4, ~5,5 giờ). Dữ liệu: [selling_skill_vi_100.json](../eval/datasets/selling_skill_vi/selling_skill_vi_100.json), [ground_truth_100.json](../eval/datasets/selling_skill_vi/ground_truth_100.json), [qa_100.json](../eval/datasets/selling_skill_vi/qa_100.json). |

## 8. Phát hành & kiểm thử toàn hệ thống

| File | Đo | Kết quả chính |
|---|---|---|
| [release-readiness.md](../operations/release-readiness.md) | 14/10 | Kiểm chứng hoàn thiện, chưa release. Lúc kiểm tra: production `/api/ping` 200 nhưng `/api/ready` 404; dump DB ngày 13/10 rỗng 0 byte → đã tạo backup mới và thử phục hồi trên bản sao. |
| [release_migration_rehearsal_20261014.json](../eval/results/release_migration_rehearsal_20261014.json) | 14/10 | Diễn tập migration trên bản sao: passed, `4ecd8cf93fd3` → `f4b216c08a35`, không đụng production. |
| [platform-backend-final.txt](../eval/platform-backend-final.txt) | 11/10 | Pytest backend: **628 passed**, 1 skipped, 4 warnings (155 s). |
| [platform-frontend-final.txt](../eval/platform-frontend-final.txt) | 14/10 | Test frontend: **103/103 pass**. |
| [platform-build-final.txt](../eval/platform-build-final.txt) | 14/10 | `next build` (Next.js 15.5.26) compiled successfully. |
| [STATUS_WORKFLOW_UPDATE.md](archive/STATUS_WORKFLOW_UPDATE.md) | 03/10 | Báo cáo tiến độ tách admin platform và khép kín luồng đào tạo; vài mục đã được thay thế, có ghi chú ngay trong file. |

Ba file `platform-*.txt` lưu bằng UTF-16 (xuất từ PowerShell); VS Code mở bình thường,
nhưng `grep` cần `iconv -f UTF-16 -t UTF-8` trước.

Các kế hoạch cũ được giữ trong archive: [quản trị nền tảng](archive/PLATFORM_ADMIN_PLAN.md),
[luồng dữ liệu platform](archive/PLATFORM_DATA_INTEGRATION.md) và
[cải thiện UI](archive/UI_IMPROVEMENT_PLAN.md). Đây là tài liệu lịch sử;
trạng thái hiện tại nằm ở [STATUS.md](../STATUS.md), không suy từ checklist của kế hoạch.

## Lưu ý khi dùng số liệu

Bằng chứng nộp mới ngày 18/10: [Live URL](../../eval/results/submission_live_url_20261018.json)
và [Langfuse DEMO](../../eval/results/langfuse_demo_metadata_20261018.json).
Chỉ kiểm HTTP và đọc log có sẵn, không chạy lại hội thoại/benchmark trả phí.

1. **Chi phí** là usage × giá công khai, chưa đối soát hóa đơn; tỷ giá 26.000 VND/USD là giả định kế hoạch.
2. **Lập giá dùng số mới nhất:** [ai-cost-pricing.md](ai-cost-pricing.md) (13/10, cấu hình model hiện dùng) mới hơn [llm_cost_report.md](../../eval/results/llm_cost_report.md) (29/09, so sánh model).
3. **Embedding:** báo cáo Qwen (30/09) đo `qwen3-embedding:0.6b` qua Ollama. Hiện `.env.example` đặt `EMBEDDING_MODEL=text-embedding-3-small`; chưa thấy báo cáo retrieval nào cho model này.
4. **Fact-check 5/5** chỉ là 5 ca thủ công, chưa phải benchmark có ý nghĩa thống kê.
5. **Persona judge** mới chạy 47/100 phiên, chưa có mảng bảo hiểm/cổ phiếu/quỹ; giám khảo dùng cùng model với khách AI.
6. **Phát hiện còn mở tại thời điểm đo:**
   - E2E 17/10 bị chặn ở catalog: code hiện tại đã đổi `AxisKey` sang regex nhận mã tùy chỉnh ([schemas.py:318](../src/backend/models/schemas.py#L318)), nhưng **chưa có lần chạy lại** E2E để xác nhận.
   - `customer_number_anchor` chấm sai: ghi "not fixed" trong chứng từ 17/10.
   - Bước dựng cây qua proxy (14/10) chưa xác minh.
7. Gần như mọi phép đo dùng dữ liệu tổng hợp/demo, chưa phải khách hàng hay nhân viên thật.

## Thêm báo cáo mới

Khi thêm file đo vào `eval/results/` hoặc `docs/`, thêm một dòng vào đúng mục bên trên
(file · ngày đo · 1–2 con số chính). Nếu số đó trả lời một câu hỏi hay gặp, thêm vào bảng **Tra nhanh**.
