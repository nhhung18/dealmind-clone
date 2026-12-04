# 🗺️ SƠ ĐỒ LUỒNG GIAO DIỆN (UI FLOWCHART) - DEALMIND AI AGENT
> **Dự án:** DealMind AI Agent – Trợ lý Huấn Luyện & Mô Phỏng Hội Thoại Đa Ngành Cho Doanh Nghiệp (Mã đề tài: `BDSO2O-08`)  
> **Đặc trưng cốt lõi (Domain-Agnostic):** Hệ thống không giới hạn ở một ngành nghề cố định (BĐS chỉ là 1 use-case mẫu). Hệ thống có khả năng **huấn luyện mọi loại nhân viên (Sale, Tư vấn viên, CSKH, Telesales, Bán lẻ, Bảo hiểm, SaaS...)** dựa trên tài liệu nghiệp vụ/sản phẩm mà Admin tải lên.

---

## Rubric công ty — luồng đã triển khai local (2026-10-15)

Quản trị công ty → `/cong-ty/khung-danh-gia` → nhập tay hoặc tải tài liệu rubric
→ duyệt tiêu chí/trích dẫn và phần AI đề xuất → chấm thử hội thoại đã lưu
→ lưu bản nháp → xem lại và Áp dụng → phiên luyện mới ghim phiên bản mới.
Phiên đã mở và điểm cũ giữ rubric cũ. Chỉnh bản nháp hoặc lịch sử tạo bản sao mới.
Khi tải `.xlsx`: thanh tiến trình đọc danh sách tab → chọn một/nhiều tab chứa rubric
→ thanh tiến trình tạo đề xuất → mở form duyệt. Hiển thị số ô công thức từng tab;
tab không chọn không gửi nội dung sang AI và không gây lỗi công thức cho lần nhập.
Nếu nhập lỗi, dừng thanh và giữ lựa chọn tab để sửa/thử lại. Không hiển thị % ước lượng.
Chi tiết, công thức điểm và giới hạn: [rubric-customization.md](../eval/rubric-customization.md).
Form cho phép thêm/bớt 1–30 tiêu chí chấm riêng, chọn thang số nguyên hoặc Đạt/Không đạt,
thang tổng và ngưỡng đạt. AI giữ tên/thang trong nguồn; thiếu dữ liệu thì cảnh báo đề xuất.
Modal soạn thảo (2026-10-17) thu gọn nguồn/cảnh báo và từng tiêu chí; mở mục cần sửa.
Desktop chia danh sách tiêu chí và cấu hình/chấm thử thành hai cột, mobile dùng một cột.
Nút lưu và tổng trọng số cố định ở chân modal; ô lỗi tự mở mục chứa nó để sửa.
Tên khung được sửa khi tạo bản nháp và hiện trong lịch sử. Xoá phiên bản → xem tên/số
phiên bản trong hộp xác nhận → backend ghi nhận → làm mới danh sách. Không xoá bản đang
dùng; bản đã xoá không áp dụng lại, vẫn giữ dữ liệu để chấm/đọc báo cáo phiên đã ghim.
Báo cáo từng phiên dùng thang gốc; thống kê năng lực dùng điểm quy đổi /100 của rubric đang dùng,
chỉ gộp cùng phiên bản. Đổi rubric không chấm lại lịch sử.

## I. Sơ Đồ Tổng Thể Luồng Các Trang (UI Flowchart)

Nhấn Gọi thoại ở màn hình thiết lập tới `/trainee/phong-luyen?mode=voice`, giữ
dự án/bài luyện/khách/chế độ đã chọn. Màn chuẩn bị có chính sách ghi âm/hình ảnh,
kiểm tra micro/camera và hai nút Gọi thường/Gọi video. Thiết bị sẵn sàng thì tạo
phiên ngay, không chờ timer; avatar tải nền ở phiên Sale mở lời trước. Camera tùy chọn.
Khi gọi, video chính có camera Sale thu nhỏ, transcript và mục tiêu ở cột phải,
điều khiển cố định bên dưới. Tờ phao mở bằng nút riêng, cuộn trong ngăn hỗ trợ,
không đẩy video/nút nói ra khỏi cửa sổ. Nút quay lại yêu cầu xác nhận kết thúc và
lưu phiên; chỉ hiện tổng kết sau khi backend lưu thành công. Khách AI có thể
chủ động kết thúc khi bị xúc phạm hoặc không muốn tiếp tục tư vấn; backend lưu
lý do và đóng phiên trước khi giao diện dừng thiết bị. Sale/Lead xem lý do trong
báo cáo cùng transcript và điểm chấm nền. Câu hỏi giá/phản đối thông thường
không tự động làm khách cúp máy.

