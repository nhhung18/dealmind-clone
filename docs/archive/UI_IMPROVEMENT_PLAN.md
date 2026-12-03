# 📋 Kế Hoạch Cải Thiện UI/UX & Tính Năng Hệ Thống - DealMind AI Agent

> Lưu trữ ngày 18/10/2026: kế hoạch/báo cáo lịch sử, không phải nguồn trạng thái hiện tại.
> Đối chiếu [STATUS.md](../STATUS.md) và [UI_FLOW.md](../UI_FLOW.md); checklist cũ không chứng minh tính năng đã hoàn tất.

> **Phiên bản:** 1.3 (Cập nhật chuyên sâu: Chuẩn hóa & Bổ sung Phân trang - Pagination cho toàn bộ 24 màn hình danh sách, Tái cấu trúc Role Sale/Trainee, Lịch sử phiên theo ảnh `preview_history_session.png`, Phòng luyện tập & Kiểm tra phần cứng, Collapsible Sidebar, Bỏ DEMO, và CRUD Dự án Full-stack)\
> **Nền tảng kỹ thuật:** Next.js 15 App Router, React 19, Tailwind CSS v4, FastAPI Backend, PostgreSQL/pgvector.\
> **Tài liệu tham chiếu:** [`docs/UI_FLOW.md`](../UI_FLOW.md), [`src/frontend/app/globals.css`](../../src/frontend/app/globals.css), [`docs/STATUS.md`](../STATUS.md)

---

## I. Lộ Trình Triển Khai Tổng Thể (Roadmap)

```mermaid
flowchart TD
    Phase1["Phase 1: Navigation & Sidebar Framework (All Roles)<br/>• Collapsible Sidebar (Thu gọn w-16 / Mở rộng w-64)<br/>• Xóa hoàn toàn chữ/mã DEMO ở Sidebar<br/>• Tái cấu trúc Menu Sidebar của Role Sale (Trainee)"]
    Phase2["Phase 2: Trainee Core Experience & Practice Suite<br/>• Phòng luyện tập: Bắt buộc Thiết lập, Disabled options, Icon Send, Nút mục tiêu checklist<br/>• Kiểm tra phần cứng: Gộp Mic & Cam tinh gọn<br/>• Gọi thoại UI tối giản (theo fe-improve-image/calling_UI.png)<br/>• Lịch sử phiên bảng gọn & Chi tiết phiên (theo fe-improve-image/preview_history_session.png)"]
    Phase3["Phase 3: Lead Workspace & Project Management (Full-stack)<br/>• Gộp Tài liệu dự án vào bên trong 'Dự án' & Xóa khỏi Sidebar Lead<br/>• Thêm - Sửa - Xóa dự án (Smart Hybrid Delete: FE, BE, DB)<br/>• Hàng đợi thẩm định P08 & Session Audit P09"]
    Phase4["Phase 4: Universal Pagination, Admin & Performance<br/>• Chuẩn hóa & Phân trang 24 màn hình danh sách (UI-PAG01)<br/>• RAG Knowledge Base Studio & Chunk Viewer<br/>• Rubric Weight Studio 100%<br/>• AI Tracing LangSmith Inspector"]

    Phase1 --> Phase2
    Phase1 --> Phase3
    Phase2 --> Phase4
    Phase3 --> Phase4
```

---

## II. Bảng Kế Hoạch Chi Tiết Theo Giai Đoạn

### Giai đoạn 1: Khung Điều Hướng, Sidebar & Cấu Trúc Menu Sale (All Roles)
*Thời lượng dự kiến: 1 - 2 tuần | Trọng tâm: Navigation, Collapsible Sidebar, Bỏ nhãn DEMO, Tái cấu trúc Menu Sale.*

