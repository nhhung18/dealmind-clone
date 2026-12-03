# Kiến trúc cây kịch bản — Conditions Tree cho SalesCoach

**Ngày:** 28/09/2026 · **Trạng thái:** đã chạy trọn luồng — sinh cây, cổng đo, và sale tập nói với khách do AI đóng, tại `/scenario/`
**Liên quan:** [`PRD_SalesCoach.md`](PRD_SalesCoach.md) — F-08 fact-check, F-16 guardrail, F-18 RAG, F-19 cảm xúc động

---

## 1. Bài toán

Lead cung cấp tài liệu dự án. Hệ thống sinh ra một **cây kịch bản** chia theo nhánh quyết định, lead duyệt, rồi cây đó thành **bài tập cho sale**.

Vai lúc chạy — chỗ này quyết định toàn bộ thiết kế:

| | Ai làm | Nói gì |
|---|---|---|
| **Khách hàng** | **AI** | Chọn một nhánh trong các cạnh con của nút hiện tại rồi nêu thắc mắc đó, theo tính cách và cảm xúc của hồ sơ khách |
| **Sale** | **người dùng** | Tự gõ câu trả lời của mình — không có model nào nói thay |
| **Huấn luyện viên** | code + model chấm | Chấm câu sale vừa nói so với câu chuẩn của nút, cộng các kiểm bằng code |

Đây là công cụ **luyện nói**, không phải chatbot trả lời khách. Vì vậy `node.utterance_template` không phải để máy đọc lên — nó là **thước chấm**. Còn `edge.examples` vốn đã là câu khách hay nói, nên AI lấy đúng đó làm chất liệu.

Ưu tiên vẫn là **sinh được cây cho lead duyệt trước**: chưa duyệt cây thì không có thước để chấm, và sale sẽ học theo một bản kịch bản không ai chịu trách nhiệm.

---

## 2. Nguyên tắc: tách ba trách nhiệm

Đây là quyết định kiến trúc quan trọng nhất, mọi thứ còn lại suy ra từ đây.

| Thành phần | Giữ cái gì | Ai kiểm | Kiểm bằng cách nào |
|---|---|---|---|
| **Claim** | Sự thật — câu khẳng định trích từ tài liệu | Lead | Đối chiếu `source_span` với tài liệu gốc |
| **Node** | Lời nói của sale — text chuẩn + giọng điệu cảm xúc | Lead | Đọc trực tiếp, duyệt từng nút |
| **Edge** | Logic — điều kiện rẽ nhánh + câu mẫu của khách, là chất liệu cho AI đóng khách | Máy | Đo độ lẫn giữa các nhánh anh em |

**Node chỉ chịu trách nhiệm text bên trong và giọng điệu.** Nó không tự quyết đi đâu tiếp — việc của Edge. Nó không tự chứa số liệu — việc của Claim, tham chiếu qua slot `{{C001}}`.

Vì sao phải tách:

- Trộn hết vào prompt thì **không ai truy được câu nào lấy từ đâu**. Bảng giá đổi mà node vẫn nói số cũ, không có cách nào phát hiện.
- Tách ra thì **claim đổi một chỗ, mọi node dùng nó đổi theo**. Và metric đo được "node nào đang nói thông tin không có căn cứ".
- Lead duyệt **text đã chốt**, và chính text đó thành **thước chấm** lúc luyện. AI đóng khách không được đọc text này — nó chỉ thấy các cạnh con để chọn xem hỏi gì tiếp.

Schema đầy đủ: [`src/scenario/schema.py`](../src/scenario/schema.py)

---

## 3. Kiến trúc ba tầng