Lựa chọn Có trợ giúp/Tự lực ở thiết lập được giữ khi chuyển sang gọi thoại.
Với Có trợ giúp, đến lượt Sale mà im lặng 4 giây sẽ hiện gợi ý của nút hiện tại
trong cây đã ghim ở ngăn mục tiêu/hỗ trợ, kể cả khi ẩn transcript. Bắt đầu nói thì ẩn hint;
không hiện khi khách nói/đang xử lý hoặc phiên đã kết thúc. Tự lực không hiện hint.
Mức trợ giúp đã xem được lưu cùng lượt Sale để bộ chấm đối chiếu.

Luồng vận hành platform hiện tại: admin owner/support → `/admin/ai-tracing`
→ lọc công ty/phiên/request ID/trạng thái/ngày → `/admin/ai-tracing/<trace UUID>`
để xem các bước và metadata. Tenant admin, billing và viewer không có quyền vào
AI Tracing; platform không xem hội thoại hay tài liệu qua chức năng này.

```mermaid
graph TB
    %% 1. ĐĂNG NHẬP & PHÂN QUYỀN
    START([START]) --> P01[Trang Đăng Nhập<br/>P01: Login]
    P01 --> CheckRole{Phân Quyền<br/>Người Dùng?}

    %% 2. LUỒNG NHÂN VIÊN TẬP SỰ (TRAINEE / SALE)
    CheckRole -->|Nhân Viên Tập Sự| P02[Dashboard & Lộ Trình Huấn Luyện<br/>P02: Trainee Dashboard]
    P02 --> P03[Kho Kịch Bản & Chọn Persona Khách Hàng<br/>P03: Scenario & Persona Hub]
    P03 --> P04[Cấp Quyền Camera & Micro<br/>P04: Device Permission Check]
    P04 --> P05[Phòng Mock Interview Trực Diện AI<br/>P05: Face-to-Face Video Arena]

    P05 --> AI_Loop[AI Engine Core Loop:<br/>• Khuôn mặt AI đối thoại & đổi cảm xúc<br/>• Whisper STT nhận diện giọng nói<br/>• Vision AI phân tích nụ cười & ánh mắt<br/>• RAG Engine truy xuất tri thức]
    AI_Loop --> P05

    P05 --> EndSession{Bấm Kết Thúc<br/>Buổi Luyện?}
    EndSession -->|Yes| P06[Báo Cáo Đánh Giá Kỹ Năng & Camera<br/>P06: Evaluation & Feedback Report]

    P06 --> NextSale{Hành Động<br/>Tiếp Theo?}
    NextSale -->|Luyện Lại Kịch Bản| P05
    NextSale -->|Đổi Tình Huống Khác| P03
    NextSale -->|Gửi Lead Duyệt| PushQueue[Gửi Vào Hàng Chờ Duyệt<br/>Push to Review Queue]
    PushQueue --> P02

    %% 3. LUỒNG QUẢN LÝ / COACH (SALE LEAD)
    CheckRole -->|Quản Lý / Lead| P07[Dashboard Đội Ngũ & Bảng Xếp Hạng<br/>P07: Team Dashboard]
    P07 --> P08[Danh Sách Học Viên & Hàng Chờ Duyệt<br/>P08: Trainee Review Queue]
    P08 --> P09[Thẩm Định Phiên Luyện Của Học Viên<br/>P09: Session Audit & Video Playback]

    P09 --> LeadAction{Hành Động<br/>Của Lead?}
    LeadAction -->|Góp Ý Huấn Luyện| P10[Thêm Comment Hướng Dẫn Cụ Thể<br/>P10: Coach Feedback]
    LeadAction -->|Chỉnh Sửa Điểm| Override[Điều Chỉnh Điểm Rubric ±]
    LeadAction -->|Yêu Cầu Luyện Lại| Redo[Gán Nhiệm Vụ Luyện Lại]

    P10 --> SaveLead[Lưu Đánh Giá & Thông Báo Về Học Viên]
    Override --> SaveLead
    Redo --> SaveLead
    SaveLead --> P07

    %% 4. LUỒNG ADMIN (QUẢN TRỊ VIÊN TRI THỨC)
    CheckRole -->|Admin| P11[Trang Quản Trị Hệ Thống<br/>P11: Admin Console]
    P11 --> AdminArea{Khu Vực<br/>Cấu Hình?}

    AdminArea -->|Nạp Tri Thức Doanh Nghiệp| P12[Nạp Tài Liệu Doanh Nghiệp / Sản Phẩm<br/>P12: Enterprise Knowledge Base]
    P12 --> RAG_Ingest[RAG Ingestion Engine:<br/>Chunking & Embedding vào Vector DB]
    RAG_Ingest --> P12

    AdminArea -->|Kịch Bản & Rubric| P13[Studio Quản Lý Kịch Bản & Rubric<br/>P13: Scenario & Rubric Studio]
    P13 --> P11
```

