# AI Agent xây dựng kịch bản — hiện trạng mã nguồn

**Cập nhật:** 29/09/2026 · **Phạm vi:** code trong [`src/scenario/`](../src/scenario/), [`src/api/scenario.py`](../src/api/scenario.py), [`web/scenario/index.html`](../web/scenario/index.html)
**Đọc kèm:** [`ARCH_ScenarioTree.md`](ARCH_ScenarioTree.md) — lý do thiết kế cây, claim, 16 chỉ số. Tài liệu này mô tả **code đang chạy thế nào**.

---

## 1. Tóm tắt

- Agent có **hai chế độ** dùng chung một cây kịch bản:
  - **Dựng cây** (lead): tài liệu → claim → cây **theo giai đoạn** (gốc hẹp, có vòng giằng co) → cổng đo 19 chỉ số → **tự sửa** cho tới khi đạt hoặc hết lượt.
  - **Luyện tập** (sale): AI đóng khách trên **đồ thị chủ đề** (LangGraph). Khách sinh từ **ma trận 36 tổ hợp**, mở lời trước, rẽ nhánh theo câu sale nói và theo tính cách, vặn lại bằng đúng nhánh giằng co của cây.
- **Cây là thư viện nội dung, không còn là đường đi cố định.** Câu chuẩn lead duyệt vẫn là thước chấm, 16 chỉ số vẫn là cổng duyệt. Chỉ cách khách đi qua cây thay đổi: theo chủ đề, không theo cạnh con của một nút.
- **Luyện tập chỉ chạy trên cây qua cổng đo hoặc lead đã duyệt.**
- **Nhà cung cấp LLM mặc định là Gemini** (có hạn mức miễn phí). Đổi về OpenAI bằng một dòng trong `.env`.
- Chạy thật trên Gemini ngày 29/09: 27 claim bám nguyên văn 100%; cây đạt cổng đo sau **1 vòng tự sửa** (7 lỗi chặn → 0); mỗi lượt luyện khoảng 4 giây.

---

## 2. Chế độ 1 · Dựng cây

```mermaid
flowchart LR
    D["Tài liệu dự án"] --> CH["Chia theo tiêu đề<br/>rồi theo đoạn"]
    CH --> X["LLM trích claim<br/>song song từng phần"]
    X -->|hết token| SP["Chia đôi phần đó<br/>trích lại"]
    SP --> X
    X --> V{"Code: trích dẫn<br/>có nguyên văn?"}
    V -->|không| RJ["Loại"]
    V -->|có| DD["Gộp trùng ở ranh giới<br/>đánh số C001…"]
    DD --> G["LLM sinh cây"]
    G --> A["Code dựng ScenarioTree"]
    A --> M{"Cổng đo 16 chỉ số"}
    M -->|còn lỗi chặn, còn lượt| R["LLM sửa cây<br/>nhận đúng danh sách lỗi"]
    R --> A
    M -->|ĐẠT hoặc hết lượt| S[("Lưu cây + báo cáo<br/>bản ít lỗi chặn nhất")]
    classDef llm fill:#e8f1fd,stroke:#2a78d6,color:#0b3a75
    classDef code fill:#fdecec,stroke:#d03b3b,color:#6b1111
    classDef store fill:#f1f3f5,stroke:#6b7280,color:#1f2937
    class X,G,R llm
    class CH,SP,V,DD,A,M code
    class S store
```

Xanh là lời gọi LLM, đỏ là code, xám là file trong kho.

| Bước | Chi tiết | Ở đâu |
|---|---|---|
| Chia tài liệu | Cắt theo tiêu đề (dòng viết hoa, `1.`, `II.`, `#`), mục dài cắt theo đoạn → dòng → từ. Ghép lại đúng bằng văn bản gốc. Mặc định 3.500 ký tự mỗi phần | `generator.chunk_document` |
| Trích claim | Mỗi phần một lời gọi, tối đa 4 lời gọi song song. Model hết token giữa chừng thì phần đó được **chia đôi và trích lại**, thay vì mất claim cuối file | `generator.extract_claims` |
| Kiểm trích dẫn | `source_span` phải có nguyên văn trong **tài liệu gốc**. Trùng ở ranh giới hai phần thì gộp | như trên |
| Sinh cây | Prompt 12 luật, mỗi node có thêm `topic` | `generator.BUILD_SYSTEM` |
| Cổng đo + tự sửa | Đồ thị LangGraph `generate → assemble → gate → repair → assemble…`. Còn lỗi chặn thì đưa **đúng danh sách lỗi** (mã chỉ số, vị trí, mô tả) cùng bảng "cách sửa theo mã lỗi" vào model. Mặc định tối đa 2 vòng sửa. Hết lượt thì giữ **bản ít lỗi chặn nhất** | `generator.build_graph` |
| Lưu | Cây và báo cáo cổng đo lưu **cùng lúc**, cùng phiên bản | `api_build` |