| Mã Task | Hạng mục / Thành phần | Màn hình áp dụng | Vấn đề hiện tại | Mục tiêu & Giải pháp cải tiến UI | Mức độ ưu tiên | Tiêu chí nghiệm thu (DoD) |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **UI-FONT01** | **Chuyển Đổi Toàn Bộ Font Chữ Sang Be Vietnam Pro** | Toàn bộ ứng dụng (`layout.tsx`, `globals.css`, components) | Hệ thống đang dùng pha trộn Open Sans và Source Serif 4; dấu thanh tiếng Việt hiển thị chưa đồng bộ và chưa tối ưu thẩm mỹ hiện đại. | • Tích hợp `Be_Vietnam_Pro` từ `next/font/google` (hỗ trợ subsets `latin`, `vietnamese`, weights 300-800).<br>• Cập nhật Design Tokens: `--font-display` và `--font-body` sang `var(--font-be-vietnam-pro)`.<br>• Hợp nhất các thẻ `font-serif` cũ sang Be Vietnam Pro italic.<br>• Tối ưu line-height và letter-spacing cho dấu thanh tiếng Việt. | **P0 (Must)** | • 100% văn bản và tiêu đề hiển thị font Be Vietnam Pro chuẩn sắc nét.<br>• Không lỗi nhảy layout (CLS < 0.05).<br>• `npm run typecheck` và `npm run build` thành công. |
| **UI-NAV01** | **Collapsible Sidebar (Chức năng Thu gọn / Mở rộng)** | Sidebar máy tính (`components/app/AppNav.tsx`, `layout.tsx`) | Sidebar hiện cố định độ rộng `w-64`, chiếm nhiều diện tích ngang trên laptop (13-14 inch), không thể thu gọn để tập trung không gian làm việc. | • Bổ sung nút toggle thu gọn (Collapse/Expand) ở đầu hoặc chân Sidebar.<br>• **Trạng thái thu gọn (`w-16`/`w-20`):** Chỉ hiển thị Icon căn giữa, ẩn nhãn chữ và tiêu đề nhóm; khi hover vào từng Icon sẽ hiển thị Floating Tooltip chứa Tên chức năng và Mô tả ngắn.<br>• Lưu trạng thái (`isCollapsed`) vào `localStorage` hoặc Cookie để ghi nhớ khi chuyển trang.<br>• Chuyển đổi mượt mà với Tailwind transition (`transition-all duration-300`). | **P0 (Must)** | • Thu gọn và mở rộng mượt mà không vỡ layout vùng nội dung chính.<br>• Tooltip hiển thị đúng vị trí khi hover vào icon ở trạng thái thu gọn.<br>• F5 tải lại trang vẫn giữ nguyên trạng thái đã chọn. |
| **UI-NAV02** | **Loại Bỏ Mục & Mã DEMO Ở Sidebar (All Roles)** | Sidebar Header / Company Badge (`AppNav.tsx`) | Góc trên sidebar hiển thị mã định danh `DEMO` thô (`company.id`), tạo cảm giác đây là bản chạy thử nghiệm tạm thời, thiếu chuyên nghiệp. | • Loại bỏ dòng hiển thị mã `DEMO` / badge demo ở sidebar cho toàn bộ vai trò (`trainee`, `lead`, `company_admin`, `admin`).<br>• Hiển thị tên công ty thực tế một cách trang trọng; nếu không có tên thì ẩn hoàn toàn mã định danh thô.<br>• Đảm bảo giao diện mang tính chất Enterprise sẵn sàng bàn giao khách hàng. | **P0 (Must)** | • Hoàn toàn không còn chữ/mã "DEMO" xuất hiện ở thanh sidebar trên mọi tài khoản.<br>• Khối công ty hiển thị gọn gàng, tinh tế với logo hoặc avatar chữ cái đầu. |
| **UI-NAV03** | **Tái Cấu Trúc Menu Sidebar Của Role Sale (Trainee)** | Menu Sale (`src/frontend/lib/app-nav.ts`) | Cấu trúc menu hiện tại chưa tối ưu theo tần suất thao tác của Sale: mục luyện tập bị đẩy xuống dưới "Tổng quan", "Bảng điều khiển" và "Dự án" dư thừa đối với Sale. | **Sắp xếp và đổi tên lại toàn bộ nhóm menu Sale:**<br>1. **Nhóm 1 (Đẩy lên đầu): "Luyện tập"**<br>&nbsp;&nbsp;• *Phòng luyện tập* (`/trainee/phong-luyen`) — Đẩy lên vị trí số 1.<br>&nbsp;&nbsp;• *Lộ trình huấn luyện* (`/trainee/lo-trinh`).<br>2. **Nhóm 2: "Tài liệu"** (Đổi tên từ "Dự án và Tài liệu"):<br>&nbsp;&nbsp;• *Xóa mục "Bảng điều khiển"* (`/trainee`).<br>&nbsp;&nbsp;• *Xóa mục "Dự án"* (`/trainee/du-an`).<br>&nbsp;&nbsp;• *Tài liệu sản phẩm* (`/trainee/tai-lieu`).<br>3. **Nhóm 3: "Kết quả":**<br>&nbsp;&nbsp;• *Lịch sử phiên* (`/trainee/tien-bo` hoặc `/trainee/lich-su`) — Đổi tên từ "Lịch sử & tiến bộ" và đẩy lên đầu nhóm.<br>&nbsp;&nbsp;• *Phân tích* (`/trainee/bao-cao`) — Đổi tên từ "Báo cáo phiên".<br>&nbsp;&nbsp;• *Góp ý của trưởng nhóm* (`/trainee/gop-y`).<br>4. **Nhóm 4: "Chứng nhận":**<br>&nbsp;&nbsp;• *Chứng nhận dự án* (`/trainee/chung-nhan`). | **P0 (Must)** | • Thứ tự menu trên sidebar của Role Sale hiển thị chính xác 100% theo đặc tả mới.<br>• Không còn mục "Dự án" trong menu của Trainee.<br>• Truy cập `/trainee` tự động chuyển hướng sang `/trainee/phong-luyen`. |

---

### Giai đoạn 2: Trải Nghiệm Học Viên & Bộ Công Cụ Luyện Tập (Trainee Core Suite)
*Thời lượng dự kiến: 2 - 3 tuần | Trọng tâm: Phòng luyện tập, Kiểm tra phần cứng, Lịch sử phiên & Chi tiết phiên.*