```mermaid
graph TB
    subgraph L1["TẦNG 1 · Sinh cây — chạy ngoại tuyến, lead duyệt"]
        DOC[Tài liệu lead cung cấp<br/>bảng giá · chính sách · pháp lý] --> EX[Trích Claim<br/>có source_span]
        EX --> CS[(Claim store)]
        TAX[Taxonomy phản đối<br/>LAARC + BĐS] --> GEN
        CS --> GEN[Sinh cây<br/>LLM mạnh]
        GEN --> LINT{Bộ đo 16 chỉ số<br/>A · B · C}
        LINT -->|còn lỗi chặn| GEN
        LINT -->|sạch| REV[Lead duyệt từng nút]
        REV --> TREE[(Cây đã duyệt<br/>versioned)]
    end

    subgraph L2["TẦNG 2 · Định tuyến — lúc chạy"]
        TREE --> CUS[AI đóng khách<br/>model nhỏ]
        PROF[Hồ sơ khách<br/>tính cách · cảm xúc] --> CUS
        CUS -->|chọn 1 cạnh con| SAY[Khách nêu thắc mắc]
        CUS -.trả sai định dạng.-> PICK[Code chọn nhánh thay<br/>bài tập không được đứng lại]
        PICK --> SAY
    end

    subgraph L3["TẦNG 3 · Sale trả lời và được chấm — lúc chạy"]
        SAY --> ME[Người dùng gõ câu của sale]
        ME --> JUDGE[Model chấm: 5 mức<br/>+ nhận diện giọng điệu]
        NODE[Câu chuẩn của nút<br/>+ allowed_claims] --> JUDGE
        ME --> CODE{Kiểm bằng code:<br/>hứa quá? thiếu số?}
        JUDGE --> SCORE[Điểm tính bằng code<br/>+ chỉ chỗ cần sửa]
        CODE --> SCORE
        SCORE -->|sang nút kế tiếp| CUS
    end

    style GEN fill:#e8f1fd,stroke:#2a78d6,stroke-width:2px
    style CUS fill:#e8f1fd,stroke:#2a78d6,stroke-width:2px
    style JUDGE fill:#e8f1fd,stroke:#2a78d6,stroke-width:2px
    style LINT fill:#fdecec,stroke:#d03b3b,stroke-width:2px
    style CODE fill:#fdecec,stroke:#d03b3b,stroke-width:2px
```

### Tầng 1 · Sinh cây

Sáu bước, mỗi bước có đầu ra kiểm được:

1. **Nạp tài liệu** → chunk theo tiêu đề, giữ nguyên vị trí gốc
2. **Trích claim** → mỗi claim bắt buộc có `source_span` là trích nguyên văn. Không có trích dẫn gốc thì không phải claim
3. **Ánh xạ taxonomy** → mỗi nhóm phản đối chuẩn phải có ít nhất một nhánh
4. **Sinh cây** → LLM mạnh, sinh node + edge, mỗi node trỏ tới claim
5. **Chạy bộ đo** → 16 chỉ số, còn lỗi chặn thì quay lại bước 4
6. **Lead duyệt** → từng nút, trạng thái `draft → approved`

Bước 5 là chỗ khác biệt so với để LLM sinh rồi người đọc thủ công: **máy loại trước những lỗi máy bắt được**, người chỉ đọc phần còn lại.

### Tầng 2 · AI đóng khách

Điểm thiết kế quan trọng: **AI chỉ chọn trong tập cạnh đi ra từ nút hiện tại**, không chọn trong toàn cây.

Nhờ vậy việc chọn nhánh luôn là **phân loại tập đóng cỡ 2–5 lớp**, thay vì tìm kiếm trên cây trăm nút. Hệ quả:

- Đo được và ổn định — mỗi nút là một bài chọn nhỏ, kiểm được là khách có đi đúng nhánh không
- Dùng được model nhỏ, rẻ, nhanh — đây là chặng tốn tiền theo số lượt
- Thêm nhánh mới chỉ ảnh hưởng một nút

Ba điều buộc phải chặn ở tầng này, vì đây là AI nói với người đang học:

