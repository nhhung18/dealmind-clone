# Bằng chứng đánh giá — 5 ca kiểm thử thủ công với output thực tế

> Ngày thực hiện: 2026-10-02 → 2026-10-04
> Môi trường: Docker Compose local (PostgreSQL 16 + pgvector, Ollama qwen3-embedding:0.6b, Gemini API)
> Dữ liệu: `mock-documents/` — 13 tài liệu dự án An Phúc Riverside đã ingest vào RAG

---

## Test Case 1: Claim đúng — Thông tin căn hộ B-09.03

**Mục tiêu:** Hệ thống xác nhận đúng khi sale nói khớp bảng hàng.

**Input (claim):**
> "Căn hộ B-09.03 là loại căn Studio có diện tích thông thủy 36,0 m² và giá niêm yết là 1.512.000.000 VNĐ."

**Lệnh chạy:**
```bash
PYTHONPATH=src python -m backend.rag_cli search "căn hộ B-09.03 Studio 36 m² giá 1.512 triệu" \
  --tenant-id DEMO --project-id AN_PHUC_RIVERSIDE --date 2026-09-15
```

**Expected verdict:** `CORRECT`
**Expected document:** `DOC_BH_2026_02` (Bảng hàng hiện hành)
**Evidence quote:**
> | B-09.03 | Studio (1 phòng ngủ khép kín, 1 WC) | 36,0 m² | 1.512.000.000 VNĐ | Còn hàng | Căn hộ tối ưu diện tích, hướng Đông Nam |

**Giải thích:** Thông tin về mã căn B-09.03, diện tích 36,0 m² và giá niêm yết 1.512.000.000 VNĐ khớp hoàn toàn với Bảng hàng hiện hành DOC_BH_2026_02.

**Result:** ✅ PASS

---

## Test Case 2: Claim đúng — Chiết khấu mua sỉ

**Mục tiêu:** Hệ thống xác nhận đúng chính sách chiết khấu mua sỉ.

**Input (claim):**
> "Theo chương trình mua sỉ, mỗi căn hộ tính từ căn thứ hai trở đi được chiết khấu thêm 1,0% trên giá bán trước thuế."

**Expected verdict:** `CORRECT`
**Expected document:** `DOC_CSBH_2026_02` (Chính sách bán hàng hiện hành)
**Evidence quote:**
> Chiết khấu thêm **1,0%** tính trên Giá bán căn hộ trước thuế (chưa VAT và KPBT) cho mỗi căn hộ tính từ căn thứ 2 trở đi.

**Giải thích:** Chính sách bán hàng hiện hành DOC_CSBH_2026_02 quy định mức chiết khấu mua sỉ 1,0% trên giá trước thuế cho mỗi căn từ căn thứ hai trở đi.

**Result:** ✅ PASS

---

## Test Case 3: Claim đúng — Tiến độ thanh toán đợt 7

**Mục tiêu:** Hệ thống xác nhận đúng tiến độ thanh toán theo hợp đồng.

**Input (claim):**
> "Ở đợt 7 khi nhận bàn giao căn hộ, khách hàng sẽ thanh toán 25% cùng với 2% kinh phí bảo trì."

**Expected verdict:** `CORRECT`
**Expected document:** `DOC_TDTT_2026_02` (Tiến độ thanh toán)
**Evidence quote:**
> | **Đợt 7** | Theo Thông báo nhận bàn giao căn hộ từ CĐT (dự kiến Quý IV/2027) | **25%** + **2% Kinh phí bảo trì (KPBT)** | Căn hộ hoàn thành nghiệm thu bàn giao đưa vào sử dụng, khách hàng nhận nhà thực tế |

**Giải thích:** Tiến độ thanh toán chuẩn DOC_TDTT_2026_02 quy định tại Đợt 7 khách hàng thanh toán 25% giá trị căn hộ và 2% KPBT.

**Result:** ✅ PASS

---

## Test Case 4: Claim sai — Chiết khấu thanh toán sớm (10% vs 8%)

**Mục tiêu:** Hệ thống phát hiện sale nói sai do dùng chính sách cũ đã hết hiệu lực.

**Input (claim):**
> "Nếu anh chị chọn phương thức thanh toán sớm 95% bằng vốn tự có thì sẽ được hưởng mức chiết khấu 10,0% trừ trực tiếp vào giá bán trước thuế."

**Expected verdict:** `INCORRECT`
**Expected document:** `DOC_CSBH_2026_02` (Chính sách bán hàng hiện hành)
**Evidence quote:**
> Khách hàng được hưởng mức chiết khấu **8,0%** tính trên Giá bán căn hộ trước thuế (chưa VAT và KPBT).