Vì sao cần vòng tự sửa: prompt sinh cây ghi rõ luật mà cây vẫn vi phạm. Lần chạy thật: bản đầu có 26 lỗi chặn, bản sửa có 0 — model sửa được khi được chỉ đúng chỗ sai.

### Hình dáng cây: hẹp ở gốc, sâu theo giai đoạn

Cây cũ **rộng mà nông**: gốc rẽ thẳng 10 rào cản, trả lời một câu là tới chốt (gốc → xử lý → chốt, 3 nút). Sale chỉ phải nói đúng một câu, không có chỗ tập giằng co. Prompt mới ép cây đi qua 5 giai đoạn:

| Giai đoạn | Nút | Luật |
|---|---|---|
| G1 Gốc | `root` | Đúng 3–4 nhánh, mỗi nhánh là một **nhóm mối quan tâm**, không phải rào cản |
| G2 Nhóm | `probe` | `nhom_tai_chinh` · `nhom_vi_tri_tien_ich` · `nhom_phap_ly_tien_do` · `nhom_quyet_dinh`. Mỗi nhóm rẽ 2–3 rào cản của nó ([`generator.STAGE_GROUPS`](../src/scenario/generator.py)) |
| G3 Xử lý | `acknowledge` → `answer`/`reframe` | **Cấm** nối tới nút kết. Đúng 2 nhánh giằng co |
| G4 Giằng co | `answer`/`reframe` | Khách **vặn lại** chính câu trả lời (`van_lai_<mã>`) hoặc **hỏi sâu** sang rào cản liên quan (mã taxonomy khác) |
| G5 Quyết định | `close`/`handoff` | Chỉ tới được sau G4. Các nút G4 trỏ về chung nút kết để cây không phình |

Luật trong prompt không tự thực thi được, nên cổng đo có thêm ba chỉ số, đo bằng code ([`metrics.py`](../src/scenario/metrics.py)):

| | Chỉ số | Ngưỡng | Bắt |
|---|---|---|---|
| A8 | Độ rộng nút gốc | 2–4 nhánh, không nhánh nào là mã taxonomy | Gốc rẽ thẳng ra các rào cản |
| A9 | Độ sâu tối thiểu tới nút kết | ≥ 4 nút trên đường **ngắn nhất** (BFS) | Đường tắt gốc → trả lời → chốt |
| A10 | Giằng co sau rào cản đầu tiên | 0% vi phạm | Nút xử lý rào cản đầu tiên (kể cả nút trả lời ngay sau nút ghi nhận) nối thẳng tới chốt / chuyển người, hoặc không có nhánh giằng co |

Cả ba là lỗi **chặn**, nên vòng tự sửa buộc phải sửa. 16 chỉ số cũ giữ nguyên, trừ một chỗ: **C3** giờ chấp nhận nút chuyển người cách nút pháp lý **2 bước**. Lý do: A10 cấm nút pháp lý đầu tiên nối thẳng tới chuyển người, nên giữ C3 như cũ là tạo ra một cảnh báo lead không bao giờ sửa được.

Trên cây mẫu có cài lỗi (vốn rộng–nông), 16 chỉ số cũ ra đúng như trước: 16 lỗi chặn, 5 cảnh báo. A8–A10 thêm 18 lỗi chặn.

---

## 3. Chế độ 2 · Luyện tập trên đồ thị chủ đề

### 3.1 Đồ thị LangGraph của một lượt

```mermaid
flowchart LR
    ST(["START"]) -->|lượt mở đầu| PO["plan_opening<br/>chủ đề mở lời theo hồ sơ"]
    ST -->|lượt thường| GR["grade<br/>LLM chấm + kiểm bằng code"]
    ST -->|lượt thường| RT["route<br/>semantic router"]
    GR --> PL["policy<br/>code thuần, đọc hồ sơ 3 tầng"]
    RT --> PL
    PO --> CU["customer<br/>chọn 1 cạnh trong chủ đề rồi nói"]
    PL -->|còn tiếp| CU
    PL -->|chốt, không chốt, hết lượt| EN(["END"])
    CU --> EN
    classDef llm fill:#e8f1fd,stroke:#2a78d6,color:#0b3a75
    classDef code fill:#fdecec,stroke:#d03b3b,color:#6b1111
    class GR,RT,CU llm
    class PO,PL code
```