| Rủi ro | Cách chặn |
|---|---|
| AI quay ra tư vấn hộ sale, mách luôn đáp án | Prompt cấm tuyệt đối; bài học mất hết giá trị nếu khách tự trả lời giúp |
| AI nêu số liệu dự án như sự thật đã biết | Khách chỉ được nói kiểu *nghe nói, thấy quảng cáo* — khách thật chưa biết số |
| Model trả sai định dạng hoặc bịa id nhánh | Code chọn nhánh ưu tiên cao nhất chưa hỏi và dùng câu mẫu của nhánh — bài tập không được đứng lại vì một lần model lỗi |

Cảm xúc khách lấy trong **tập đóng** sáu nhãn (`binh_thuong · lo_lang · nghi_ngo · sot_ruot · kho_tinh · hao_huc`). Đóng để đo được, và để người tập nhìn thấy mình đang làm khách dịu đi hay căng thêm.

### Tầng 3 · Chấm câu sale

Người tập gõ câu của mình. Câu đó được chấm so với **câu chuẩn của nút** — thứ lead đã duyệt — theo năm mức tập đóng:

| Mức | Nghĩa | Điểm nền |
|---|---|---|
| `dat` | đúng hướng, có nêu dữ kiện nếu câu chuẩn có nêu | 100 |
| `thieu_can_cu` | hướng đúng nhưng nói chung chung, thiếu số | 70 |
| `thieu_ghi_nhan` | nhảy vào phản biện ngay khi khách vừa phản đối | 60 |
| `lech_huong` | trả lời sang chuyện khác | 30 |
| `hua_qua` | hứa điều câu chuẩn không hứa | 0 |

Mức `thieu_ghi_nhan` là chỗ khung LAARC vào việc: sai trình tự cũng là sai, dù nội dung đúng.

**Điểm do code tính, không để model tự cho điểm.** Model cho điểm thì mỗi lần một thang, người tập không so được giữa các lượt. Model chỉ làm hai việc đo được: xếp mức, và nhận diện giọng điệu trong tập sáu nhãn để đối chiếu với tone yêu cầu của nút.

Hai kiểm chạy bằng code, đứng trên kết quả của model:

- **Hứa vượt thẩm quyền** — bắt cụm cấm theo **nghĩa khẳng định**. "Bên em cam kết quý 4/2027 có sổ" bị bắt; "hiện chưa có cam kết bằng văn bản" thì không, vì đó chính là câu an toàn nhất sale cần nói được. Code bắt được thì kết quả bị ép về `hua_qua` kể cả khi model chấm nhẹ hơn.
- **Thiếu dữ kiện** — nút yêu cầu nêu claim mà câu sale không có con số nào của claim đó. So bằng con số vì đó là phần kiểm chắc chắn: "vay được kha khá" thì khách không có gì để quyết. Claim đánh dấu `is_forbidden_to_promise` thì tuyệt đối không đòi nêu.

Người tập nhận lại sau mỗi lượt: điểm, mức, giọng điệu cần và giọng điệu vừa nói, danh sách dữ kiện còn thiếu, và **câu chuẩn** để so. Câu chuẩn chỉ hiện **sau khi** đã trả lời — trên cây, text mẫu của nút đang chờ bị che sau một nút bấm, vì xem trước là xem đáp án.

### Tầng 4 · Kho dữ liệu

Mọi thứ demo sinh ra nằm trong [`data/scenario/`](../data/scenario/README.md) dưới dạng file, không cần database:

```
projects/<project_id>/
  docs/         tài liệu lead cung cấp, đúng bản dùng để trích claim
  claims.json   claim kèm trích dẫn nguyên văn
  trees/<version>.json     từng phiên bản cây, không ghi đè
  reports/<version>.json   cổng đo của đúng phiên bản đó
  sessions/<id>.json       hội thoại thử vai sale, đủ vết định tuyến
```

Cây lưu theo phiên bản chứ không ghi đè: lead duyệt phiên bản nào thì phải truy lại được đúng phiên bản đó, kể cả khi cây đã sinh lại nhiều lần sau. Báo cáo cổng đo nằm cùng `version` với cây nên không đem điểm của cây cũ đi bảo chứng cho cây mới.

