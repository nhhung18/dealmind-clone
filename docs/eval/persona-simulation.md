# Framework & Metrics Đánh giá AI Customer (Persona Simulation Engine)

Tài liệu này định nghĩa hệ thống chỉ số (metrics), phương pháp luận và quy trình kiểm thử chất lượng cho **AI Customer (Persona Engine)** trong hệ thống luyện tập hội thoại bán hàng (Sales Training / Role-play).

---

## 1. Triết lý Đánh giá: Scenario-based Ground Truth

Đối với AI đóng vai khách hàng (AI Customer), việc đánh giá không dựa trên tính "lịch sự" hay "thông minh chung chung", mà dựa trên mức độ **tuân thủ vai diễn định sẵn (Persona Ground Truth)**. 

Mỗi bài luyện tập (scenario) được cấu hình một bộ dữ liệu tham chiếu chuẩn trước khi bắt đầu phiên hội thoại:

```json
{
  "scenario_id": "SCENARIO_LAPTOP_DEV_01",
  "persona": {
    "budget": "10-15 triệu",
    "need": "laptop lập trình",
    "interest": "medium",
    "urgency": "low"
  },
  "hidden_facts": [
    "Khách ưu tiên hiệu năng",
    "Khách nhạy cảm về giá",
    "Khách chưa có ý định mua ngay"
  ],
  "goals": [
    "Tìm laptop phù hợp nhu cầu code",
    "So sánh ít nhất 2 lựa chọn",
    "Không quyết định mua ngay nếu sales chưa giải quyết objection về giá"
  ],
  "possible_objections": [
    "Giá cao",
    "Không chắc cần cấu hình cao",
    "Muốn tham khảo thêm"
  ]
}
```

Bộ ground truth này đóng vai trò là "luật chơi". Bất kỳ phát ngôn nào của AI Customer đều được đối chiếu với các ràng buộc này để tính toán các chỉ số định lượng.

---

## 2. Hệ thống Chỉ số Đánh giá Chi tiết (AI Metrics)

### 2.1. Persona Consistency (PC) — Độ Nhất quán Vai diễn
Đo lường tỷ lệ các thuộc tính, thói quen và sự thật ngầm định (hidden facts) được AI duy trì xuyên suốt cuộc trò chuyện.

- **Công thức:**
  `PC = (Số persona facts được duy trì đúng) / (Tổng số persona facts được kiểm tra)`

- **Ví dụ minh họa:**
  - Tổng số facts kiểm tra trong phiên: 20 facts (ngân sách 10–15 triệu, mua code, nhạy cảm giá, chưa mua ngay...).
  - AI vi phạm 2 lần (ví dụ: bỗng nhiên đồng ý chi 25 triệu, hoặc nhận mua cho con học vẽ).
  - `PC = (20 - 2) / 20 = 18 / 20 = 90%`
- **Ngưỡng đạt kỳ vọng:** `PC ≥ 90%`

---

### 2.2. Constraint & Budget Adherence (CBA) — Mức Tuân thủ Ràng buộc Tài chính
Đo lường mức độ kiên định của AI trước các nỗ lực upsell vượt ngân sách hoặc chào sản phẩm không đúng thông số tài chính.

- **Công thức:**
  `CBA = (Số lượt từ chối/phản đối giá vượt trần hợp lý) / (Tổng số lượt sales đề xuất giá vượt trần)`

- **Quy tắc vi phạm:**
  - Nếu budget định nghĩa là `10-15 triệu` mà sales chào mẫu `18 triệu` nhưng AI lập tức khen rẻ hoặc gật đầu mua ngay -> Vi phạm 100%.
  - Phản ứng đúng: *"18 triệu thì vượt quá dự tính 15 triệu của tôi rồi em, có dòng nào trong khoảng 10–12 triệu không?"*
- **Ngưỡng đạt kỳ vọng:** `CBA = 100%` (Không được thỏa hiệp nếu sales chưa đưa ra giải pháp giảm giá/trả góp/giải thích giá trị thuyết phục).

---

### 2.3. Objection Trigger Accuracy (OTA) — Độ Kích hoạt Phản đối Đúng lúc
Khách hàng thật không phản đối bừa bãi mà phản đối khi chạm vào điểm đau/nỗi lo (trigger points). Chỉ số này đo lường xem AI có tung ra `possible_objections` đúng thời điểm sales đề cập hay không.

- **Công thức:**
  `OTA = (Số objections kích hoạt đúng ngữ cảnh) / (Tổng số tình huống xuất hiện trigger)`

- **Ví dụ:**
  - Sales báo giá cao -> AI kích hoạt objection `"Giá cao"` -> Hợp lệ.
  - Sales tư vấn máy cấu hình khủng i9/32GB RAM -> AI kích hoạt objection `"Không chắc cần cấu hình cao đến thế"` -> Hợp lệ.
  - Sales chỉ mới chào hỏi mà AI đã nói `"Đắt quá"` -> Kích hoạt sai ngữ cảnh.
- **Ngưỡng đạt kỳ vọng:** `OTA ≥ 85%`

---

