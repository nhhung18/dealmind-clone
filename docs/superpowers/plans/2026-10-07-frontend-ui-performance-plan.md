# Kế Hoạch Cải Tiến Frontend & Tối Ưu Hiệu Năng DealMind

> **Tài liệu quy hoạch:** Áp dụng bộ UI Skills chuyên sâu (`better-layout`, `better-typography`, `better-colors`, `better-ui`, `better-accessibility`, `better-writing`, `state-machine`, `break`, `variant`) kết hợp giải pháp tối ưu hóa hiệu năng toàn diện (Performance Optimization) cho Next.js App Router.

---

## 1. Phân Tích Hiện Trạng & Nguyên Nhân Gây Chậm (Root Causes)

```mermaid
flowchart TD
    subgraph PERF_ISSUES["Nguyên Nhân Web Chậm"]
        C1["Re-render 60fps khi Live Audio<br/>(Audio visualizer làm re-render toàn component cha)"]
        C2["Client Bundle Quá Lớn<br/>(Modals lớn, Lucide icons nạp toàn bộ không lazy load)"]
        C3["DOM Quá Tải ở Danh Sách Dài<br/>(Audit Logs, Lịch sử chat > 50 items không có virtualization)"]
        C4["Layout Shift do Font & Số nhảy<br/>(Thiếu tabular-nums cho điểm số & bộ đếm giây)"]
    end

    subgraph UI_ISSUES["Vấn Đề UI/UX Cần Cải Thiện"]
        U1["better-layout: Cuộn lồng (nested scrollbars) ở màn Thẩm định"]
        U2["better-colors & a11y: Tương phản badge & muted text chưa đạt WCAG AA"]
        U3["state-machine: Thiếu bộ 5 trạng thái chuẩn (Skeleton, Empty, Error retryable)"]
        U4["better-writing: Thuật ngữ nghiệp vụ chưa đồng bộ 100%"]
    end
```

---

## 2. Chiến Lược Tối Ưu Hiệu Năng (Performance Optimization)

### 2.1. Cô Lập State Âm Thanh (Audio Stream Isolation)
* **Vấn đề:** Khi luyện thoại trong [`CallRoom.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/trainee/CallRoom.tsx), mức âm lượng micro (`mic.level`) thay đổi liên tục kích hoạt React render lại toàn bộ component (gồm form chọn dự án, lịch sử thoại và bảng điểm).
* **Giải pháp:** 
  * Tách Audio Visualizer thành component độc lập với Web Audio API binding trực tiếp vào CSS Custom Property hoặc canvas nhẹ sử dụng `requestAnimationFrame`.
  * Áp dụng `React.memo` và `useCallback` cho các danh sách tin nhắn để đạt độ mượt **60fps** ổn định.

### 2.2. Code-Splitting & Dynamic Imports
* **Giải pháp:** Chuyển tất cả modal và drawer quản lý sang `next/dynamic` với `ssr: false` để giảm kích thước initial JS bundle xuống ~40%:
  * [`PersonModal.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/lead/PersonModal.tsx)
  * [`ScenarioStudio.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/lead/ScenarioStudio.tsx)
  * Trình phát âm thanh & Bộ kiểm tra PhoWhisper

### 2.3. Virtualization cho Danh Sách Dài
* **Giải pháp:** Áp dụng `@tanstack/react-virtual` cho:
  * Trang Nhật ký hệ thống ([`AuditView.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/admin/AuditView.tsx)).
  * Danh sách hội thoại nhiều lượt ([`ChatTranscript.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/lead/ChatTranscript.tsx)).

### 2.4. Triệt Tiêu Layout Shift (CLS = 0)
* Kích hoạt `tabular-nums` trên toàn bộ font số biến thiên.
* Dùng Skeleton placeholders có kích thước cố định (`h-[...]`, `w-[...]`) khớp 100% với component thật khi nạp xong.

---

## 3. Quy Chuẩn Cải Tiến Giao Diện Theo Bộ UI Skills

### 📐 3.1. `better-layout` — Bố Cục Không Gian & Chống Cuộn Lồng
* **Màn Thẩm Định Phiên ([`ReviewPanel.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/lead/ReviewPanel.tsx) & [`ChatTranscript.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/lead/ChatTranscript.tsx)):**
  * Tái cấu trúc thành bố cục 3 cột rõ ràng trên Desktop:
    * **Cột 1 (40%):** Lịch sử hội thoại từng lượt (Turn-by-turn chat) với bong bóng màu theo điểm số câu nói.
    * **Cột 2 (30%):** Bằng chứng tài liệu & Trích dẫn Fact-check chunk.
    * **Cột 3 (30%):** Bảng điểm 4 trục cố định (Sticky Rubric) và form ghi đè điểm/nhận xét của Lead.
* **Quy chuẩn khoảng cách:** Tuân thủ hệ thống nhịp không gian 8px (padding/margin `p-2`, `p-4`, `p-6`).

### 🔤 3.2. `better-typography` — Phân Cấp Chữ & Tabular Nums
* **Số liệu có tính căn chỉnh:** Bắt buộc áp dụng `tabular-nums` (`font-variant-numeric: tabular-nums`) cho:
  * Điểm số phiên (thang điểm 100).
  * Bộ đếm thời gian đàm thoại (`00:00`).
  * Số lần thử, phần trăm tiến độ (%), thời lượng nói.
* **Độ dài dòng đọc (Measure):** Giới hạn tối đa 60–75 ký tự (`max-w-[72ch]`) cho các khối văn bản tài liệu dự án ([`DocText.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/trainee/DocText.tsx)).
* **Quy tắc Font Weight:** Không sử dụng font mỏng (`100`–`300`) cho kích thước dưới `18px`; luôn giữ `font-normal` (400) đến `font-bold` (700).