- `grade` và `route` **chạy song song**, vì cùng chỉ cần câu sale.
- `route` là **semantic router**: xếp câu sale vào 9 chủ đề, và cho biết sale có đang chủ động dẫn sang chủ đề nào, có đang chốt không. Router lỗi thì tự chuyển sang phân loại bằng từ khoá, lượt vẫn chạy tiếp.
- `policy` là **code thuần**: quyết định chủ đề và cách nói tiếp theo của khách. Không để model quyết việc này, vì model quyết thì không kiểm được persona có thật sự ảnh hưởng tới luồng hay không.
- `customer` chọn **một cạnh trong chủ đề đó** (tối đa 5 ứng viên), lấy câu mẫu của cạnh làm chất liệu để nói. **Nút đích của cạnh là câu chuẩn để chấm câu sale kế tiếp.** Ứng viên đứng đầu là **cạnh giằng co đi ra từ đúng nút sale vừa trả lời** — khách vặn lại bằng nhánh cây đã chuẩn bị, và thước chấm chuyển xuống nút sâu hơn thay vì lặp lại câu chuẩn cũ.

**9 chủ đề** (tập đóng, [`schema.Topic`](../src/scenario/schema.py)): `kham_pha_nhu_cau · chi_tiet_san_pham · chinh_sach_gia · tai_chinh_vay · phap_ly · tien_do_ban_giao · so_sanh_doi_thu · thuong_luong · chot_sale`.

Cây cũ chưa có trường `topic` vẫn chạy được: chủ đề được suy ra theo thứ tự `node.topic` → loại nút chốt → loại claim của nút → ý định của cạnh đi vào → từ khoá ([`topics.py`](../src/scenario/topics.py)).

### 3.2 State Schema — cách giữ bối cảnh cả cuộc hội thoại

`CoachState` ([`coach.py`](../src/scenario/coach.py)) được lưu nguyên trong `sessions/<id>.json`. Mỗi lượt API nạp nó lên, chạy đồ thị, rồi ghi lại. Không cần checkpointer riêng của LangGraph.

| Nhóm | Trường | Giữ bối cảnh thế nào |
|---|---|---|
| Vị trí hiện tại | `topic`, `expected_node`, `last_edge` | Khách đang hỏi gì, và câu chuẩn nào dùng để chấm câu trả lời kế tiếp. Khách hỏi lại thì giữ đúng cạnh cũ, nên thước chấm không đổi giữa chừng |
| Hàng đợi thắc mắc | `objections[]`: `intent · topic · status · followups` | Tầng 3 của hồ sơ. Trạng thái `pending → active → resolved`, hoặc `unresolved` (hết lượt hỏi lại), hoặc `skipped` (cây chưa có nội dung). Sale dẫn sang chủ đề khác thì thắc mắc đang dở **quay về hàng đợi**, không mất; khách tự kéo về chủ đề cũ thì thắc mắc được **mở lại** |
| Lịch sử | `history[]`: `role · text · topic` (giữ 40 dòng) | 6 dòng gần nhất đưa vào prompt của khách, nên khách nhắc lại được điều sale vừa nói |
| Nhịp hội thoại | `soft_streak`, `closing_attempts`, `turn_no`, `asked[]`, `path[]` | Đếm số lượt sale nán ở chủ đề "mềm", số lần chốt, cạnh đã hỏi, các nút đã đi qua (để tô trên cây) |
| Kết quả của lượt | `grade`, `routing`, `decision`, `customer`, `done`, `outcome` | Ghi vào vết `turns[]` để lead xem lại và để đo nhóm chỉ số D |

Tree, client LLM và hồ sơ khách **không** nằm trong state. Chúng đi qua `config["configurable"]`, nên state luôn là JSON thuần, lưu và đọc lại được.

### 3.3 Hồ sơ khách sinh theo ma trận

[`personas.py`](../src/scenario/personas.py) — không còn khách viết tay. Ba biến, mỗi biến đổi **luồng** chứ không chỉ đổi giọng văn:

| Biến | Giá trị | Ảnh hưởng tới luồng (code đọc trong `policy.py`) |
|---|---|---|
| `behavior_style` | `de_dat` Dè dặt · `nong_tinh` Nóng tính · `phan_tich` Phân tích · `ca_tin` Cả tin | Dè dặt: hỏi lại tới 3 lần, cần chốt nhiều lần. Nóng tính: **ngắt lời** sau 2 lượt sale nán ở chủ đề mềm, kéo về đúng mối quan tâm chính. Phân tích: **khoá chủ đề** tới khi nghe số liệu, không chốt khi còn thắc mắc số liệu. Cả tin: chấp nhận câu đúng hướng dù thiếu căn cứ (điểm của sale vẫn bị trừ như thường) |
| `buying_intent` | `tham_do` Thăm dò · `dang_so_sanh` Đang so sánh · `san_sang_chot` Sẵn sàng chốt | Thăm dò: mở lời ở khám phá nhu cầu, thêm thắc mắc thời điểm, cần chốt thêm một lần. Đang so sánh: thêm thắc mắc đối thủ. Sẵn sàng chốt: bớt một lần chốt, thiên về chốt |
| `primary_objection` | `gia` · `phap_ly` · `dong_tien` | Hai thắc mắc chính đầu hàng đợi, chủ đề mở lời, chủ đề khách nóng tính kéo về |

**4 × 3 × 3 = 36 tổ hợp.** Thêm hoàn cảnh (7), tên gọi theo xưng hô, và một thắc mắc phụ ngẫu nhiên, nên ra hàng trăm khách khác nhau.

| Hàm | Việc |
|---|---|
| `generate_random_persona(seed, behavior_style, buying_intent, primary_objection, background, xung_ho)` | Biến nào truyền mã thì giữ, bỏ trống hoặc `"random"` thì bốc ngẫu nhiên. **Cùng seed + cùng tham số → cùng một khách**, để hai sale tập cùng một khách mà so điểm |
| `build_profile(style, intent, objection, …)` | Dựng đúng một toạ độ; mã lạ báo lỗi kèm danh sách mã hợp lệ |
| `sample_personas(n, seed)` | n khách phủ đều 36 tổ hợp, cho admin xem trước |
| `CUSTOMER_PROFILES` | Bốn toạ độ mặc định (một cho mỗi phong cách) cho thẻ chọn nhanh trên giao diện — dựng từ ma trận |

### 3.4 Luật của policy

Luật trên thắng luật dưới ([`policy.py`](../src/scenario/policy.py), mỗi luật có test):

1. Đang ở chủ đề chốt → chốt / do dự / từ chối
2. Hết số lượt tối đa (mặc định 14) → kết thúc
3. **Khoá chủ đề** → khách "đã tìm hiểu kỹ" chưa nghe số liệu thì hỏi lại (tối đa 4 lần)
4. **Ngắt lời** → khách nhạy giá / cần gấp, sale nán ở chủ đề mềm quá 2 lượt
5. Sale lảng tránh (lệch hướng) → khách hỏi lại, không theo sale
6. **Sale dẫn sang chủ đề khách quan tâm** → khách theo; thắc mắc đang dở quay lại sau
7. Chưa thoả đáng → hỏi lại, tới giới hạn của hành vi thì bỏ qua
8. Thắc mắc kế tiếp trong hàng đợi
9. Hết thắc mắc → chốt, trừ khi còn thắc mắc số liệu chưa được trả lời

### 3.5 Chấm điểm

Không đổi so với trước: model xếp 5 mức và nhận giọng điệu, **code tính điểm** và ghi đè khi bắt được cụm hứa cấm hoặc thiếu con số của claim. Câu chuẩn của nút đang chờ vẫn bị che khỏi API cho tới khi sale trả lời xong.

---

## 4. Nhà cung cấp LLM

[`llm_client.py`](../src/scenario/llm_client.py) — mọi lời gọi model đi qua đây.