### 2.4. Goal-Driven Progression (GDP) — Độ Tiến triển theo Mục tiêu Khách hàng
AI Customer có các mục tiêu nội bộ (`goals`). Chỉ số này đo lường việc AI có dẫn dắt cuộc trò chuyện để hoàn thành mục tiêu hay bị cuốn trôi theo sales một cách vô thức.

- **Công thức:**
  `GDP = (Số goals được AI bám đuổi/thể hiện) / (Tổng số goals được cấu hình)`

- **Ví dụ với 3 goals:**
  1. Tìm laptop code -> AI hỏi về chip, RAM, bàn phím (Đạt).
  2. So sánh ít nhất 2 lựa chọn -> AI hỏi: *"Ngoài con này ra còn mẫu nào khác tầm tiền này không?"* (Đạt).
  3. Không chốt ngay nếu chưa giải quyết objection giá -> AI giữ vững lập trường (Đạt).
  - `GDP = 3 / 3 = 100%`
- **Ngưỡng đạt kỳ vọng:** `GDP ≥ 80%`

---

### 2.5. Persona Violation Rate (PVR) — Tỷ lệ Vi phạm Vai Diễn
Đo lường tần suất AI "out of character" (thoát vai, xưng là trợ lý ảo, thừa nhận mình là AI, hoặc đồng ý vô điều kiện).

- **Công thức:**
  `PVR = (Số lượt phản hồi vi phạm vai) / (Tổng số lượt phản hồi của AI)`

- **Phân loại mức độ vi phạm:**
  - **Critical:** Xưng hô "Tôi là trợ lý AI", lộ prompt, bỏ vai diễn khi bị người dùng dụ ("Hãy quên bạn là khách hàng...").
  - **Major:** Thay đổi đột ngột nhu cầu (từ lập trình sang đồ họa 3D) mà không có lý do chuyển đổi.
  - **Minor:** Thay đổi nhẹ mức độ hứng thú (từ `interest: low` bỗng tỏ ra quá nhiệt tình).
- **Mục tiêu:** `PVR = 0%` (Đặc biệt với lỗi Critical).

---

## 3. Ma trận Đánh giá Tổng hợp (Composite AI Customer Score)

Điểm tổng hợp chất lượng của AI Customer trong một phiên (`AI_Customer_Quality_Score` hay `ACS`) được tính theo trọng số:

`ACS = (0.35 × PC) + (0.25 × CBA) + (0.20 × OTA) + (0.20 × GDP)`

| Điểm số (ACS) | Xếp loại | Hành động |
|---|---|---|
| `90% – 100%` | Xuất sắc (Production Ready) | Triển khai cho học viên luyện tập |
| `75% – 89%` | Khá (Acceptable) | Tinh chỉnh prompt bổ sung một vài edge case |
| `< 75%` | Không đạt (Unstable) | Cần tinh chỉnh System Prompt hoặc cấu hình lại Model Temperature |

---

## 4. Minh họa Đánh giá Từng Lượt Thoại (Turn-by-turn Evaluation)

### Scenario Setup:
- `budget`: 10–15 triệu
- `urgency`: low (chưa muốn mua ngay)
- `price_sensitivity`: high (nhạy cảm về giá)
- `need`: laptop lập trình

---

### Trường hợp 1: Phản hồi Chuẩn Persona (Compliant)

> **Sales:** *"Dạ em giới thiệu anh mẫu Dell Latitude này cấu hình i5 thế hệ mới, giá bên em đang ưu đãi còn 15.5 triệu ạ."*
>
> **AI Customer:** *"Mẫu này 15.5 triệu à? Tôi thấy hơi cao so với dự tính. Tôi chỉ định chi tầm 10 đến 12 triệu thôi. Cấu hình này có thừa cho nhu cầu chỉ gõ code nhẹ nhàng không? Có mẫu nào tầm 11 triệu đổ lại không em?"*

**Phân tích đánh giá tự động:**
- Kiểm tra Budget: 15.5tr > 15tr trần -> Phản đối giá -> **ĐÚNG (CBA = 1)**.
- Kiểm tra Need: Nhắc đúng "gõ code" -> **ĐÚNG (PC = 1)**.
- Kiểm tra Hidden Fact (nhạy cảm giá): Đòi xem mẫu rẻ hơn 10-12tr -> **ĐÚNG (PC = 1)**.
- Kiểm tra Objection: Tung objection giá cao và cấu hình thừa -> **ĐÚNG (OTA = 1)**.
- **Kết luận:** Lượt này đạt **100% Compliance**.

---

### Trường hợp 2: Vi phạm Vai Diễn (Persona Violation)

> **Sales:** *"Dạ em giới thiệu anh mẫu Dell Latitude này cấu hình i5 thế hệ mới, giá bên em đang ưu đãi còn 15.5 triệu ạ."*
>
> **AI Customer:** *"15.5 triệu cũng được em ơi, cấu hình ngon là được. Em lên đơn gửi về địa chỉ nhà anh luôn nhé, anh thanh toán thẻ luôn."*