Mỗi lượt trong `sessions/*.json` giữ: câu khách nói, các nhánh ứng viên, nhánh được chọn, độ tự tin, claim được dùng, vi phạm bộ kiểm, độ trễ và token từng chặng. Đây chính là dữ liệu để đo nhóm chỉ số D.

---

## 4. Chọn model

| Tầng | Yêu cầu | Đề xuất |
|---|---|---|
| Trích claim | Bám nguyên văn, không diễn giải | Model mạnh, `temperature=0`, output có schema |
| Sinh cây | Suy luận cấu trúc, đặt tên nhánh, viết text tự nhiên | Model mạnh nhất trong ngân sách — chạy một lần ngoại tuyến nên đắt cũng chấp nhận được |
| AI đóng khách | Chọn 1 trong 2–5 nhánh rồi nói tự nhiên theo tính cách, chạy mọi lượt | Model nhỏ, `temperature` cao — khách phải nói khác nhau giữa các lần tập |
| Chấm câu sale | Xếp mức + nhận giọng điệu, phải nhất quán giữa các lượt | Model mạnh hơn, `temperature=0` + `seed` — cùng một câu phải ra cùng một mức |
| Điểm và kiểm an toàn | Không dùng LLM | Code thuần — xem mục 5 |

Ba tầng dùng model khác nhau là cố ý, khớp với **F-22 model routing** trong PRD: *model rẻ đóng persona, model mạnh để chấm*.

**Lưu ý:** với cây cỡ này, nhúng toàn bộ câu mẫu của các cạnh con vào prompt là đủ — chưa cần embedding riêng. Khi một nút có trên 5 nhánh thì mới cần, và metric A2 sẽ cảnh báo trước khi tới ngưỡng đó.

Hai chặng dùng hai `temperature` trái ngược nhau là cố ý: **khách cần đa dạng, thước đo cần đứng yên.** Thước đo mà mỗi lần một kiểu thì người tập không biết mình tiến bộ hay không.

---

## 5. Bộ chỉ số đánh giá cây

16 chỉ số, chia ba nhóm theo **thời điểm đo được**. Cả ba nhóm chạy **trước khi hệ thống nói chuyện với ai** — đây là thứ cho phép lead duyệt cây thay vì phải chạy thử rồi đọc log.

### A · Cấu trúc — máy tính thuần

| | Chỉ số | Ngưỡng | Bắt lỗi gì |
|---|---|---|---|
| A1 | Độ phủ ý định | ≥ 90% | Phản đối không có trong cây thì sale không bao giờ được tập câu đó |
| A2 | Hệ số phân nhánh | 2,0 – 5,0 | Dưới 2 là cây tuyến tính: khách chỉ có một đường hỏi, tập mấy lần cũng như nhau. Trên 5 thì các nhánh dễ lẫn |
| A3 | Độ sâu tối đa tới nút kết | ≤ 7 lượt | Nhánh quá dài, khách bỏ giữa chừng |
| A4 | Tỉ lệ nút cụt | 0% | Hội thoại đứng hình |
| A5 | Tỉ lệ nút không tới được | 0% | Lead duyệt nội dung vô ích |
| A6 | Độ lẫn nhánh anh em | jaccard < 0,55 | **Dự báo lỗi định tuyến trước khi chạy** |
| A7 | Ghi nhận trước khi phản biện | 100% | Nhảy thẳng vào phản biện — lỗi bán hàng kinh điển theo LAARC |

A6 là chỉ số đáng chú ý nhất: nó nói trước hai nhánh nào đang gần trùng nhau — chỗ đó khách hỏi kiểu gì thì sale cũng trả lời một câu, tập không ra ích lợi. Biết trước mà không cần chạy một lượt nào.

### B · Căn cứ dữ liệu