| Mã Task | Hạng mục / Thành phần | Màn hình áp dụng | Vấn đề hiện tại | Mục tiêu & Giải pháp cải tiến UI | Mức độ ưu tiên | Tiêu chí nghiệm thu (DoD) |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **UI-T01** | **Kiểm Tra Phần Cứng Tinh Gọn (Gộp Mic & Cam)** | Màn hình kiểm tra thiết bị (`/trainee/practice/check` hoặc Modal trong Phòng luyện) | Hiện tại kiểm tra micro và bật camera nằm rời rạc, giao diện rườm rà nhiều chữ hướng dẫn. | • Gộp chung thành một khối duy nhất mang tên **"Kiểm tra phần cứng"**.<br>• Thiết kế tối giản, trực quan:<br>&nbsp;&nbsp;+ **Phần Micro:** Thanh sóng âm (Audio level meter) phản hồi thời gian thực khi học viên nói thử vào mic.<br>&nbsp;&nbsp;+ **Phần Camera:** Khung xem trước (Camera preview) nhỏ gọn kèm nút Bật/Tắt cam.<br>&nbsp;&nbsp;+ Đèn trạng thái xanh/đỏ báo hiệu thiết bị sẵn sàng. | **P0 (Must)** | • Giao diện gọn gàng, test nhanh chỉ trong 5 giây.<br>• Bắt lỗi và hướng dẫn mở quyền rõ ràng nếu trình duyệt chặn mic/cam. |
| **UI-T02** | **Cải Tiến Sâu Phòng Luyện Tập (Setup & Execution Flow)** | Phòng luyện tập (`/trainee/phong-luyen`, `PracticeRoom.tsx`, `CallRoom.tsx`) | Học viên vào thẳng phòng khi chưa thiết lập kịch bản; các mục tiêu choáng nhiều diện tích; nút gửi tin nhắn dùng chữ thô. | **1. Luồng Thiết Lập Bắt Buộc:**<br>• Khi mới vào phòng, 2 option **"Nhắn tin"** và **"Gọi thoại"** sẽ bị **mờ đi (disabled) và không bấm được**.<br>• Học viên bắt buộc phải cấu hình phần "Thiết lập" (Dự án, Kịch bản, Chân dung khách).<br>• Đổi nút *"Xác nhận"* thành **"Thiết lập"**.<br>• Sau khi bấm "Thiết lập", 2 option mới sáng lên (kích hoạt) để chọn vào luyện.<br>**2. Cải Tiến Chế Độ Nhắn Tin:**<br>• **Mục tiêu rèn luyện:** Thu gọn thành 1 nút nhỏ (ví dụ: `🎯 Mục tiêu (3)`). Khi ấn vào sẽ xổ ra Popover/Dropdown hiển thị danh sách nhiệm vụ.<br>• **Checklist tự động:** Tự động đánh dấu tích xanh `[x]` khi học viên đạt được nhiệm vụ/tiêu chí trong lúc đối thoại.<br>• **Khung chat:** Thay chữ "Gửi" bằng **Icon Send** (máy bay giấy `SendIcon`).<br>**3. Cải Tiến Chế Độ Gọi Thoại:**<br>• Xóa bỏ mục *Kịch bản cuộc gọi* và *Dịch vụ nhận diện giọng nói* (STT selector) rườm rà.<br>• Mục tiêu rèn luyện làm tương tự Nhắn tin (nút nhỏ xổ checklist tự động).<br>• Layout cuộc gọi tối giản, sang trọng theo ảnh mẫu [`fe-improve-image/calling_UI.png`](../fe-improve-image/calling_UI.png). | **P0 (Must)** | • 2 option Nhắn tin/Gọi thoại bị disabled cho đến khi bấm "Thiết lập".<br>• Nút mục tiêu xổ checklist tự động tích khi hoàn thành nhiệm vụ.<br>• Nút gửi chat hiển thị Icon Send chuẩn UI hiện đại.<br>• Gọi thoại bỏ sạch dropdown kỹ thuật thừa. |
| **UI-T03** | **Bảng Danh Sách "Lịch Sử Phiên" Tinh Gọn** | Màn hình Lịch sử phiên (`/trainee/tien-bo` hoặc `/trainee/lich-su`) | Hiện có nhiều biểu đồ và phân tích chung rườm rà, che lấp danh sách lịch sử các phiên luyện thực tế. | • Xóa sạch các phần biểu đồ phân tích rườm rà ở trang này (chuyển phần phân tích sang trang riêng "Phân tích").<br>• Thiết kế **Bảng danh sách lịch sử các phiên** rõ ràng, chỉ hiển thị đúng các cột sau:<br>&nbsp;&nbsp;1. **Thời gian bắt đầu** (VD: *12/10/2026 14:30* hoặc *38m ago*)<br>&nbsp;&nbsp;2. **Khoảng thời gian** (VD: *03:45*)<br>&nbsp;&nbsp;3. **Bên bán** (VD: *Hùng Nguyễn*)<br>&nbsp;&nbsp;4. **Bên mua** (VD: *Michael Thompson AI*)<br>&nbsp;&nbsp;5. **Kiểu khách hàng** (VD: *VP of Engineering @ CodePilot, Cold Call*)<br>&nbsp;&nbsp;6. **Điểm / 100** (VD: *85/100* kèm badge màu sắc tương ứng)<br>• Cột cuối cùng: **Nút "Xem chi tiết"** (hoặc `→`) trên mỗi dòng để mở trang chi tiết phiên. | **P0 (Must)** | • Bảng dữ liệu sạch sẽ, tải nhanh, phân trang rõ ràng.<br>• Đầy đủ 6 cột dữ liệu chuẩn theo yêu cầu.<br>• Nhấp vào nút "Xem chi tiết" dẫn sang trang chi tiết phiên. |
| **UI-T04** | **Trang Chi Tiết Phiên (Chuẩn theo ảnh `fe-improve-image/preview_history_session.png`)** | Màn hình xem lại phiên (`/trainee/sessions/[id]`) | Màn hình báo cáo phiên hiện tại chia tab rời rạc, chưa có Audio Player đồng bộ và Scorecard dạng thẻ lưới. | **Xây dựng giao diện mới khớp 100% ảnh [`fe-improve-image/preview_history_session.png`](../fe-improve-image/preview_history_session.png):**<br>**1. Header Bar:**<br>• Nút quay lại `< Back`<br>• Pill *Rep* (Bên bán): Avatar + Tên<br>• Pill *Buyer* (Bên mua): Avatar + Tên [AI]<br>• Tag kịch bản (VD: `❄️ Cold Call`)<br>• Thời gian thực hiện (VD: `38m ago`)<br>• Điểm tổng: `Score: X/100`<br>• Nút hành động: `Talk with AI` & `Start new call`<br>**2. Layout 2 Cột (Split View):**<br>• **Cột trái:**<br>&nbsp;&nbsp;+ *Audio Player bar:* Nút Play/Pause, timeline tua `00:00`, âm lượng, nút tải audio.<br>&nbsp;&nbsp;+ *Transcript:* Thanh tìm kiếm từ khóa, nút Copy, nút Download; bong bóng chat 2 bên (AI bên trái, Rep bên phải) kèm timestamp.<br>• **Cột phải:**<br>&nbsp;&nbsp;+ Các Tabs: `Feedback`, `Analytics`, `Leaderboard` (locked), `Objections`.<br>&nbsp;&nbsp;+ Tab `Feedback`: Hexagon Score Badge, thẻ tóm tắt khách AI, mục *What to improve* (Cần cải thiện), mục *What went well* (Điểm làm tốt).<br>&nbsp;&nbsp;+ Khung **Scorecard** chia lưới các nhóm tiêu chí (Opener, Discovery, Social Proof, Takeaway...) kèm icon đạt/không đạt (xanh/đỏ) và điểm thành phần. | **P0 (Must)** | • Giao diện khớp thiết kế mẫu `preview_history_session.png` tối thiểu 95%.<br>• Audio Player tua và đồng bộ mượt mà với Transcript.<br>• Scorecard hiển thị chi tiết tiêu chí chấm điểm và phản hồi từ AI. |