| | OpenAI (mặc định) | Gemini |
|---|---|---|
| Bật bằng | `LLM_PROVIDER=openai` + `OPENAI_API_KEY` | `LLM_PROVIDER=gemini` + `GEMINI_API_KEY` (chấp nhận cả `GEMENI_API_KEY`) |
| Model mặc định | `gpt-5.6-terra` (trích, dựng) · `gpt-4.1` (chấm) · `gpt-4.1-mini` (khách, router) | `gemini-3.5-flash-lite` cho cả 5 vai |
| `seed` | Gửi cho trích, dựng, chấm, router | Không gửi — endpoint trả lỗi 400 |
| Token suy nghĩ | Dòng GPT-5.x: trích + dựng `reasoning_effort=low`, cộng dư 4.096 token; vai trong phiên `none`. Không gửi `temperature` khi có suy nghĩ (lỗi 400) | Tính vào giới hạn → cộng dư 2.048 token, `reasoning_effort=minimal` |
| Quá tải | SDK thử lại mặc định | SDK tự thử lại 5 lần; vẫn 503/404 thì gọi `gemini-3.1-flash-lite` |

Đổi model từng vai bằng `SCENARIO_EXTRACT_MODEL`, `SCENARIO_BUILD_MODEL`, `SCENARIO_GRADER_MODEL`, `SCENARIO_CUSTOMER_MODEL`, `SCENARIO_ROUTER_MODEL` — đặt trong `.env` hoặc biến môi trường; model của nhà cung cấp kia bị bỏ qua. Mức suy nghĩ đổi bằng `OPENAI_REASONING_EFFORT`. Key đọc qua `Settings`, không cần `--env-file`.

Chi phí token từng vai trên `gpt-4.1`, `gpt-4.1-mini`, `gpt-5.6-sol/terra/luna` (đo thật, kèm dự toán tháng): [`eval/results/llm_cost_report.md`](../eval/results/llm_cost_report.md), đo lại bằng `python eval/llm_cost.py`.

Đo thực tế trên key hiện tại (29/09): dòng `gemini-2.5-*` đã đóng với người dùng mới; các model Flash không phải Lite thường trả 503 "high demand"; Flash-Lite trả JSON đúng trong khoảng 2 giây.

---

## 5. API

Mọi đường dẫn bắt đầu bằng `/api/scenario`.

| Method | Đường dẫn | Việc |
|---|---|---|
| GET | `/sample` | 4 tài liệu mẫu + taxonomy |
| POST | `/extract` | Một tài liệu → claim, claim bị loại, số phần, cảnh báo |
| POST | `/build` | Claim → cây qua vòng tự sửa; lưu cây **và** báo cáo; trả `attempts` từng vòng |
| POST | `/evaluate` | 16 chỉ số. Có `project_id` + `version` thì chấm **cây trong kho**, không chấm cây client gửi |
| GET | `/coach/profiles` | 4 thẻ dựng sẵn + thẻ khách ngẫu nhiên + danh mục ma trận + 9 chủ đề |
| GET | `/coach/personas?n=&seed=` | Admin xem trước n khách sinh từ ma trận |
| POST | `/coach/start` | Mở phiên trên cây **được phép chạy**; khách nói trước. Chọn khách bằng `profile` (`de_dat`/`nong_tinh`/`phan_tich`/`ca_tin`/`random`) hoặc bằng ma trận `behavior_style`, `buying_intent`, `primary_objection` (mã hoặc `random`), tuỳ chọn `background`, `xung_ho`, `seed` |
| POST | `/coach/turn` | Sale trả lời → chấm ∥ định tuyến → policy → khách nói tiếp |
| POST | `/coach/goto` | Nhảy tới một nút để tập riêng, không gọi model |
| GET | `/store/projects[/{pid}]` | Dự án trong kho |
| GET | `/store/projects/{pid}/trees/{version}` | Cây + báo cáo + `runnable` |
| POST | `/store/projects/{pid}/trees/{version}/approve` | **Lead duyệt** phiên bản cây, ghi lại kết luận cổng đo lúc duyệt |
| GET | `/store/projects/{pid}/sessions[/{sid}]` | Phiên luyện và vết từng lượt |

Mã lỗi: `409` khi cây chưa được phép luyện hoặc phiên đã kết thúc; `503` khi thiếu key; `502` khi model lỗi.

---

## 6. Chạy và kiểm tra

```bash
uvicorn src.main:app --reload         # mở http://127.0.0.1:8000 → /scenario/
pytest tests/test_scenario_*.py       # 81 test, không gọi model thật
python -m src.scenario.report --md eval/results/scenario_tree_report.md
```