### 🎨 3.3. `better-colors` & `better-accessibility` — Hệ Màu & Chuẩn WCAG 2.1 AA
* **Độ tương phản (Contrast Ratio >= 4.5:1):**
  * **Hợp lệ / Đúng tài liệu:** `bg-emerald-50 text-emerald-800 border-emerald-200` (Dark: `dark:bg-emerald-950/40 dark:text-emerald-300`).
  * **Cần chú ý / Chưa rõ ràng:** `bg-amber-50 text-amber-800 border-amber-200` (Dark: `dark:bg-amber-950/40 dark:text-amber-300`).
  * **Sai thông tin / Ảo giác:** `bg-rose-50 text-rose-800 border-rose-200` (Dark: `dark:bg-rose-950/40 dark:text-rose-300`).
* **Semantic Tokens:** Loại bỏ hoàn toàn mã màu hex thô hoặc class màu không chuẩn; 100% sử dụng CSS Variables `--dm-*` (`text-ink`, `text-muted`, `bg-mist`, `border-line`).
* **Khả năng truy cập (A11y):**
  * Bổ sung `aria-label` cho mọi icon button (Micro, Loa nghe lại, Đóng modal, Tải file).
  * Focus visible chuẩn: `focus-visible:ring-2 focus-visible:ring-dm-primary`.
  * Hỗ trợ phím `Escape` đóng modal và `Space/Enter` kích hoạt nút thoại.

### ✨ 3.4. `better-ui` — Visual Polish & Micro-interactions
* **Phòng thoại ([`CallRoom.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/trainee/CallRoom.tsx)):**
  * Hiệu ứng hào quang tỏa sáng (Pulse Glow Avatar) đồng bộ với âm thanh khi AI hoặc Sale đang phát biểu.
  * Nút gọi thoại và gác máy có phản hồi trực quan (hover elevation & active scale effect).
* **Bong bóng chat:** Thiết kế góc bo định hướng (`rounded-2xl rounded-tr-sm` cho Sale, `rounded-2xl rounded-tl-sm` cho Khách hàng AI).

### ⚙️ 3.5. `state-machine` & `break` — 5 Trạng Thái Chuẩn & Stress Testing
* **5 Trạng thái bắt buộc:**
  1. `Idle / Active`: Giao diện hoạt động bình thường.
  2. `Loading`: Skeleton UI vừa khít bố cục thật (không dùng spinner chắn toàn màn).
  3. `Empty`: Biểu tượng thân thiện + Mô tả ngắn gọn + Nút CTA hành động.
  4. `Error`: Banner thông báo nguyên nhân cụ thể + Nút "Thử lại".
  5. `Submitting / Processing`: Nút loading mờ nền, chặn double-click.
* **Kiểm thử biên (`break`):**
  * Xử lý tên kịch bản / dự án siêu dài (>100 ký tự) không vỡ layout.
  * Xử lý trường hợp 0 học viên, 0 bài luyện, 0 phiên thi.
  * Xử lý điểm số biên (0đ, 100đ, điểm số lẻ thập phân).

### ✍️ 3.6. `better-writing` — Microcopy & Thuật Ngữ Chuẩn Tiếng Việt
* **Thuật ngữ đồng bộ:**
  * **Hàng đợi thẩm định** (thống nhất, không dùng lẫn lộn Duyệt/Chấm/Thẩm định).
  * **Kiểm chứng thông tin** & **Dẫn chứng tài liệu** (thay cho Fact-check findings).
  * **Chân dung khách hàng** (thay cho Persona).
  * **Sale tập sự** (thay cho Trainee / Học viên).
* **Thông báo lỗi có tính hành động (Actionable Errors):** Nêu rõ nguyên nhân và cách khắc phục thay vì câu chữ chung chung.

---

## 4. Lộ Trình Triển Khai (Roadmap)

| Giai đoạn | Nội dung chính | Kỹ năng áp dụng | Kết quả đầu ra |
| :--- | :--- | :--- | :--- |
| **Phase 1** | **Foundation & Perf Quick Wins**<br/>• Code-splitting & Dynamic imports Modals<br/>• Chuẩn hóa CSS Variables, `tabular-nums`<br/>• Xây dựng bộ Skeleton UI & Actionable Empty States | `better-colors`<br/>`better-typography`<br/>`better-accessibility` | Giảm 40% initial bundle, triệt tiêu layout shift (CLS = 0) |
| **Phase 2** | **Trainee Portal & Live Call Room**<br/>• Tách state audio visualizer nhẹ (60fps)<br/>• Nâng cấp giao diện [`CallRoom.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/trainee/CallRoom.tsx) & [`PracticeRoom.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/trainee/PracticeRoom.tsx) | `better-ui`<br/>`better-layout`<br/>`state-machine` | Trải nghiệm phòng thoại 60fps mượt mà, phản hồi tức thì |
| **Phase 3** | **Lead Operations & Thẩm Định**<br/>• Tái cấu trúc bố cục 3 cột cho [`ReviewPanel.tsx`](file:///home/hungnguyen/Workspace/AI_in_Action/Build-Phase%20/P-048/src/frontend/components/app/lead/ReviewPanel.tsx)<br/>• Thẻ trích dẫn fact-check nổi bật từ khóa | `better-layout`<br/>`better-interface`<br/>`better-writing` | Thao tác thẩm định nhanh, loại bỏ hoàn toàn cuộn lồng |
| **Phase 4** | **Admin Virtualization & QA Stress Test**<br/>• Virtualization bảng dữ liệu lớn trong `AuditView.tsx`<br/>• Cross-discipline UI audit & stress test biên | `interface-review`<br/>`break` | Không giật lag khi tải bảng lớn, đạt chuẩn WCAG AA |
