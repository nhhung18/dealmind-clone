# Scale test — dựng cây kịch bản khi tài liệu lớn dần

Đo tầng 1 (offline build) của agent kịch bản khi khối lượng tài liệu đầu vào tăng từ 1.000 lên 50.000 từ:
trích claim → code dựng cấu trúc cây → AI viết hội thoại ngắn theo lô → cổng đo 19 chỉ số.
Code: [`eval_scale.py`](eval_scale.py) (chạy và ghi CSV), [`analyze_scale.py`](analyze_scale.py)
(biểu đồ và bảng tổng hợp).

Từ 2026-10-18, phạm vi intent được lưu trong cây và phụ thuộc claim hợp lệ. Mỗi lô tối đa 4 intent;
chỉ hội thoại không hợp lệ được thử lại tối đa `SCENARIO_MAX_REPAIRS` vòng. Nếu AI lỗi, dùng hội thoại
chuẩn và vẫn kiểm đủ 19 chỉ số; cây không qua cổng không được trả thành công. `attempts` giữ tổng hợp
theo vòng và thêm chi tiết `batches`. Không so trực tiếp số vòng/token với kết quả cũ dùng AI viết lại
toàn bộ đồ thị; các báo cáo lịch sử bên dưới mô tả thuật toán tại thời điểm đo.

## 1 · Câu hỏi cần trả lời

| Nhóm | Câu hỏi | Cột trong CSV |
|---|---|---|
| Đầu vào → đầu ra | Số claim, số nút có tăng theo số từ không? Claim / 1.000 từ có giữ được không? | `words`, `chars`, `chunks`, `claims`, `claims_per_1k_words`, `nodes`, `edges` |
| Hình dáng cây | Phân nhánh (A2) và độ sâu tối thiểu (A9) có lệch khỏi ngưỡng khi nhồi dữ liệu? | `A2_branching`, `A9_min_depth`, `A3_max_depth` |
| Cây phình to | Nhánh anh em có giống nhau hơn (A6)? Nội dung nút có trùng hơn (C5)? | `A6_sibling_jaccard`, `C5_redundancy` |
| Dữ kiện bị bỏ rơi | Cây có dùng hết claim không, hay trích ra rồi bỏ đó? *(cổng đo không đo chỉ số này)* | `claims_used`, `claim_use_rate` |
| Tự sửa | Lỗi chặn ở lần sinh đầu so với sau sửa; cần 0, 1 hay 2 vòng để về 0 lỗi | `blockers_first`, `blockers_final`, `rounds_to_zero`, `repair_rounds` |
| Rớt cổng | Bao nhiêu ca hết 2 vòng vẫn còn lỗi chặn; lỗi nào gỡ không được (A8, A10, B1, C1) | `dropped`, `first_A8` … `final_C1`, `final_blockers_by_metric` |
| Giới hạn model | Lượt dựng cây có trả JSON hỏng / bị cắt vì chạm trần token ra không | `json_truncated`, `extract_warnings` |
| Chi phí, thời gian | Token vào/ra/suy nghĩ, USD, thời gian từ lúc nạp tài liệu tới khi có cây | `*_tokens`, `*_cost_usd`, `extract_s`, `build_s`, `total_s` |

## 2 · Kịch bản kiểm thử

**Biến độc lập:** số từ của hồ sơ dự án — 7 bậc 1K · 2,5K · 5K · 10K · 20K · 35K · 50K.

**Giữ cố định trong một lượt đo** (ghi vào mỗi dòng CSV để so sánh giữa các lượt): nhà cung cấp và model
từng vai, độ dài phần khi chia tài liệu (`SCENARIO_CHUNK_CHARS`, mặc định 3.500 ký tự), số vòng sửa
(`SCENARIO_MAX_REPAIRS`, mặc định 2), taxonomy đầu vào 10 nhóm phản đối (cây lưu phạm vi thực tế),
`temperature=0` + `seed`.

**Dữ liệu** — `python eval/scale/eval_scale.py corpus` dựng 7 file vào `corpus/`, cùng tham số luôn ra cùng nội dung:

- Nguồn là 4 tài liệu hiện hành trong `mock-documents/` (bảng hàng, chính sách bán hàng, pháp lý và tiến độ,
  tiến độ thanh toán — khoảng 3.100 từ). Mục của 4 tài liệu xếp xen kẽ để bậc nhỏ vẫn có đủ loại dữ kiện.
- **Từ bậc 5K trở lên là dữ liệu tổng hợp**: hết tài liệu thật thì nối «biến thể phân khu» của chính các mục
  đó — đổi mã tòa/mã căn, giá (+4% mỗi phân khu), tỷ lệ ưu đãi ≤ 20%, mã văn bản; giữ nguyên ngày tháng và
  tỷ lệ luật định (VAT 10%, kinh phí bảo trì 2%). Con số đổi nên trích dẫn khác nhau, bậc lớn chứa dữ kiện
  mới chứ không lặp nguyên văn. Tỷ lệ tổng hợp mỗi bậc nằm ở `corpus/manifest.json` và cột `synthetic_share`.
- Bậc lớn chứa trọn bậc nhỏ (5K = 2,5K + phần thêm), nên khác biệt giữa hai bậc chỉ do khối lượng.
- Giới hạn: hồ sơ thật lớn có nhiều loại văn bản hơn (FAQ, hợp đồng mẫu, quy chế) và nhiều câu chữ lặp lại;
  dữ liệu tổng hợp ở đây đồng dạng hơn — kết quả bậc lớn nên đọc là *cận trên của độ trùng lặp*.

**Một ca đo** = một file × một lần: trích claim (song song 4 phần) → duyệt hết claim (cổng duyệt của lead
không thuộc bài đo) → dựng cây → ghi một dòng CSV và một file JSON chi tiết (từng vòng sửa, lỗi chặn theo
chỉ số, 19 chỉ số cuối, cây cuối) vào `eval/results/scale/runs/`. Một ca lỗi (timeout, hết hạn mức) ghi vào
cột `error`, các ca sau vẫn chạy.

**Số lần lặp:** LLM vẫn dao động giữa các lần dù có `seed`. Số liệu để báo cáo nên chạy `--repeats 3`; biểu đồ
vẽ trung bình kèm dải min–max khi có nhiều lần.

**Tiêu chí đề xuất** (để nhóm thống nhất, chưa phải ngưỡng chính thức):

| Tiêu chí | Đề xuất |
|---|---|
| Tỷ lệ rớt cổng tới bậc 10K | ≤ 10% số ca |
| Lượt dựng cây bị cắt JSON tới bậc 20K | 0 |
| Tỷ lệ claim được nút dùng | ≥ 60% |
| A2 / A9 | trong ngưỡng cổng đo (2–5 / ≥ 4) ở mọi bậc |
| Thời gian một hồ sơ 10K từ | ≤ 5 phút |

## 3 · Cách chạy

```bash
pip install -r eval/scale/requirements.txt                     # pandas, matplotlib — chỉ cho phần phân tích
python eval/scale/eval_scale.py corpus                         # dựng 7 bậc vào eval/scale/corpus/
python eval/scale/eval_scale.py run --dry-run                  # số lời gọi từng bậc, không gọi model
PYTHONPATH=src python eval/scale/eval_scale.py run --max-words 10500          # GỌI API THẬT
PYTHONPATH=src python eval/scale/eval_scale.py run --min-words 10500          # đo tiếp các bậc lớn
python eval/scale/analyze_scale.py                             # 3 biểu đồ + scale_summary.md
```

- Model theo cấu hình hiện tại (`LLM_PROVIDER`, `SCENARIO_EXTRACT_MODEL`, `SCENARIO_BUILD_MODEL`). Đo Gemini
  Flash-Lite: đặt `LLM_PROVIDER=gemini` + `GEMINI_API_KEY` cho tiến trình đo, ghi ra CSV khác bằng `--out`.