| Kiểm | Kết quả |
|---|---|
| Bộ đo trên cây mẫu có cài lỗi | Vẫn **16 lỗi chặn** như trước khi thêm đồ thị chủ đề. Cây có và không có `topic` ra cùng kết luận |
| Trích claim 4 tài liệu mẫu, Gemini | 8 + 10 + 5 + 4 = **27 claim**, bám nguyên văn 100%, 4–6 giây mỗi tài liệu |
| Dựng cây theo giai đoạn, Gemini | Lần sinh: 21 nút, **26 lỗi chặn** → lần sửa: 31 nút, 48 nhánh, **0 lỗi chặn**, 7 cảnh báo. 56 giây |
| Hình dáng cây sau sửa | Gốc rẽ **4 nhóm**; đường ngắn nhất tới nút kết **6 nút**; không nút xử lý đầu tiên nào nối thẳng tới nút kết |
| Luyện với khách ngẫu nhiên (phân tích · thăm dò · quan tâm giá) | Cả 3 lượt khách hỏi lại đều đi đúng **nhánh giằng co** của nút sale vừa trả lời |
| Luyện `nong_tinh` | Sale nói tiện ích → khách hỏi lại giá → sale nói tiếp tiện ích → **khách ngắt lời**, mở lại thắc mắc giá |
| Luyện `phan_tich` | "Pháp lý ổn anh yên tâm" → **khoá** ở pháp lý, đòi số quyết định và giấy phép; sale lái sang đặt cọc → vẫn khoá |

---

## 7. Đã sửa so với bản trước

| # | Lỗi | Sửa |
|---|---|---|
| 1 | `coach/start` lấy cây mới nhất kể cả khi trượt cổng đo | Chỉ nhận cây có báo cáo `passed` hoặc `status = approved`. Không có thì trả `409`, không gọi model |
| 2 | `OpenAI()` không đọc được key trong `.env` | Client lấy key qua `Settings` |
| 3 | Mã phiên theo giây, trùng thì ghi đè | Hậu tố 8 ký tự hex. Phiên bản cây cũng thêm hậu tố, cùng lý do |
| 4 | Tài liệu dài bị cắt mất claim | Chia phần + chia đôi phần bị cắt |
| 5 | Không có vòng tự sửa | Đồ thị LangGraph dựng → đo → sửa |
| 6 | `/evaluate` lưu báo cáo cho cây do client gửi kèm `version` — lách được cổng đo | Chấm đúng cây trong kho |
| 7 | Khách AI lẫn "anh" / "chị", tự đặt tên dự án thật để so sánh | Hồ sơ có `xung_ho` cố định; prompt cấm nêu tên dự án, chủ đầu tư có thật |

---

## 8. Còn lại

| # | Hạng mục | Ảnh hưởng |
|---|---|---|
| 1 | **Gemini không nhận `seed`** | Chấm cùng một câu có thể lệch mức giữa hai lần. Cần đo độ lệch trên golden set trước khi dùng điểm cho việc chính thức |
| 2 | Flash-Lite là model nhỏ | Đủ cho demo. Dựng cây và chấm điểm nên thử `gemini-3.5-flash` khi model này hết quá tải |
| 3 | Chưa có bước lead duyệt claim | `/build` vẫn tự đánh `approved = demo:lead`, nên B2 luôn đạt |
| 4 | Duyệt cây chưa có phân quyền | Ai gọi được API cũng duyệt được. Cần gắn với vai trò lead khi có đăng nhập |
| 5 | `data/` nằm trong `.gitignore` | Máy khác clone về có kho rỗng, phải dựng cây trước khi luyện |
| 6 | Luyện tập chỉ nhận chữ gõ | Chưa nối với audio và ánh mắt đo ở `/live/` |
| 7 | Phiên luyện lưu nguyên văn câu người tập | Cần chốt ai được xem, giữ bao lâu trước khi mở cho nhiều người |
| 8 | Tầng 3 dùng taxonomy chung | Chưa có phản đối riêng theo từng dự án |
| 9 | **Ngưỡng A2 (2,0–5,0 nhánh/nút) chưa hợp với cây sâu** | Chuỗi giằng co phần lớn là một nhánh, nên cây theo giai đoạn đo được 1,66. A2 không có phát hiện chặn nên không cản cổng đo, nhưng hiện ✗ trên báo cáo. Cần chốt với nhóm: tính A2 chỉ trên nút gốc và nút nhóm, hay hạ ngưỡng |
| 10 | Cây Gemini sau sửa còn 7 cảnh báo, phần lớn là C3 | Vài nút pháp lý chưa tới được người thật trong 2 bước — lead xem, hoặc tăng `max_repairs` để vòng tự sửa xử lý cả cảnh báo |
