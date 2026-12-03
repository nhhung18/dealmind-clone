# Chat Room UI Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nâng cấp giao diện phòng nhắn tin (PracticeRoom): đổi nút "Gửi" thành icon máy bay, và chuyển mục tiêu thành layout hai phần — checkbox bên trái (chữ chuyển xanh khi tích) và nội dung mục tiêu bên phải.

**Architecture:** Thay đổi thuần UI trong hai file React: PracticeRoom.tsx (nút Gửi) và GoalsPopover.tsx (chuyển từ popover thành panel cố định với checkbox). Dùng lucide-react `Send` icon có sẵn trong project. Checkbox state quản lý local bằng useState — chưa kết nối agent tự động.

**Tech Stack:** React, TypeScript, Tailwind CSS, lucide-react

**Spec:** Yêu cầu trực tiếp từ người dùng (không có spec file riêng)

## Global Constraints

- Không thêm dependency mới — `Send` icon đã có trong lucide-react.
- Màu sắc dùng CSS variables / design tokens từ `globals.css` — không hard-code màu mới.
- Font size tuân theo hệ thống hiện tại (16px cho body text trong PracticeRoom).

## Review Focus

1. Nút Gửi icon-only phải vẫn accessible — cần `aria-label` thay cho text label đã bị bỏ.
2. Checkbox state không persist — refresh mất hết trạng thái tích. Đây là ý đồ (sau này agent tự động sẽ quản lý).
3. Layout mục tiêu trên mobile phải stack dọc hợp lý — checkbox + text không bị tràn.
4. GoalsPopover bị thay đổi interface — kiểm tra không có nơi nào khác import nó ngoài PracticeRoom.
5. Nút Gửi nhỏ hơn khi chỉ có icon — kiểm tra vùng bấm vẫn đủ lớn (min 44px touch target).

---

### Task 1: Đổi nút "Gửi" thành icon máy bay trong PracticeRoom

**Files:**
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx:7` (thêm import `Send`)
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx:805-812` (thay text "Gửi" bằng `<Send>` icon)

**Interfaces:**
- Consumes: `Send` icon từ `lucide-react`
- Produces: Không thay đổi interface — chỉ visual

- [ ] **Step 1: Verify `Send` export exists in lucide-react**

Run: `grep -r "export.*Send" src/frontend/node_modules/lucide-react/dist/esm/lucide-react.mjs | head -3`
Expected: Tìm thấy `Send` export

- [ ] **Step 2: Add `Send` to lucide-react imports in PracticeRoom.tsx:7**

Thêm `Send` vào destructured import cạnh `MessageSquare, Phone`.

- [ ] **Step 3: Replace "Gửi" text button with `Send` icon button in PracticeRoom.tsx:805-812**

Thay nội dung button từ text `Gửi` thành `<Send className="h-5 w-5" aria-hidden="true" />`. Thêm `aria-label="Gửi"` vào button. Giữ nguyên tất cả props khác (onClick, disabled, className). Đổi `px-4` thành `p-2.5` để icon button vuông hơn, giữ min touch target.

- [ ] **Step 4: Verify typecheck passes**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: PASS, no errors

- [ ] **Step 5: Visual verify — nút hiện icon máy bay, bấm được, disabled state đúng**

Mở `/trainee/phong-luyen`, bắt đầu phiên nhắn tin, xác nhận nút Gửi hiện icon Send thay vì chữ.

### Task 2: Chuyển mục tiêu thành panel với checkbox

**Files:**
- Modify: `src/frontend/components/app/trainee/GoalsPopover.tsx` (rewrite thành GoalsChecklist)
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx:819` (cập nhật cách dùng component)

**Interfaces:**
- Consumes: `goals: string[]` prop (giữ nguyên)
- Produces: `GoalsPopover` component (giữ tên export để không phải sửa import) — giờ render inline panel thay vì popover

- [ ] **Step 1: Check no other files import GoalsPopover**

Run: `grep -r "GoalsPopover" src/frontend --include="*.tsx" --include="*.ts" -l`
Expected: Chỉ có `GoalsPopover.tsx` và `PracticeRoom.tsx`

- [ ] **Step 2: Rewrite GoalsPopover.tsx thành panel cố định với checkbox**

Thay toàn bộ nội dung GoalsPopover:
- Bỏ popover logic (button toggle, overlay, absolute positioning).
- Render một `div` card cố định với tiêu đề "Mục tiêu phiên này".
- Mỗi goal là một hàng: bên trái là `<input type="checkbox">`, bên phải là text goal.
- State: `const [checked, setChecked] = useState<boolean[]>(() => goals.map(() => false))`.
- Khi checkbox được tích: text goal thêm class `text-ok` (màu xanh từ design tokens). Khi chưa tích: `text-ink2`.
- Toggle function: `toggleGoal(idx: number)` — flip `checked[idx]`.
- Giữ `Target` icon trong tiêu đề.

- [ ] **Step 3: Update PracticeRoom.tsx:817-821 — render GoalsPopover inline trong cột phải**

Thay wrapper `<div className="flex flex-col gap-4">` + `<GoalsPopover>` thành:
```tsx
<div className="flex flex-col gap-4">
  <section className="card overflow-hidden">
    <div className="border-b border-line-soft px-4.5 py-3">
      <h2 className="text-[13.5px] font-bold text-ink">Mục tiêu phiên này</h2>
    </div>
    <GoalsPopover goals={NEUTRAL_GOALS} />
  </section>
</div>
```

GoalsPopover giờ render danh sách checkbox trực tiếp, không cần section wrapper bên trong.

- [ ] **Step 4: Verify typecheck passes**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: PASS, no errors

- [ ] **Step 5: Visual verify — mục tiêu hiện ở cột phải, checkbox tích được, chữ chuyển xanh**

Mở phiên nhắn tin, xác nhận:
- Cột phải hiện danh sách mục tiêu với checkbox
- Tích checkbox → text chuyển màu xanh (ok color)
- Bỏ tích → text trở lại màu bình thường

### Task 3: Cập nhật STATUS.md

**Files:**
- Modify: `docs/STATUS.md`

**Interfaces:**
- Consumes: Kết quả Task 1 & Task 2
- Produces: Không

- [ ] **Step 1: Thêm mục mới vào "Đã hoạt động" và dòng vào "Thay đổi gần đây" trong STATUS.md**

Ghi nhận: Đổi nút Gửi thành icon Send, chuyển mục tiêu từ popover thành panel checkbox. Xóa dòng cũ nhất nếu vượt 10 dòng.