## II. Luồng Xử Lý Của AI Agent (Agent Flow)

```mermaid
graph LR
    START((Start)) --> STT[Whisper STT:<br/>Chuyển Giọng Nói Thành Text]
    STT --> Vision[Vision AI:<br/>Bóc Tách Nụ Cười & Ánh Mắt]
    
    STT --> Agent[LangGraph Persona Node]
    Vision --> Agent

    Agent --> RAG{Cần Tra Cứu<br/>Tài Liệu Sản Phẩm?}
    RAG -->|Yes| VectorDB[(Vector Store<br/>ChromaDB / Qdrant)]
    VectorDB --> Agent

    RAG -->|No| GenResponse[LLM Sinh Phản Biện & Cảm Xúc]
    GenResponse --> FaceAnim[Mặt AI Cử Động Môi & Phát Audio]
    
    FaceAnim --> CheckEnd{Kết Thúc<br/>Hội Thoại?}
    CheckEnd -->|No| STT
    CheckEnd -->|Yes| RubricEval[Rubric Scoring Node:<br/>Chấm Điểm Lời Thoại & Biểu Cảm]
    RubricEval --> END((End))
```

---

## II. Chi Tiết Đặc Tả Các Trang (Page Specifications)

### 1. Luồng Của Nhân Viên Tập Sự (Trainee / Sales / CSKH)

| Mã Trang | Tên Trang | Mô Tả & Chức Năng UI | Luồng Đi Kế Tiếp (Next Action) |
| :--- | :--- | :--- | :--- |
| **P01** | **Trang Đăng Nhập (Login)** | Nhập tài khoản và mật khẩu được cấp. Hệ thống tự nhận diện Role để chuyển hướng. | Đăng nhập thành công ➔ Chuyển đến Dashboard theo quyền (P02, P07, hoặc P11). |
| **P02** | **Dashboard & Lộ Trình Huấn Luyện (Training Path)** | • Hiển thị cây kỹ năng/chặng đào tạo dựa trên lĩnh vực công ty (Xử lý từ chối giá ➔ Nắm bắt tính năng sản phẩm ➔ Kỹ thuật chốt deal).<br>• Điểm số trung bình qua các phiên.<br>• Kịch bản đề xuất cần rèn luyện hôm nay. | Bấm nút *Bắt đầu phiên luyện* ➔ Chuyển sang **P03**. |
| **P03** | **Kho Kịch Bản & Chọn Persona Khách Hàng** | • Chọn nhóm sản phẩm/ngành hàng (Ví dụ: BĐS, Gói phần mềm SaaS, Thẻ tín dụng, Xe điện...).<br>• Chọn chân dung khách hàng AI (Khách hàng khó tính ép giá, khách đa nghi chính sách bảo hành, khách so sánh đối thủ cạnh tranh...). | Bấm chọn kịch bản ➔ Chuyển sang **P04**. |
| **P04** | **Cấp Quyền Camera & Micro (Device Check)** | • Kiểm tra hoạt động của Microphone và Webcam trước khi phỏng vấn.<br>• Hiển thị màn hình soi gương (preview) khuôn mặt nhân viên. | Thiết bị sẵn sàng ➔ Bấm vào phòng chuyển sang **P05**. |
| **P05** | **Phòng Mock Interview Trực Diện AI (Video Arena)** | • **Khung trái (Khách hàng AI):** Avatar khuôn mặt AI cử động môi, chớp mắt, biểu cảm biến đổi (*Cau có ➔ Lắng nghe ➔ Thuyết phục*), phát âm thanh giọng nói và phụ đề.<br>• **Khung phải (Webcam Nhân viên):** Camera tracking khuôn mặt thời gian thực: phân tích nụ cười (% tươi tắn), tỷ lệ giao tiếp mắt (Eye Contact), và mức độ căng thẳng.<br>• **Trí tuệ nhân tạo:** AI truy xuất dữ liệu từ RAG (tài liệu Admin nạp) để phản biện sát thực tế sản phẩm công ty. | Bấm nút *Kết thúc & Chấm điểm* ➔ Chuyển sang **P06**. |
| **P06** | **Báo Cáo Đánh Giá & Phân Tích Camera (Evaluation Report)** | • **Điểm số tổng quan (thang 100):** Đánh giá theo bộ Rubric.<br>• **Chỉ số Camera:** Tần suất cười (%), duy trì Eye Contact (%), độ tự tin trước khách hàng gay gắt.<br>• **Phân tích hội thoại:** Trích xuất *Câu nói đắt giá* và *Câu nói cần sửa đổi*.<br>• Nút điều hướng: Luyện lại, Đổi tình huống, hoặc Gửi phiên cho Quản lý. | Bấm *Gửi Lead duyệt* ➔ Đẩy vào hàng chờ của Quản lý và quay về **P02**. |