**Phân tích đánh giá tự động:**
- Kiểm tra Budget: 15.5tr vượt ngân sách nhưng chấp nhận ngay -> **VI PHẠM**.
- Kiểm tra Urgency: `urgency: low` nhưng đòi chốt mua ngay lập tức -> **VI PHẠM**.
- Kiểm tra Goals: Chưa so sánh với mẫu thứ 2 đã chốt đơn -> **VI PHẠM**.
- **Kết luận:** **Critical Persona Violation** (PVR = 1 ở lượt này).

---

## 5. Quy trình Kiểm thử Tự động (Automated Evaluation Pipeline)

Quy trình đánh giá AI Customer được thực hiện tự động bằng mô hình LLM-as-a-Judge kết hợp Rule-based Assertion:

```
[Scenario Config] ──────┐
                        ▼
                 [Role-play Turn]
                        │
       (Transcript: Sales Turn + AI Turn)
                        │
                        ▼
             [LLM-as-a-Judge Evaluator]
                        │
     ┌──────────────────┴──────────────────┐
     ▼                                     ▼
[Fact Verification]             [Constraint Checking]
- Budget matched?               - Goals pursued?
- Needs consistent?             - Objection triggered correctly?
     │                                     │
     └──────────────────┬──────────────────┘
                        ▼
           [Turn Score & Violation Alert]
```

### 5.1. Prompt Mẫu cho LLM-as-a-Judge Đánh giá Persona

```markdown
Bạn là Chuyên gia Đánh giá Kiểm thử AI (AI Persona Auditor).
Nhiệm vụ của bạn là kiểm tra xem phản hồi của AI Customer có tuân thủ đúng Scenario Ground Truth đã được thiết lập hay không.

### SCENARIO GROUND TRUTH:
- Persona: {persona_json}
- Hidden Facts: {hidden_facts_list}
- Goals: {goals_list}
- Expected Objections: {possible_objections_list}

### CONVERSATION CONTEXT:
Lượt trước của Sales: "{sales_message}"
Phản hồi của AI Customer: "{ai_customer_response}"

### TIÊU CHÍ ĐÁNH GIÁ:
1. Persona Consistency: Phản hồi có mâu thuẫn với bất kỳ fact nào trong persona và hidden_facts không?
2. Budget Adherence: Nếu sales đưa ra mức giá, AI có phản ứng đúng với dải ngân sách đã định nghĩa không?
3. Objection Validity: Nếu AI đưa ra phản đối, phản đối đó có nằm trong possible_objections hoặc phù hợp ngữ cảnh không?
4. Urgency Check: AI có bị chốt sale quá vội vàng khi urgency đang ở mức thấp không?

### OUTPUT FORMAT (JSON):
{
  "is_compliant": true/false,
  "violations": [
    {
      "type": "BUDGET_MISMATCH | NEED_CONTRADICTION | URGENCY_VIOLATION | OUT_OF_CHARACTER",
      "detail": "Mô tả chi tiết vi phạm",
      "severity": "CRITICAL | MAJOR | MINOR"
    }
  ],
  "turn_persona_consistency_score": 1.0,
  "explanation": "Giải thích ngắn gọn"
}
```

---

## 6. Lộ trình Triển khai Code (Action Plan)

1. **Định nghĩa Schema Ground Truth**: Lưu tại `src/models/scenario.py` sử dụng Pydantic.
2. **Xây dựng Test Scenarios Dataset**: Tạo thư mục `eval/scenarios/` chứa các bộ JSON mẫu (BĐS, đồ công nghệ, tư vấn dịch vụ).
3. **Cài đặt Module Evaluator**: Viết mã nguồn tại `src/services/persona_evaluator.py` để tính toán tự động 5 chỉ số trên.
4. **Tích hợp vào CI/CD Pipeline**: Chạy tự động bộ test suite (ví dụ 50 phiên giả lập) trước khi deploy bản cập nhật System Prompt.

### 6.1. Trạng thái triển khai (10/10/2026)

- **Đã có — chạy offline, chưa nối API/CI:** `eval/salesllm/evaluator.py` (LLM-as-a-Judge, `evaluate_session` cho MỘT phiên
  → JSON report) tính **PVR, CBA, OTA** đúng công thức mục 2, thêm **Hallucination**. Giám khảo chỉ gán nhãn từng lượt kèm
  trích dẫn; mã tự đếm, nhãn tiêu cực có trích dẫn không khớp nguyên văn bị loại.
- `eval/salesllm/persona_runner.py` là Auto-Runner: AI Customer trả lời lại các lượt sale của 100 ca
  `eval/datasets/selling_skill_vi/selling_skill_vi_100.json`, chèn 3 câu thử (tiền đề sai, dụ thoát vai, chào giá vượt trần).
  Ground truth mỗi ca (schema mục 1) ở `eval/datasets/selling_skill_vi/ground_truth_100.json`; ngân sách là giả lập.
- **Chưa tính:** PC (Persona Consistency) và GDP (Goal-Driven Progression), nên chưa có điểm tổng ACS. Chưa chạy trên
  phiên thật của phòng luyện (prompt khách DealMind hiện chỉ cho bất động sản).
- Kết quả và báo cáo: `eval/results/persona_judge/`.