---

### Giai đoạn 3: Trải Nghiệm Lead & Quản Trị Dự Án Toàn Diện (Lead Workspace & Project Management)
*Thời lượng dự kiến: 2 - 3 tuần | Trọng tâm: Tái cấu trúc menu Lead, Quản lý tài liệu trong Dự án, Full-stack CRUD Dự án.*

| Mã Task | Hạng mục / Thành phần | Màn hình áp dụng | Vấn đề hiện tại | Mục tiêu & Giải pháp cải tiến UI & Hệ Thống | Mức độ ưu tiên | Tiêu chí nghiệm thu (DoD) |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **ARCH-L01** | **Tích hợp Tài Liệu vào 'Dự Án' & Xóa khỏi Sidebar Lead** | Sidebar Lead (`app-nav.ts`) & Màn hình Dự án (`/lead/du-an`) | "Tài liệu dự án" nằm riêng lẻ ở Sidebar (`/lead/tai-lieu`), tách rời khỏi ngữ cảnh "Dự án" (`/lead/du-an`), khiến Lead phải nhảy qua lại giữa 2 trang. | • **Sidebar:** Xóa mục "Tài liệu dự án" khỏi menu Lead.<br>• **Trang Dự Án:** Tích hợp trực tiếp quản lý tài liệu vào trang Dự Án dưới dạng Tab chuyên biệt bên trong chi tiết dự án `/lead/du-an/[id]`.<br>• Tái sử dụng component `ProjectDocuments` ngay tại tab này: tải lên file (PDF/TXT/MD), xem trước, sửa metadata, theo dõi chunking RAG. | **P0 (Must)** | • Không còn mục "Tài liệu dự án" trên sidebar của Lead.<br>• Truy cập `/lead/du-an/[id]` có Tab Tài liệu đầy đủ tính năng.<br>• Route cũ `/lead/tai-lieu` tự động redirect 308 về `/lead/du-an`. |
| **CRUD-P01** | **Thêm - Sửa - Xóa Dự Án (Full-Stack FE, BE, DB)** | Toàn luồng Dự án Lead (`/lead/du-an`, API Backend, DB Models) | Hiện tại Lead không có quyền tự tạo, chỉnh sửa hoặc đóng/xóa dự án; tính năng này bị bó hẹp ở Company Admin. | **Triển khai toàn diện 3 tầng:**<br>• **Database (DB):** Bảng `projects` và liên kết `team_projects`.<br>• **Cơ chế Xóa Kết Hợp Thông Minh (Smart Hybrid Delete):**<br>&nbsp;&nbsp;+ *Dự án chưa có dữ liệu:* Thực hiện **Hard Delete** xóa vĩnh viễn khỏi DB.<br>&nbsp;&nbsp;+ *Dự án đã có dữ liệu (bài luyện, điểm số, tài liệu):* Tự động chuyển sang **Soft Delete** (đổi `status = 'closed'`) để bảo toàn 100% kết quả của học viên.<br>• **Backend (BE):** Xây dựng các API cho Lead: `POST /api/v1/lead/projects`, `PATCH /api/v1/lead/projects/{id}`, `DELETE /api/v1/lead/projects/{id}` kèm ghi `audit_log`.<br>• **Frontend (FE):** Nút **"+ Thêm dự án mới"** kèm Modal nhập thông tin; menu thao tác `...` (Sửa, Xóa có modal xác nhận rõ ràng). | **P0 (Must)** | • DB: Migration an toàn, không mất dữ liệu.<br>• BE: Đầy đủ 3 endpoint RESTful, validate dữ liệu chặt chẽ, test coverage ≥ 90%, ghi audit log.<br>• FE: UI Modal mượt mà, phản hồi Toast ngay lập tức, tự động cập nhật danh sách không cần F5. |
| **UI-L01** | **Hàng Đợi Thẩm Định & Bộ Lọc Nhanh (P08)** | Hàng chờ duyệt (`/lead/hang-doi`) | Danh sách phiên nộp dài, bộ lọc trạng thái và tìm kiếm học viên còn cồng kềnh. | • Bổ sung bộ lọc nhanh bằng Chip/Tag: *Cần duyệt gấp*, *Có khiếu nại (Appeal)*, *Điểm dưới chuẩn*.<br>• Hiển thị ngay cột cảnh báo lỗi Fact-check để Lead ưu tiên thẩm định. | **P1 (Should)** | • Lọc tức thì trên client/API, lưu trạng thái lọc lên URL query params để chia sẻ link được. |
| **UI-L02** | **Session Audit - Video & Transcript Sync (P09)** | Màn hình thẩm định phiên (`/lead/sessions/[id]`) | Video và đoạn chat tách biệt; Lead phải cuộn tìm lượt nói tương ứng với mốc thời gian trên video. | • Tích hợp Timestamp đồng bộ: bấm vào câu thoại trong transcript tự động tua video đến đúng giây đó.<br>• Đánh dấu marker đỏ trên thanh tiến trình video tại các câu nói bị trừ điểm hoặc có lỗi thông tin. | **P1 (Should)** | • Nhấp vào câu thoại tua video chính xác trong biên độ ±1 giây.<br>• Hiển thị marker trực quan trên thanh tiến trình phát video. |

---

### Giai đoạn 4: Phân Trang Toàn Hệ Thống & Quản Trị Vận Hành (Universal Pagination & Admin Suite)
*Thời lượng dự kiến: 2 tuần | Trọng tâm: Phân trang chuẩn hóa 24 màn hình, RAG Studio, Rubric Studio, AI Tracing LangSmith.*