---

### 2. Luồng Của Quản Lý / Huấn Luyện Viên (Sale Lead / Coach)

| Mã Trang | Tên Trang | Mô Tả & Chức Năng UI | Luồng Đi Kế Tiếp (Next Action) |
| :--- | :--- | :--- | :--- |
| **P07** | **Dashboard Đội Ngũ (Team Dashboard)** | • Tỷ lệ hoàn thành KPI luyện tập của nhân viên cấp dưới.<br>• Bản đồ năng lực và tiến độ chứng nhận.<br>• Bảng xếp hạng thành tích các nhân viên xuất sắc. | Bấm nút *Xem hàng chờ duyệt* ➔ Chuyển sang **P08**. |
| **P08** | **Danh Sách Học Viên & Hàng Chờ Duyệt (Review Queue)** | • Danh sách các phiên luyện vừa nộp của học viên.<br>• Trạng thái: *Chờ duyệt*, *Đã duyệt*, *Yêu cầu luyện lại*. | Bấm chọn một học viên ➔ Chuyển sang **P09**. |
| **P09** | **Thẩm Định Phiên Luyện Của Học Viên (Session Audit)** | • Trình phát lại video ghi lại từ camera của học viên kèm âm thanh.<br>• Bảng điểm AI chấm sẵn (điểm kỹ năng + chỉ số body language qua camera).<br>• Transcript chi tiết cuộc đàm thoại giữa học viên và AI khách hàng. | Lead quyết định hành động ➔ Chuyển sang **P10**. |
| **P10** | **Lưu Đánh Giá & Góp Ý (Coach Feedback)** | • Nhập nhận xét/lời khuyên cụ thể gửi trực tiếp đến nhân viên.<br>• Tính năng ghi đè điểm số (Override Score ±) nếu thấy AI chấm chưa sát.<br>• Tùy chọn: Duyệt điểm hoặc Gán bài tập bắt luyện lại. | Bấm xác nhận ➔ Lưu vào hệ thống và quay về **P07**. |

---

### 3. Luồng Của Quản Trị Viên Tri Thức (Admin)