- Đo thư mục tài liệu thật của dự án khác: `--input-dir <thư mục>` (đọc `.md`, `.txt`).
- Chi phí chỉ tính được cho model có giá trong `eval/llm_cost.py` (`PRICES`); model khác để trống cột USD.
- CSV đổi cột giữa các phiên bản script thì script từ chối ghi lẫn — dùng `--out` file mới.

## 4 · Kết quả lần đo đầu (02/10/2026)

`gpt-5.6-terra` cho cả trích lẫn dựng · 1 lần/bậc · 4 bậc tới 10K từ · tổng **$1,19**, khoảng 6,5 phút.
Bảng đầy đủ: [`eval/results/scale/scale_summary.md`](../results/scale/scale_summary.md), biểu đồ cùng thư mục.

| Bậc | Claim | Nút | Claim được nút dùng | A2 | A9 | A6 / C5 | Lỗi chặn | Chi phí | Thời gian |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1K (thật) | 23 | 24 | 65% | 1,86 | 5 | 0,36 / 0,39 | 0 → 0 | $0,18 | 91 s |
| 2,7K (thật) | 68 | 27 | 41% | 1,76 | 5 | 0,27 / 0,37 | 0 → 0 | $0,19 | 82 s |
| 5K (38% tổng hợp) | 102 | 22 | 24% | 2,15 | 5 | 0,24 / 0,31 | 0 → 0 | $0,29 | 87 s |
| 10K (69% tổng hợp) | 205 | 24 | 13% | 1,91 | 5 | 0,25 / 0,31 | 0 → 0 | $0,53 | 125 s |

1. **Claim tăng tuyến tính, cây thì không.** Khoảng 20–25 claim / 1.000 từ ở mọi bậc, nhưng cây luôn ~24 nút,
   ~42 nhánh. Model định cỡ cây theo taxonomy 10 nhóm phản đối và 5 giai đoạn, không theo số dữ kiện.
2. **Cổng đo báo «đạt» trong khi 87% dữ kiện bị bỏ.** Cả 4 bậc 0 lỗi chặn ngay lần sinh đầu, không cần sửa vòng
   nào. B1 chỉ kiểm mỗi nút trả lời có tham chiếu *ít nhất một* claim, nên không chỉ số nào bắt được việc tỷ lệ
   claim được dùng tụt 65% → 13%. Không phải do chạm trần token: lượt dựng cây ra 5,9K–8,6K token, trần là 16K.
3. **Không có hiện tượng «cây phình to»** ở kiến trúc này — ngược lại, A6 và C5 giảm nhẹ vì cây không lớn thêm.
   Rủi ro thật là *cây bão hoà*, không phải cây phình.
4. **A2 dưới ngưỡng 2,0 ở 3/4 bậc** (1,76–1,91) mà cổng vẫn cho qua: A2 chỉ sinh lỗi khi một nút có > 5 nhánh.
   Ngưỡng 2–5 không khớp thiết kế «gốc hẹp, sâu» (nút ghi nhận/giằng co thường có 1 nhánh con).
5. **Bước trích dao động mạnh giữa các lần:** cùng file 1K từ ra 42, 23 rồi 29 claim qua 3 lần chạy (model suy
   nghĩ, `seed` không bảo đảm tái lập) — cần `--repeats 3` trước khi kết luận xu hướng.
6. **Khử trùng theo trích dẫn làm mất claim khác nhau.** Đo lại riêng file 1K: model trích 6 claim «Căn A-05.02
   còn hàng», «Căn B-06.08 còn hàng»… cùng trích dẫn `còn hàng` → giữ 1, bỏ 5. Trích dẫn ngắn như vậy vẫn qua chốt
   «nguyên văn» dù không chứng minh được căn nào còn hàng.

## 5 · Điểm gãy dự đoán khi dữ liệu tăng đột biến

Bậc 20K–50K **chưa đo** (ước tính: $0,85 / $1,47 / $2,10 cho riêng bước trích ở 20K / 35K / 50K với `terra`,
tổng 3 bậc khoảng $5 và 15 phút). Các dự đoán dưới đây suy từ số đo trên và từ code hiện tại.