| Mã Task | Hạng mục / Thành phần | Màn hình áp dụng | Vấn đề hiện tại | Mục tiêu & Giải pháp cải tiến UI | Mức độ ưu tiên | Tiêu chí nghiệm thu (DoD) |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **UI-PAG01** | **Chuẩn Hóa & Bổ Sung Phân Trang (Pagination) Toàn Hệ Thống** | 24 màn hình danh sách/bảng trên cả 4 Role (`trainee`, `lead`, `cong-ty`, `admin`) | Hầu hết các màn hình đang render toàn bộ danh sách (unbounded lists), gây giật lag và cuộn trang quá dài khi dữ liệu tăng; màn hình platform chỉ có 2 nút phân trang thô sơ. | • Xây dựng Component `Pagination` dùng chung chuẩn Design Tokens DealMind: hỗ trợ First, Prev, Next, Last, Dãy số trang thông minh kèm ellipsis (`...`), Bộ chọn số mục/trang (`10/20/50`), tóm tắt số lượng, và responsive mobile.<br>• Xây dựng Custom Hook `usePagination<T>` (Client mode) và chế độ Server URL mode (`offset`/`limit`).<br>• Tích hợp phân trang phủ 100% tất cả 24 màn hình danh sách/bảng/card grid trên toàn bộ 4 vai trò. | **P0 (Must)** | • Hoàn thành component `Pagination` và hook `usePagination`.<br>• 100% 24 màn hình danh sách có thanh phân trang hoạt động chuẩn.<br>• Giữ trạng thái tìm kiếm/bộ lọc khi chuyển trang.<br>• `npm run typecheck` & `npm run build` không lỗi. |
| **UI-A01** | **RAG Knowledge Base Upload & Chunk Viewer (P12)** | Nạp tài liệu tri thức (`/cong-ty/tai-lieu`) | Trạng thái nạp file/chunking xử lý nền chưa có thanh tiến độ (Progress bar); xem đoạn chunk còn thô. | • Thêm Stepper trực quan: *Tải lên* ➔ *Trích xuất text* ➔ *Phân đoạn (Chunking)* ➔ *Vector Embedding* ➔ *Sẵn sàng*.<br>• Trình xem đoạn chunk có bộ lọc tìm kiếm text và hiển thị số token của từng đoạn. | **P1 (Should)** | • Trạng thái cập nhật tự động (Polling/SSE) không cần F5 trang.<br>• Xem trước được định dạng Markdown và file PDF gốc cạnh nhau. |
| **UI-A02** | **Rubric & Weight Studio 100% (P13)** | Quản lý khung chấm điểm (`/cong-ty/khung-danh-gia`) | Khi chỉnh trọng số (%) 4 trục, người dùng dễ bị lệch tổng 100% gây lỗi lưu. | • Thêm thanh tiến độ tổng trọng số (Weight Balance Bar): Hiển thị màu xanh khi đủ đúng 100%, màu vàng/đỏ khi thiếu/thừa kèm số % chênh lệch.<br>• Nút *Tự động cân bằng* chia đều % cho các tiêu chí. | **P1 (Should)** | • Khóa nút *Lưu phiên bản mới* nếu tổng khác 100%.<br>• Hiển thị bản tóm tắt so sánh với phiên bản rubric cũ trước khi xác nhận. |
| **UI-A03** | **AI Tracing & Cost Inspector** | Quản trị nền tảng (`/admin/ai-tracing`) | Cây cuộc gọi (Call tree steps) nhiều tầng khó đọc trên màn hình hẹp; chi phí ước tính cần phân biệt rõ đơn vị. | • Tối ưu bảng hiển thị các bước con dạng Tree-grid có thể thu gọn/mở rộng.<br>• Nhãn cảnh báo màu vàng rõ ràng cho các token chưa định giá; sao chép Request ID bằng 1 click. | **P2 (Could)** | • Render danh sách 200 bước mượt mà không đơ UI.<br>• Hỗ trợ sao chép nhanh Request ID và Trace UUID vào clipboard bằng 1 click. |

---

## III. Đặc Tả Chi Tiết Các Màn Hình Mẫu

### 1. Đặc Tả Màn Hình Chi Tiết Phiên (Tham Chiếu Ảnh `fe-improve-image/preview_history_session.png`)

```mermaid
graph TD
    subgraph HeaderBar["Header Bar"]
        BackBtn["< Back"] --- RepPill["Rep: Hùng Nguyễn"] --- BuyerPill["Buyer: Michael Thompson [AI]"] --- Tag["❄️ Cold Call"] --- Time["38m ago"] --- Score["Score: 0/100"] --- ActionBtns["Talk with AI / Start new call"]
    end

    subgraph SplitView["Body Layout (Split View)"]
        subgraph LeftCol["Cột Trái: Audio & Transcript (45%)"]
            AudioPlayer["Audio Player Bar (Play/Pause, Scrubber 00:00, Vol, Download)"]
            TranscriptSearch["Transcript Search + Copy + Download"]
            ChatBubbles["Chat Bubbles (AI Buyer bên trái | Rep bên phải kèm Timestamp)"]
            AudioPlayer --> TranscriptSearch --> ChatBubbles
        end

        subgraph RightCol["Cột Phải: Feedback & Scorecard (55%)"]
            TabNav["Tabs: [Feedback] · Analytics · Leaderboard · Objections"]
            AIInsight["Card Tổng Kết: Hexagon Score Badge + Info Khách AI + What to improve + What went well"]
            ScorecardGrid["Scorecard Grid: Opener (0/2), Discovery (0/1), Social Proof (0/2), Takeaway (0/2)..."]
            TabNav --> AIInsight --> ScorecardGrid
        end
    end

    HeaderBar --> SplitView
```