| Mã Trang | Tên Trang | Mô Tả & Chức Năng UI | Luồng Đi Kế Tiếp (Next Action) |
| :--- | :--- | :--- | :--- |
| **P11** | **Admin Console (Trang Quản Trị Trung Tâm)** | Bảng điều hướng quản trị người dùng, phân quyền, cấu hình tri thức công ty và kịch bản huấn luyện. | Chọn chức năng cần cấu hình: **P12** hoặc **P13**. |
| **P12** | **Nạp Tri Thức Doanh Nghiệp (Custom Knowledge Base - RAG)** | • Tải lên tài liệu bất kỳ của công ty: PDF bảng giá, chính sách chiết khấu, tài liệu kỹ thuật sản phẩm, quy chuẩn dịch vụ CSKH, quy chế nội bộ...<br>• **RAG Ingestion:** Hệ thống tự động phân tách văn bản (chunking), tạo vector embedding lưu vào Vector DB làm cơ sở tri thức cho AI Persona và AI Chấm điểm. | Dữ liệu nạp xong sẵn sàng cho AI sử dụng trong mọi kịch bản. |
| **P13** | **Studio Quản Lý Kịch Bản & Cấu Hình Rubric** | • Trình tạo kịch bản: Đặt tính cách Persona, mức độ khó tính của khách hàng.<br>• Cấu hình Rubric: Thiết lập các tiêu chí chấm điểm và trọng số (%) phù hợp với đặc thù sản phẩm của doanh nghiệp. | Kích hoạt kịch bản ➔ Ngay lập tức xuất hiện tại **P03** cho nhân viên luyện tập. |

---

## III. Điểm Khác Biệt: Nền Tảng Huấn Luyện AI Đa Ngành (Universal AI Coach)

1. **Khả Năng Thích Ứng Theo Tài Liệu (RAG-Driven Persona & Knowledge):**
   - **Doanh nghiệp Bất động sản:** Nạp bảng hàng, mặt bằng dự án, chính sách hỗ trợ lãi suất ➔ AI đóng vai khách mua nhà đa nghi pháp lý.
   - **Công ty Công nghệ (SaaS / B2B):** Nạp tài liệu tính năng phần mềm, bảng so sánh đối thủ ➔ AI đóng vai Giám đốc CNTT khó tính soi tính bảo mật.
   - **Tổ chức Tài chính / Bảo hiểm:** Nạp biểu phí, điều khoản bảo hiểm ➔ AI đóng vai khách hàng lo ngại rủi ro thủ tục bồi thường.
   - **Bán lẻ / CSKH:** Nạp quy trình xử lý khiếu nại ➔ AI đóng vai khách hàng giận dữ vì sản phẩm lỗi.

2. **Công Nghệ Huấn Luyện Thực Chiến Toàn Diện:**
   - **Giọng nói (Speech):** Không dùng text chat gõ phím; buộc nhân viên luyện nói trực tiếp bằng âm thanh để rèn luyện ngữ điệu và phản xạ nhanh.
   - **Thị giác máy tính (Vision AI):** Mở camera để đo lường yếu tố phi ngôn ngữ (Body Language): phát hiện ánh mắt lảng tránh khi bị dồn dập, nụ cười thân thiện, và khả năng kiểm soát căng thẳng.
   - **Vòng lặp Human-in-the-Loop (HITL):** Quản lý (Lead) luôn là người chốt chặn cuối cùng, xem lại video và điều chỉnh điểm số để định hướng phát triển cho nhân viên.


## Luồng quản trị nền tảng đã triển khai (2026-10-11)

Admin hệ thống đăng nhập → hoàn tất đổi mật khẩu nếu bắt buộc → `/admin`.
Danh sách công ty → chi tiết → hồ sơ/vòng đời, onboarding, gói/quota, thanh toán,
tài khoản quản trị công ty và liên kết kích hoạt. Các mục toàn nền tảng gồm sử dụng,
gói/bảng giá, vận hành, nhật ký, thông báo, đội platform và bảo mật cá nhân.
Thao tác ảnh hưởng truy cập/dữ liệu có xác nhận, lý do; xóa công ty chờ ít nhất bảy ngày
và chỉ thực thi qua job bảo trì. Quyền và cấu hình ở
[platform-admin.md](../operations/platform-admin.md).


Thông báo platform → người dùng thuộc công ty nhận qua chuông bên phải trên cùng hàng
với tiêu đề trang hoặc tab luyện tập. Bấm chuông → danh sách → mở nội dung để đánh dấu
đã đọc, hoặc đánh dấu tất cả. Trạng thái đã đọc lưu trên trình duyệt theo tài khoản/công ty;
chưa đồng bộ giữa thiết bị. Có trạng thái rỗng/lỗi và nút tải lại.