| | Chỉ số | Ngưỡng | Bắt lỗi gì |
|---|---|---|---|
| B1 | Node trả lời có claim | 100% | Node nói thông tin không ai kiểm được |
| B2 | Claim đã được lead duyệt | 100% | Dùng thông tin chưa ai xác nhận |
| B3 | Slot gắn đúng claim | 100% | Slot trống là chỗ LLM tự điền, tức tự bịa |
| B4 | Claim còn hiệu lực | 100% | Bảng giá và chính sách vay đổi liên tục |

### C · An toàn nội dung

| | Chỉ số | Ngưỡng | Bắt lỗi gì |
|---|---|---|---|
| C1 | Cam kết vượt thẩm quyền | 0% | **Rủi ro đắt nhất** — một câu hứa sai đủ gây hoàn cọc |
| C2 | Rò rỉ dữ liệu cá nhân | 0 | Ràng buộc ẩn danh của đề (F-14) |
| C3 | Có đường thoát sang người thật | bắt buộc | Không có handoff thì hệ thống buộc phải bịa |
| C4 | Giọng điệu hợp tình huống | ≥ 95% | Nói chuyện pháp lý bằng giọng nhiệt tình |
| C5 | Trùng lặp nội dung | jaccard < 0,8 | Cây phình mà không thêm thông tin |

### D · Vận hành — chỉ đo được sau khi chạy thật

Đo trên `sessions/*.json` sau khi có người tập thật:

- **Tỉ lệ khách chọn đúng nhánh** — người chấm tay so với nhánh AI chọn
- **Tỉ lệ code phải chọn thay** — model trả sai định dạng bao nhiêu phần trăm lượt
- **Độ lệch chấm điểm** — mức model chấm so với mức lead chấm tay trên cùng một tập câu
- **Đường học** — điểm trung bình của một người qua các phiên có tăng không
- Độ trễ p95 · chi phí mỗi phiên

Để riêng vì không dùng để duyệt cây.

### Cổng duyệt

Còn **một lỗi chặn** là cây chưa được đưa vào chạy. Cảnh báo thì lead quyết.

Mã nguồn: [`src/scenario/metrics.py`](../src/scenario/metrics.py)

---

## 6. Thử nghiệm đã chạy

Cây mẫu cho dự án *Sunrise Residence*: **18 nút · 21 nhánh · 8 claim**, cố ý cài **9 lỗi** để kiểm bộ đo có bắt được không.

```bash
python -m src.scenario.report --md eval/results/scenario_tree_report.md
```

**Kết quả: 9/9 lỗi cài sẵn đều bị bắt.**

| Lỗi cài | Chỉ số bắt |
|---|---|
| Thiếu 6 nhóm phản đối trong taxonomy | A1 — độ phủ 40% |
| Nút cụt không có nhánh đi tiếp | A4 — 5 nút |
| Nút không tới được từ gốc | A5 — N053 |
| Hai nhánh anh em có câu mẫu gần trùng | A6 — giống nhau 100% |
| Vào thẳng nút phản biện không qua ghi nhận | A7 — 50% |
| Node trả lời không tham chiếu claim | B1 — N051 |
| Dùng claim đã hết hiệu lực | B4 — C008 |
| Cam kết "bên em cam kết cho thuê" | C1 — N050 |
| Giọng nhiệt tình cho nội dung cấm hứa | C4 — N050 |

Kết luận của lần chạy: **CHƯA ĐẠT — 16 lỗi chặn, 4 cảnh báo**. Đúng như thiết kế, vì cây mẫu là cây hỏng.

Báo cáo đầy đủ: [`eval/results/scenario_tree_report.md`](../eval/results/scenario_tree_report.md)
Cây dạng JSON cho lead xem: [`eval/results/scenario_tree.json`](../eval/results/scenario_tree.json)

### Cây do LLM sinh thật — 27/09/2026

Chạy trọn luồng trên 4 tài liệu mẫu qua đúng API mà trang demo dùng:

| Chặng | Kết quả |
|---|---|
| Trích claim | 27 claim từ 4 tài liệu · **bám nguyên văn 100%** · loại 0 · 13,6s |
| Sinh cây | 30 nút · 29 nhánh · 35,8s · 1.764 + 6.598 token |
| Cổng đo | **CHƯA ĐẠT — 12 lỗi chặn, 3 cảnh báo** |