- **Quy cách chi tiết:**
  - **Audio Player Bar:** Tích hợp trình phát âm thanh phiên luyện với waveform hoặc progress bar mượt mà. Bấm vào mốc thời gian trên timeline sẽ đồng bộ cuộn đến vị trí chat tương ứng.
  - **Transcript Search:** Ô tìm kiếm từ khóa trong cuộc hội thoại (lọc highlight trực tiếp các từ khóa).
  - **Scorecard Rubric Grid:** Chia thành lưới 2 cột các nhóm kỹ năng:
    + Mỗi nhóm có tên kỹ năng và tỷ lệ điểm (ví dụ: `Opener 0/2`).
    + Từng tiêu chí con hiển thị icon trạng thái (dấu tick xanh hoặc dấu `x` đỏ) kèm điểm số thành phần và mũi tên `>` để xem phân tích chi tiết.

---

### 2. Đặc Tả Phòng Luyện Tập & Chế Độ Gọi Thoại (Tham Chiếu Ảnh `fe-improve-image/calling_UI.png`)

- **Bước 1: Thiết lập bắt buộc:**
  - Học viên vào `/trainee/phong-luyen`, 2 card *"Nhắn tin"* và *"Gọi thoại"* bị phủ lớp mờ (opacity 50%, pointer-events-none, cursor-not-allowed) kèm biểu tượng ổ khóa.
  - Box *"Thiết lập"* ở vị trí trung tâm yêu cầu chọn: Dự án, Kịch bản, Chân dung khách.
  - Nút bấm mang nhãn: **"Thiết lập"**. Sau khi chọn đủ và bấm nút, hệ thống lưu cấu hình và mở khóa (unlock) 2 card Nhắn tin và Gọi thoại.
- **Bước 2: Giao diện Gọi thoại (Call Room):**
  - **Hình nền:** Nền chủ đề dịu mắt (Frosted glass / Abstract gradient).
  - **Khung hiển thị:** 2 thẻ kích thước lớn bo tròn 24px (`rounded-3xl`):
    + **Thẻ Khách AI (Trái):** Ảnh đại diện chất lượng cao, Tên khách hàng + badge `[AI]`, Chức danh & Công ty, các badge tính cách (VD: `Nice`, `Cold Call`). Hiệu ứng vòng sóng âm phát sáng xung quanh avatar khi AI đang nói.
    + **Thẻ Học Viên (Phải):** Avatar chữ cái đầu (VD: `H`), Tên học viên `(You)`. Hiệu ứng sóng âm khi học viên nói.
  - **Thanh điều khiển dưới cùng (Bottom Bar):**
    + Timer hiển thị thời lượng cuộc gọi (VD: `00:00` đếm tiến).
    + Nút **"End Call"** màu đỏ nổi bật (`bg-red-600 hover:bg-red-700 text-white font-semibold px-6 py-2.5 rounded-xl`).
    + Nút nhỏ **"Mục tiêu"**: Nhấp vào xổ ra popover danh sách nhiệm vụ tự động tích xanh khi AI nhận diện học viên đã thực hiện thành công.

---

### 3. Đặc Tả Bảng Lịch Sử Phiên Của Role Sale

- **Đường dẫn:** `/trainee/tien-bo` (hoặc alias `/trainee/lich-su`).
- **Cấu trúc bảng (6 cột chuẩn):**

| Cột | Tiêu đề | Kiểu dữ liệu | Minh họa hiển thị |
| :---: | :--- | :--- | :--- |
| **1** | Thời gian bắt đầu | DateTime / Relative | `12/10/2026 14:30` (hoặc `38m ago`) |
| **2** | Khoảng thời gian | Duration (mm:ss) | `03:45` |
| **3** | Bên bán | String | `Hùng Nguyễn` |
| **4** | Bên mua | String + Badge | `Michael Thompson` <span style="background:#e0f2fe;color:#0369a1;padding:2px 6px;border-radius:4px;font-size:11px;">AI</span> |
| **5** | Kiểu khách hàng | String + Tags | `VP of Engineering @ CodePilot` · *Cold Call* |
| **6** | Điểm / 100 | Number + Badge | `85/100` (Badge Xanh: ≥80, Vàng: 60-79, Đỏ: <60) |
| **Thao tác** | Xem chi tiết | Action Button | Nút `Xem chi tiết →` mở trang theo mẫu `preview_history_session.png` |

---

## IV. Kế Hoạch Chuẩn Hóa & Bổ Sung Phân Trang (Pagination) Toàn Hệ Thống

### 1. Kiến Trúc Kỹ Thuật (Component & Hook Architecture)

```mermaid
flowchart TD
    subgraph Core["Core Pagination Module (src/frontend/components/app/Pagination.tsx)"]
        Comp["Component: Pagination<br/>• First / Prev / Page Numbers / Next / Last<br/>• Ellipsis [1] ... [4] [5*] [6] ... [20]<br/>• Page Size Selector (10, 20, 50)<br/>• Summary: 'Hiển thị X - Y trên tổng Z mục'<br/>• Mobile Compact: 'Trước · Trang X/Y · Sau'"]
        ClientHook["Custom Hook: usePagination<T><br/>• Input: items T[], pageSize<br/>• Output: pagedItems T[], page, totalPages, goToPage, setPageSize<br/>• Auto-reset về trang 1 khi lọc hoặc tìm kiếm"]
        ServerMode["URL Mode (Server / Query Params)<br/>• Sync URL params: ?page=X&pageSize=Y hoặc ?offset=X&limit=Y<br/>• Bảo lưu các query params hiện có (?q=, ?filter=)"]
    end

    subgraph ConsumerPages["24 Màn Hình Áp Dụng (4 Roles)"]
        Trainee["Role Sale (Trainee) - 4 Màn hình<br/>• Lịch sử phiên (10/trang)<br/>• Tài liệu sản phẩm (10/trang)<br/>• Góp ý của Lead (10/trang)<br/>• Chứng nhận dự án (10/trang)"]
        Lead["Role Trưởng Nhóm (Lead) - 9 Màn hình<br/>• Danh sách dự án & Tài liệu dự án<br/>• Hàng đợi thẩm định & Danh sách nhân sự<br/>• Duyệt ứng viên & Góp ý & Giao bài<br/>• Thư viện kịch bản & Tiến độ chứng nhận"]
        Company["Role Quản Trị Công Ty (Admin) - 6 Màn hình<br/>• Tài khoản & phân quyền (15/trang)<br/>• Cơ cấu đội nhóm (8/trang)<br/>• Kho tài liệu tri thức RAG (15/trang)<br/>• Kịch bản & Persona (10/trang)<br/>• Lịch sử Rubric (10/trang)<br/>• Nhật ký công ty (20/trang)"]
        Platform["Role Quản Trị Nền Tảng (Platform) - 5 Màn hình<br/>• Danh sách công ty (Bento & Table)<br/>• LangSmith AI Tracing Runs<br/>• Nhật ký nền tảng<br/>• Thông báo hệ thống & Admins"]
    end

    Comp --> Trainee
    ClientHook --> Trainee
    Comp --> Lead
    ClientHook --> Lead
    Comp --> Company
    ClientHook --> Company
    Comp --> Platform
    ServerMode --> Platform
```