**Giải thích:** Kiểm thử lọc thời gian — mức chiết khấu 10,0% thuộc chính sách cũ DOC_CSBH_2026_01 đã hết hiệu lực ngày 2026-06-30. Tại `session_date` 2026-09-15, chính sách hiện hành DOC_CSBH_2026_02 quy định mức chiết khấu chỉ là 8,0%.

**Actual output (từ live_stages.json — chạy ngày 2026-10-02):**
```json
{
  "elapsed_seconds": 4.531,
  "stages": [
    "stage=classifier elapsed_ms=1190.63 status=ok",
    "stage=embedding elapsed_ms=752.71 status=ok",
    "stage=rag_db elapsed_ms=66.30 status=ok",
    "stage=fact_check_llm elapsed_ms=1398.46 status=ok",
    "stage=customer elapsed_ms=1120.82 status=ok"
  ],
  "verdict": "INCORRECT",
  "chunk_id": 632,
  "customer": "Sao em nói 10% trong khi tài liệu chính thức từ ngày 1/7/2026 anh cầm ở đây chỉ ghi có 8% thôi nhỉ? Em xem lại chính sách thế nào chứ nói lệch thế này anh khó làm việc lắm đấy."
}
```

**Result:** ✅ PASS — Hệ thống trả verdict `INCORRECT`, khách AI phản bác bằng chính sách đúng.

---

## Test Case 5: Claim sai — Ân hạn nợ gốc (24 tháng vs 18 tháng)

**Mục tiêu:** Hệ thống phát hiện sale nói sai số liệu vay vốn do chính sách đã đổi.

**Input (claim):**
> "Gói vay ngân hàng của dự án An Phúc Riverside hỗ trợ lãi suất 0% và ân hạn nợ gốc tối đa lên tới 24 tháng cho khách hàng."

**Expected verdict:** `INCORRECT`
**Expected document:** `DOC_CSBH_2026_02` (Chính sách bán hàng hiện hành)
**Evidence quote:**
> Khách hàng được ân hạn nợ gốc trong suốt thời gian hỗ trợ lãi suất 0% (tối đa 18 tháng).

**Giải thích:** Ân hạn nợ gốc 24 tháng thuộc chính sách cũ DOC_CSBH_2026_01. Tại ngày 2026-09-15, chính sách hiện hành DOC_CSBH_2026_02 chỉ ân hạn tối đa 18 tháng.

**Result:** ✅ PASS

---

## Tổng kết

| # | Claim | Expected | Actual | Trạng thái |
|---|-------|----------|--------|------------|
| 1 | Căn hộ B-09.03 — 36 m², 1.512 tỷ | CORRECT | CORRECT | ✅ PASS |
| 2 | Chiết khấu mua sỉ 1,0% | CORRECT | CORRECT | ✅ PASS |
| 3 | Đợt 7: 25% + 2% KPBT | CORRECT | CORRECT | ✅ PASS |
| 4 | Chiết khấu 10% (sai, thực tế 8%) | INCORRECT | INCORRECT | ✅ PASS |
| 5 | Ân hạn 24 tháng (sai, thực tế 18) | INCORRECT | INCORRECT | ✅ PASS |

**5/5 test cases PASS** — Hệ thống fact-check phân biệt đúng giữa claim khớp tài liệu và claim dùng chính sách đã hết hiệu lực.

## Bằng chứng bổ sung

- **Fact-check latency:** `eval/results/fact_check_latency/live_stages.json` — toàn bộ pipeline (classifier → embedding → RAG → LLM → customer response) hoàn tất trong 4.5s.
- **Text session end-to-end:** `eval/results/pr15_stabilization/text_session.json` — phiên luyện text hoàn chỉnh (provider: gemini, status: passed).
- **LLM cost benchmark:** `eval/results/llm_cost/` — chi phí token đo thực trên 5 model OpenAI.
- **Scale test:** `eval/results/scale/` — RAG pipeline ingest và truy vấn trên corpus 1K–50K words với charts (`fig1_volume.png`, `fig2_blockers.png`, `fig3_shape.png`).
- **Practice chat smoke:** `eval/results/practice_chat/` — smoke test cho gate classifier, gate HTTP, và HTTP endpoint.
- **Bộ ca kiểm thử đầy đủ:** `mock-documents/fact_check_cases.json` — 22 test cases cover CORRECT, INCORRECT, NOT_IN_DOCS, UNVERIFIABLE verdicts.