| # | Điểm gãy | Cơ chế (code) | Dấu hiệu trong CSV | Bậc dự kiến |
|---|---|---|---|---|
| 1 | **Cây bão hoà, dữ kiện bị bỏ âm thầm** | Prompt dựng cây đưa *toàn bộ* claim vào một lời gọi; cây ~24 nút cố định | `claim_use_rate` ~6% ở 20K, ~2–3% ở 50K (ngoại suy 26 claim dùng / 400–1.000 claim) | đã thấy từ 2,5K |
| 2 | **Một phần lỗi = mất cả tài liệu** | `extract_claims` chạy `pool.map` không bắt lỗi từng phần: một 429/timeout làm hỏng cả bước trích (đã kiểm bằng client giả), các lời gọi khác vẫn tính tiền | cột `error`, `extract_s` cao bất thường | xác suất ≈ 1 − (1 − p)^số_phần: p = 1% → 13% ở 10K, 51% ở 50K |
| 3 | **Hạn mức gọi (Gemini Flash-Lite gói miễn phí)** | 4 luồng trích song song × 71 phần ở 50K; SDK thử lại 5 lần có giãn cách; `_FallbackClient` chỉ chuyển model khi 503/404, **không** xử lý 429 | `extract_s` tăng mạnh hơn tuyến tính, rồi `RateLimitError` ở cột `error` | 20K trở lên |
| 4 | **Token suy nghĩ ăn ngân sách ra** | Trích: trần 3.000 token + dư 2.048 (Gemini). Bảng giá dày → bị cắt → chia đôi phần (tối đa 2 tầng) → nhiều lời gọi hơn, hoặc cảnh báo «claim có thể chưa đủ» | `extract_warnings` > 0, số lời gọi > `chunks` | bậc có nhiều bảng giá |
| 5 | **Prompt dài, model nhỏ làm sai mã claim** | 1.000 claim ≈ 50K token vào; Flash-Lite dễ «lạc giữa danh sách»: dùng mã không có (B2), bỏ trống tham chiếu (B1), sinh gốc rộng (A8) | `blockers_first` tăng, `first_B1`/`first_A8`, `rounds_to_zero` rỗng | 20K trở lên (Flash-Lite); `gpt-4.1-mini` và `gpt-5.6-luna` đã rớt cổng ngay ở 2,3K ký tự trong `eval/results/llm_cost_report.md` |
| 6 | **Vòng sửa không thấy hết lỗi** | `_findings_block` chỉ đưa 60 lỗi đầu vào prompt sửa; prompt sửa = prompt gốc + cả cây JSON + lỗi | `blockers_final` không giảm dù `repair_rounds` = 2 | khi lỗi chặn > 60 |
| 7 | **Kết quả không tái lập** | Gemini không nhận `seed`; dòng GPT-5.x có suy nghĩ cũng dao động (mục 4.5) | dải min–max rộng trên biểu đồ khi `--repeats 3` | mọi bậc |

**Đề xuất xử lý** (chưa làm — cần nhóm quyết):

1. Thêm chỉ số cổng đo **độ phủ claim** (claim được ít nhất một nút dùng / tổng claim, tính riêng từng nhóm
   giá · pháp lý · thanh toán…), mức cảnh báo khi < 60%.
2. Dựng cây theo nhóm: gom claim theo `category` (và theo tòa/phân khu) rồi cho nút tham chiếu *nhóm* claim,
   thay vì nhồi mọi claim vào một prompt — prompt không lớn theo tài liệu, độ phủ không tụt.
3. Khử trùng theo cặp (trích dẫn, nội dung); yêu cầu trích dẫn chứa đủ thực thể phân biệt (mã căn, tên chính sách).
4. Cô lập lỗi từng phần trong `extract_claims` (ghi cảnh báo, giữ claim các phần khác) và cho đặt số luồng song
   song theo hạn mức của model.
5. Đặt lại ngưỡng A2 cho thiết kế gốc hẹp — chỉ tính ở nút nhóm, hoặc hạ cận dưới.