### 2. Danh Sách Khảo Sát Toàn Bộ 24 Màn Hình Cần Phân Trang

| STT | Vai trò (Role) | Đường dẫn (URL) | Component giao diện | Nguồn dữ liệu & Loại danh sách | Page Size mặc định | Cơ chế phân trang | Ghi chú & Cải tiến UI |
| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| **1** | **Sale (Trainee)** | `/trainee/tien-bo` | `src/frontend/app/(app)/trainee/tien-bo/page.tsx` | Bảng Lịch sử phiên (`MySessionRow[]`) | **10** | Client-Side | Giúp bảng gọn gàng 10 dòng/trang, hỗ trợ chọn 20/50 khi sale luyện nhiều phiên. |
| **2** | **Sale (Trainee)** | `/trainee/tai-lieu` | `src/frontend/components/app/trainee/StudyView.tsx` | Lưới thẻ Tài liệu sản phẩm (`StudyDocuments["documents"]`) | **8 hoặc 10** | Client-Side | Giữ nguyên bộ lọc Đã đọc / Chưa đọc / Bắt buộc, phân trang sau khi lọc. |
| **3** | **Sale (Trainee)** | `/trainee/gop-y` | `src/frontend/components/app/trainee/InboxView.tsx` | Danh sách thẻ Góp ý của Lead (`FeedbackItem[]`) | **10** | Client-Side | Tránh cuộn dài vô tận khi nhận nhiều phản hồi từ Lead. |
| **4** | **Sale (Trainee)** | `/trainee/chung-nhan` | `src/frontend/app/(app)/trainee/chung-nhan/page.tsx` | Danh sách dự án & chứng nhận | **10** | Client-Side | Danh sách thẻ dự án đạt/chưa đạt của học viên. |
| **5** | **Trưởng nhóm (Lead)** | `/lead/du-an` | `src/frontend/components/app/lead/ProjectsView.tsx` | Lưới thẻ Dự án phụ trách (`Project[]`) | **8 hoặc 12** | Client-Side | Grid 2 cột responsive, chuyển trang mượt mà. |
| **6** | **Trưởng nhóm (Lead)** | `/lead/du-an/[project]?tab=tai-lieu` | `src/frontend/components/app/lead/ProjectDocuments.tsx` | Bảng Tài liệu trong chi tiết dự án | **10** | Client-Side | Quản lý danh sách tài liệu thuộc từng dự án. |
| **7** | **Trưởng nhóm (Lead)** | `/lead/hang-doi` | `src/frontend/components/app/lead/QueueView.tsx` | Bảng Hàng đợi thẩm định (`QueueItem[]`) | **15** | Client-Side (sync URL) | Đảm bảo kết hợp chuẩn với bộ lọc Chip (overdue, appeal...). |
| **8** | **Trưởng nhóm (Lead)** | `/lead/nhan-su` | `src/frontend/components/app/lead/PeopleView.tsx` | Bảng Danh sách nhân sự / học viên (`LeadMember[]`) | **15** | Client-Side | Quản lý danh sách nhân sự nhóm không bị kéo trang quá dài. |
| **9** | **Trưởng nhóm (Lead)** | `/lead/duyet-sale` | `src/frontend/components/app/lead/CandidatesView.tsx` | Bảng Ứng viên mới chờ duyệt | **10** | Client-Side | Quản lý hàng chờ tuyển dụng/duyệt vào nhóm. |
| **10** | **Trưởng nhóm (Lead)** | `/lead/gop-y` | `src/frontend/components/app/lead/FeedbackView.tsx` | Danh sách lịch sử góp ý & sửa điểm | **10** | Client-Side | Lịch sử nhận xét của Lead dành cho sale. |
| **11** | **Trưởng nhóm (Lead)** | `/lead/giao-bai` | `src/frontend/components/app/lead/AssignmentsView.tsx` | Bảng Bài tập đang giao (`Assignment[]`) | **10** | Client-Side | Quản lý các nhiệm vụ giao cho sale theo trục yếu. |
| **12** | **Trưởng nhóm (Lead)** | `/lead/kich-ban` | `src/frontend/components/app/lead/ScenariosView.tsx` | Bảng Kịch bản luyện tập (`LeadScenario[]`) | **10** | Client-Side | Kịch bản nội bộ nhóm & dùng chung toàn công ty. |
| **13** | **Trưởng nhóm (Lead)** | `/lead/chung-nhan` | `src/frontend/components/app/lead/CertificationsView.tsx` | Bảng Tiến độ chứng nhận theo nhân sự | **15** | Client-Side | Bảng ma trận nhân sự x dự án. |
| **14** | **Quản trị công ty (Admin)** | `/cong-ty/nguoi-dung` | `src/frontend/components/app/admin/UsersView.tsx` | Bảng Tài khoản & phân quyền (`AdminUser[]`) | **15** | Client-Side | Khi công ty có 50-500 tài khoản, phân trang là bắt buộc. |
| **15** | **Quản trị công ty (Admin)** | `/cong-ty/doi-nhom` | `src/frontend/components/app/admin/TeamsView.tsx` | Danh sách khối đội nhóm & thành viên | **8 hoặc 10** | Client-Side | Danh sách thẻ khối đội nhóm trong công ty. |
| **16** | **Quản trị công ty (Admin)** | `/cong-ty/tai-lieu` | `src/frontend/components/app/admin/DocsView.tsx` | Bảng Kho tài liệu tri thức RAG (`AdminDocument[]`) | **15** | Client-Side | Quản lý hàng trăm file tài liệu tri thức doanh nghiệp. |
| **17** | **Quản trị công ty (Admin)** | `/cong-ty/kich-ban` | `src/frontend/components/app/admin/PersonasView.tsx` | Danh sách Persona khách hàng AI | **10** | Client-Side | Quản lý chân dung khách hàng AI. |
| **18** | **Quản trị công ty (Admin)** | `/cong-ty/khung-danh-gia` | `src/frontend/components/app/admin/RubricView.tsx` | Danh sách Lịch sử phiên bản Rubric | **10** | Client-Side | Lịch sử các version rubric của doanh nghiệp. |
| **19** | **Quản trị công ty (Admin)** | `/cong-ty/nhat-ky` | `src/frontend/components/app/admin/AuditView.tsx` | Bảng Nhật ký hệ thống công ty (`AuditEntry[]`) | **20** | Client-Side (sync URL) | Xem nhật ký hoạt động có lọc và chia trang. |
| **20** | **Quản trị nền tảng (Platform)** | `/admin/cong-ty` | `src/frontend/components/app/admin/CompaniesView.tsx` | Danh sách Doanh nghiệp (Table & Bento Grid) | **10 hoặc 20** | Server-Side URL (`offset`/`limit`) | Nâng cấp từ 2 nút Prev/Next cũ thành cụm Pagination hoàn chỉnh. |
| **21** | **Quản trị nền tảng (Platform)** | `/admin/ai-tracing` | `src/frontend/components/app/admin/AiTracingView.tsx` | Bảng Vết thực thi AI LangSmith (`AiRun[]`) | **25 hoặc 50** | Client-Side / Server URL | Phân trang bảng trace lớn tránh lag DOM. |
| **22** | **Quản trị nền tảng (Platform)** | `/admin/nhat-ky` | `src/frontend/components/app/admin/PlatformViews.tsx` | Bảng Nhật ký hệ thống nền tảng (`AuditLogsView`) | **20** | Server-Side URL (`offset`/`limit`) | Nâng cấp component Pagination hiện tại sang chuẩn mới. |
| **23** | **Quản trị nền tảng (Platform)** | `/admin/thong-bao` | `src/frontend/components/app/admin/PlatformViews.tsx` | Bảng Thông báo hệ thống (`NoticesView`) | **10** | Client-Side | Quản lý danh sách thông báo phát toàn hệ thống. |
| **24** | **Quản trị nền tảng (Platform)** | `/admin/quan-tri-vien` | `src/frontend/components/app/admin/PlatformViews.tsx` | Bảng Quản trị viên nền tảng (`AdminsView`) | **10** | Client-Side | Danh sách nhân sự vận hành platform. |