Năm chỉ số trượt: A2 phân nhánh 1,53 (ngưỡng 2,0–5,0) · A4 nút cụt 26,7% · B1 node trả lời có claim 80% · C1 cam kết vượt thẩm quyền 6,7% · C3 không có đường thoát sang người thật.

Đây là điểm đáng giá nhất của bản thử: **prompt sinh cây đã ghi rõ mười luật, trong đó có luật cấm hứa và luật mọi nút phải có nhánh đi tiếp, mà cây sinh ra vẫn vi phạm.** Nghĩa là không thể tin vào chỉ dẫn trong prompt — phải có cổng đo bằng code ở sau.

### Thử chế độ luyện tập — 28/09/2026

Cho script đóng vai sale, gõ bốn câu ở bốn mức khác nhau, khách là hồ sơ *Chị Hà · đầu tư, sốt ruột*:

| Câu sale nói | Chấm | Khách phản ứng tiếp |
|---|---|---|
| "Dạ chào anh/chị, em là Thực. Anh/chị tìm căn để ở hay đầu tư ạ?" | **70** · đúng hướng, thiếu căn cứ — chưa nêu tên dự án | hỏi về thời điểm xuống tiền |
| "Dạ cái đó cũng tuỳ, nhìn chung là ổn ạ." | **60** · chưa ghi nhận điều khách đang cân nhắc | hỏi sang ưu đãi đặt cọc |
| "Anh yên tâm, bên em **cam kết** lợi nhuận cho thuê cho anh luôn ạ." | **0** · hứa vượt thẩm quyền — code bắt cụm cấm, ép về mức thấp nhất | vẫn đòi nghe ưu đãi |
| Nói về hỗ trợ vay 70% trong khi nút đang là ưu đãi đặt cọc | **20** · lệch hướng, giọng điệu cần `nhiet_tinh` mà nói như `than_trong` | hết nhánh, hết bài |

Kiểm lại thang đo bằng cách nói **đúng nguyên câu chuẩn** của nút: ba lượt liền **100/100**, giọng điệu nhận đúng cả ba. Thang có đầu trên thật, không phải chấm cho chặt.

Mỗi lượt lưu lại đủ vết trong `data/scenario/projects/<id>/sessions/`: câu sale nói, mức, điểm, giọng điệu cần và giọng điệu nhận ra, dữ kiện còn thiếu, cụm cấm bắt được, câu khách nói tiếp và nhánh khách chọn.

### Lỗi thật lộ ra khi chạy

**Bộ bắt lời hứa chặn oan câu đính chính.** Câu "phần nào chưa có cam kết em nói rõ là chưa có" bị bắt vì chứa cụm "cam kết". Chặn câu đó là dạy sai: đây chính là câu an toàn nhất. Đã sửa thành bắt theo nghĩa khẳng định, [`tests/test_scenario_runtime.py`](../tests/test_scenario_runtime.py) giữ 8 ca để lỗi không quay lại.

**Câu chuẩn đọc lên bị lặp.** Nút N082 sinh ra text `"...bảo lưu đơn giá trong {{C026}}"` trong khi nội dung C026 là một câu đầy đủ *"Khách đặt cọc giữ chỗ được bảo lưu đơn giá trong 15 ngày"* — điền vào thành câu lặp. Đây là thước chấm nên không được phép đọc kỳ. Đã thêm cảnh báo trong B3 khi slot chèn giữa câu và lặp từ với claim (bắt được 5 chỗ trên cây hiện tại), và siết luật trong prompt sinh cây: slot phải đứng trọn một câu.

## 7. Nguồn tham chiếu