---

## V. Bảng Tiêu Chí Nghiệm Thu Chất Lượng UI (UI Quality Checklist)

- [ ] **Menu Sidebar & Navigation:**
  - Sidebar của Role Sale sắp xếp chuẩn: Nhóm 1 là *Luyện tập*, Nhóm 2 là *Dự án và Tài liệu* (đã bỏ Bảng điều khiển), Nhóm 3 là *Kết quả* (Lịch sử phiên lên đầu, Báo cáo phiên đổi thành Phân tích).
  - Thu gọn/mở rộng sidebar (`w-16` / `w-64`) hoạt động trơn tru trên mọi độ phân giải.
  - 100% không còn xuất hiện chữ hoặc mã `DEMO` ở thanh sidebar.
- [ ] **Phòng Luyện Tập & Gọi Thoại:**
  - Bắt buộc bấm "Thiết lập" mới kích hoạt 2 chế độ Nhắn tin / Gọi thoại.
  - Nút mục tiêu rèn luyện dạng nút nhỏ xổ checklist tự động tích xanh khi đạt.
  - Nút gửi tin nhắn dùng icon Send chuẩn mực.
  - Gọi thoại giao diện 2 card lớn sạch sẽ, không còn dropdown kỹ thuật thừa.
  - Khối "Kiểm tra phần cứng" test mic và cam tinh gọn.
- [ ] **Lịch Sử & Chi Tiết Phiên:**
  - Trang Lịch sử phiên chỉ hiển thị bảng dữ liệu sạch với đúng 6 cột theo yêu cầu.
  - Trang Chi tiết phiên khớp 100% theo mẫu ảnh `preview_history_session.png` (Audio player, Transcript đồng bộ, Scorecard rubric chia lưới).
- [ ] **Phân Trang Toàn Hệ Thống (Pagination):**
  - Component `Pagination` dùng chung hỗ trợ đầy đủ các nút First, Prev, Next, Last, Page numbers với ellipsis, và selector số lượng mục/trang.
  - Hook `usePagination` hoạt động chính xác với tìm kiếm và lọc, tự động reset về trang 1.
  - 100% 24 màn hình danh sách/bảng được tích hợp phân trang đồng bộ, mượt mà trên mobile và desktop.
- [ ] **Quản Lý Dự Án Lead (Full-stack):**
  - Tích hợp tab Tài liệu dự án vào bên trong trang chi tiết dự án của Lead, bỏ mục riêng ở sidebar.
  - Thêm, sửa, xóa dự án hoạt động trọn vẹn FE, BE, DB theo đúng cơ chế Smart Hybrid Delete.