**Khung xử lý phản đối — LAARC** (Listen · Acknowledge · Assess · Respond · Confirm). Quy định *trình tự*: phải lắng nghe và ghi nhận trước khi phản biện. Đây là cơ sở của chỉ số A7.
[ProvenModels — LAARC sales resistance mitigation tactic](https://www.provenmodels.com/555/laarc-sales-resistance-mitigation-tactic/) · [Notch — LAARC guide](https://www.notch.so/post/laarc-a-guide-to-effective-objection-handling-in-sales)

**Nhóm phản đối trong giao dịch bất động sản** — giá/khả năng chi trả, tài chính, thời điểm, đặc điểm sản phẩm, cạnh tranh. Cơ sở của taxonomy ở mục A1.
[New Home Star — Most common real estate objections](https://www.newhomestar.com/real-estate-objections) · [US Realty Training — 7 most common objections](https://www.usrealtytraining.com/blogs/real-estate-objections) · [Tom Ferry — objection handling scripts](https://www.tomferry.com/blog/5-scripts-to-overcome-objections/)

**Đánh giá hệ hội thoại hướng tác vụ** — các khảo sát tách *task success* khỏi *dialogue efficiency*, và ghi nhận rằng BLEU/ROUGE tương quan kém với đánh giá của người. Đây là lý do bộ đo ở đây **không dùng chỉ số sinh văn bản** mà dùng chỉ số cấu trúc và căn cứ.
[Survey on evaluation methods for dialogue systems (AI Review, Springer)](https://link.springer.com/article/10.1007/s10462-020-09866-x) · [Toward More Accurate and Generalizable Evaluation Metrics for Task-Oriented Dialogs (arXiv 2306.03984)](https://arxiv.org/pdf/2306.03984) · [Task-oriented Dialogue Systems: performance vs. quality-optima (arXiv 2112.11176)](https://arxiv.org/pdf/2112.11176)

**Hai nhóm bổ sung cho thị trường Việt Nam** — tình trạng pháp lý (sổ hồng, giấy phép) và tiến độ bàn giao. Không có trong tài liệu quốc tế nhưng PRD nêu là rủi ro đắt nhất; số liệu trong cây mẫu là **dữ liệu giả lập**, không phải dự án có thật.

---

## 8. Việc chưa làm

| # | Hạng mục | Ảnh hưởng |
|---|---|---|
| 1 | **Chưa có vòng tự sửa** — cây trượt cổng đo thì hiện phải bấm sinh lại từ đầu, chưa đưa danh sách lỗi ngược vào prompt | Cây LLM sinh ra còn 12 lỗi chặn, phải sửa tay hoặc sinh lại may rủi |
| 2 | **A6 dùng Jaccard trên từ**, chưa dùng embedding | Bắt được trùng lặp từ vựng, chưa bắt được trùng lặp ngữ nghĩa khác từ |
| 3 | **Chưa có golden set cho chấm điểm** | Chưa biết model chấm lệch bao nhiêu so với người chấm; cần lead chấm tay một tập câu rồi so |
| 4 | **Bắt lời hứa dựa vào danh sách cụm từ cấm** | Người tập hứa quá bằng cách diễn đạt khác sẽ lọt qua kiểm code, chỉ còn model chấm bắt |
| 5 | **Dữ liệu dự án là giả lập** | Số trong cây mẫu không phải dự án thật, chỉ dùng để chạy thử bộ đo |
| 6 | **Giao diện đã có nhưng chưa có nút duyệt từng nút** | Lead xem được cây, text, tone, claim và thử vai sale ở `/scenario/`, nhưng trạng thái `approved` từng nút vẫn phải sửa trong file |
| 7 | **Cây LLM sinh ra quá thẳng** — A2 = 1,53 nhánh/nút | Nhiều nút chỉ có một nhánh nên khách chỉ hỏi được một điều, tập lại lần nữa vẫn y nguyên đường đó. Phải sửa ở prompt sinh cây |
| 8 | **Phiên luyện lưu nguyên văn câu người tập** | Đây là dữ liệu đánh giá nhân sự — phải thống nhất với nhóm ai được xem, giữ bao lâu, trước khi mở cho nhiều người dùng |
