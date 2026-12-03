# Client-Side Pagination cho tất cả trang danh sách

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm phân trang phía client cho tất cả các trang hiển thị danh sách (bảng/list) trong khu vực admin, lead và trainee — tránh hiển thị hàng trăm dòng trên một trang.

**Architecture:** Tạo một custom hook `usePagination` và component `PaginationBar` dùng chung, áp dụng lên mảng `rows` đã lọc ở mỗi view. Giữ nguyên cách lọc/tìm kiếm client-side hiện có — pagination chỉ slice kết quả sau khi filter. Trang CompaniesView và PlatformViews đã có server-side pagination riêng, giữ nguyên.

**Tech Stack:** React 19, Next.js 15 App Router, Tailwind CSS v4, design tokens từ `globals.css`

**Spec:** Yêu cầu từ người dùng: "tạo phân trang cho tất cả các trang có dạng list"

## Global Constraints

- Không hard-code màu — dùng CSS variables / design tokens trong `globals.css`.
- Không thêm dependency mới.
- Page size mặc định: **10 dòng/trang** cho bảng dữ liệu, **12 item/trang** cho card list.
- Khi thay đổi filter/search, tự reset về trang 1.
- Hiện thông tin: "Hiển thị X–Y / Z" bằng tiếng Việt.
- Nút phân trang: Trang trước, số trang (tối đa 5 nút), Trang sau.
- Component `PaginationBar` phải responsive, hoạt động tốt trên mobile.

## Review Focus

1. **Filter + pagination reset:** Khi người dùng đổi bộ lọc hoặc nhập từ khoá tìm kiếm, trang phải reset về 1 — nếu không, có thể hiện trang trống vì tổng số dòng giảm nhưng page vẫn ở trang cao.
2. **Empty page edge case:** Nếu dữ liệu bị xoá khiến trang cuối trống (vd: approve hết queue items trên trang 2), trang phải tự lùi về trang hợp lệ gần nhất.
3. **Keyboard accessibility:** Nút phân trang phải dùng được bằng bàn phím (Tab + Enter), có `aria-label` rõ ràng.
4. **Stat tiles vẫn đúng:** Các `StatTile` ở đầu trang phải tính trên toàn bộ dữ liệu (trước pagination), không chỉ trên trang hiện tại — vì chúng thể hiện tổng quan.
5. **"X/Y bản ghi" counter:** Counter hiện tại (vd: `{rows.length}/{users.length} tài khoản`) phải giữ nguyên — nó đếm sau filter, trước pagination. Pagination info riêng nằm trong `PaginationBar`.

---

### Task 1: Tạo hook `usePagination` và component `PaginationBar`

**Files:**
- Create: `src/frontend/lib/use-pagination.ts`
- Create: `src/frontend/components/app/PaginationBar.tsx`
- Test: `src/frontend/tests/pagination.test.mjs`

**Interfaces:**
- Consumes: Không phụ thuộc task trước.
- Produces:
  - `usePagination<T>(items: T[], pageSize?: number): { page: number; totalPages: number; paged: T[]; setPage: (n: number) => void; reset: () => void }`
  - `PaginationBar({ page, totalPages, total, pageSize, onPageChange }: Props): JSX.Element`

- [ ] **Step 1: Write the failing test for `usePagination`**

```javascript
// tests/pagination.test.mjs
import { describe, it } from "node:test";
import assert from "node:assert/strict";

// Test the pagination logic (pure function, extracted for testability)
import { paginate } from "../lib/use-pagination.js";

describe("paginate", () => {
  it("returns first page of 10 from 25 items", () => {
    const r = paginate(25, 10, 1);
    assert.deepStrictEqual(r, { start: 0, end: 10, totalPages: 3, safePage: 1 });
  });

  it("returns last page with remainder", () => {
    const r = paginate(25, 10, 3);
    assert.deepStrictEqual(r, { start: 20, end: 25, totalPages: 3, safePage: 3 });
  });

  it("clamps page above totalPages to last page", () => {
    const r = paginate(25, 10, 5);
    assert.equal(r.safePage, 3);
  });

  it("clamps page below 1 to 1", () => {
    const r = paginate(25, 10, 0);
    assert.equal(r.safePage, 1);
  });

  it("returns page 1 for empty list", () => {
    const r = paginate(0, 10, 1);
    assert.deepStrictEqual(r, { start: 0, end: 0, totalPages: 1, safePage: 1 });
  });

  it("handles pageSize larger than total", () => {
    const r = paginate(5, 10, 1);
    assert.deepStrictEqual(r, { start: 0, end: 5, totalPages: 1, safePage: 1 });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd src/frontend && node --test tests/pagination.test.mjs`
Expected: FAIL — module not found

- [ ] **Step 3: Implement `paginate` function in `lib/use-pagination.ts`**

Export a pure `paginate(total, pageSize, page)` function that computes `{ start, end, totalPages, safePage }`. Also export React hook `usePagination<T>(items, pageSize = 10)` that uses `useState` for page, auto-clamps when items length changes, and returns `{ page, totalPages, paged, setPage, reset }`. Reset sets page to 1.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd src/frontend && node --test tests/pagination.test.mjs`
Expected: PASS

- [ ] **Step 5: Implement `PaginationBar` component**

`PaginationBar.tsx`: "use client", accepts `{ page, totalPages, total, pageSize, onPageChange }`. Renders:
- Info text: `Hiển thị {start+1}–{end} / {total}`
- Prev button (disabled on page 1)
- Up to 5 page number buttons with ellipsis, current page highlighted
- Next button (disabled on last page)
- Uses design tokens: `bg-paper`, `border-line`, `text-ink`, `text-muted`, `bg-[#44403b]` for active.
- `aria-label` on nav: `"Phân trang"`, on buttons: `"Trang N"`, `"Trang trước"`, `"Trang sau"`.

- [ ] **Step 6: Typecheck**

Run: `cd src/frontend && npx tsc --noEmit --incremental false`
Expected: No errors related to new files

- [ ] **Step 7: Commit**

```bash
git add src/frontend/lib/use-pagination.ts src/frontend/components/app/PaginationBar.tsx src/frontend/tests/pagination.test.mjs
git commit -m "feat: add usePagination hook and PaginationBar component"
```

---

### Task 2: Áp dụng phân trang cho các trang Admin

**Files:**
- Modify: `src/frontend/components/app/admin/UsersView.tsx`
- Modify: `src/frontend/components/app/admin/AuditView.tsx`
- Modify: `src/frontend/components/app/admin/TeamsView.tsx`
- Modify: `src/frontend/components/app/admin/ProjectsView.tsx`
- Modify: `src/frontend/components/app/admin/DocsView.tsx`
- Modify: `src/frontend/components/app/admin/PersonasView.tsx`
- Modify: `src/frontend/components/app/admin/AiTracingView.tsx`
- Test: typecheck + build

**Interfaces:**
- Consumes: `usePagination` và `PaginationBar` từ Task 1
- Produces: Không — đây là leaf task.

**Lưu ý:** `CompaniesView` đã có server-side pagination riêng — không sửa. `PlatformViews` (usage events, platform audit, operators, notices) đã có `Pagination` component riêng — giữ nguyên.

Mẫu áp dụng cho mỗi view (ví dụ `UsersView`):

1. Import `usePagination` và `PaginationBar`.
2. Thay `rows.map(...)` bằng `paged.map(...)` trong phần render bảng.
3. Thêm `<PaginationBar ... />` sau `<TableWrap>`.
4. Gọi `reset()` trong `useEffect` khi `rows` reference thay đổi (filter/search thay đổi `rows`).
5. Giữ nguyên `{rows.length}/{items.length}` counter trong `Toolbar`.

- [ ] **Step 1: Áp dụng cho `UsersView`**

Import `usePagination` from `@/lib/use-pagination` và `PaginationBar` from `../PaginationBar`. Gọi `const { page, totalPages, paged, setPage, reset } = usePagination(rows)`. Thay `rows.map(...)` trong `<tbody>` bằng `paged.map(...)`. Thêm `PaginationBar` sau `</TableWrap>`. Thêm `useEffect(() => reset(), [rows, reset])` để auto-reset trang khi filter thay đổi.

- [ ] **Step 2: Áp dụng cho `AuditView`**

Cùng pattern. Page size mặc định 10.

- [ ] **Step 3: Áp dụng cho `TeamsView`**

Đọc file, tìm phần render bảng/list, áp dụng cùng pattern.

- [ ] **Step 4: Áp dụng cho `ProjectsView`**

Cùng pattern.

- [ ] **Step 5: Áp dụng cho `DocsView`**

Cùng pattern.

- [ ] **Step 6: Áp dụng cho `PersonasView`**

Cùng pattern.

- [ ] **Step 7: Áp dụng cho `AiTracingView`**

Phần bảng `data.items.map(...)` — wrap với `usePagination(data.items)`, thay bằng `paged.map(...)`.

- [ ] **Step 8: Typecheck và build**

Run: `cd src/frontend && npx tsc --noEmit --incremental false && npm run build`
Expected: No errors

- [ ] **Step 9: Commit**

```bash
git add src/frontend/components/app/admin/
git commit -m "feat: add client-side pagination to all admin list views"
```

---

### Task 3: Áp dụng phân trang cho các trang Lead

**Files:**
- Modify: `src/frontend/components/app/lead/QueueView.tsx`
- Modify: `src/frontend/components/app/lead/PeopleView.tsx`
- Modify: `src/frontend/components/app/lead/CandidatesView.tsx`
- Modify: `src/frontend/components/app/lead/FeedbackView.tsx`
- Modify: `src/frontend/components/app/lead/CertificationsView.tsx`
- Modify: `src/frontend/components/app/lead/AssignmentsView.tsx`
- Modify: `src/frontend/components/app/lead/ScenariosView.tsx`
- Test: typecheck + build

**Interfaces:**
- Consumes: `usePagination` và `PaginationBar` từ Task 1
- Produces: Không — đây là leaf task.

Cùng pattern áp dụng như Task 2. Đọc từng file, tìm mảng `rows` hoặc danh sách items được `.map()` trong render, thay bằng `paged.map()`, thêm `PaginationBar` và auto-reset.

- [ ] **Step 1: Áp dụng cho `QueueView`**

`rows` đã được filter từ `items`. Gọi `usePagination(rows)`, thay `rows.map(...)` bằng `paged.map(...)` trong `<tbody>`. Thêm `PaginationBar` sau `</TableWrap>`. Auto-reset khi `rows` thay đổi.

- [ ] **Step 2: Áp dụng cho `PeopleView`**

Cùng pattern.

- [ ] **Step 3: Áp dụng cho `CandidatesView`**

`rows` là `data?.candidates ?? []`. Nếu danh sách ngắn (< 10) thì pagination sẽ tự ẩn (totalPages = 1). Vẫn áp dụng để nhất quán.

- [ ] **Step 4: Áp dụng cho `FeedbackView`**

Đọc file, xác định mảng items, áp dụng.

- [ ] **Step 5: Áp dụng cho `CertificationsView`**

Đọc file, xác định mảng items, áp dụng.

- [ ] **Step 6: Áp dụng cho `AssignmentsView`**

Đọc file, xác định mảng items, áp dụng.

- [ ] **Step 7: Áp dụng cho `ScenariosView`**

Đọc file, xác định mảng items, áp dụng.

- [ ] **Step 8: Typecheck và build**

Run: `cd src/frontend && npx tsc --noEmit --incremental false && npm run build`
Expected: No errors

- [ ] **Step 9: Commit**

```bash
git add src/frontend/components/app/lead/
git commit -m "feat: add client-side pagination to all lead list views"
```

---

### Task 4: Áp dụng phân trang cho các trang Trainee

**Files:**
- Modify: `src/frontend/components/app/trainee/InboxView.tsx`
- Modify: `src/frontend/components/app/trainee/StudyView.tsx`
- Modify: `src/frontend/components/app/trainee/ScenarioPicker.tsx`
- Test: typecheck + build

**Interfaces:**
- Consumes: `usePagination` và `PaginationBar` từ Task 1
- Produces: Không — đây là leaf task.

Lưu ý đặc biệt:
- `InboxView` render card list (không phải bảng) — dùng page size 12 thay vì 10.
- `StudyView` render card list — dùng page size 12.
- `ScenarioPicker` có thể render card grid — dùng page size 12.

- [ ] **Step 1: Áp dụng cho `InboxView`**

Mảng `entries`. Gọi `usePagination(entries, 12)`, thay `entries.map(...)` bằng `paged.map(...)`. Thêm `PaginationBar` sau danh sách card.

- [ ] **Step 2: Áp dụng cho `StudyView`**

Đọc file, xác định mảng `rows`, áp dụng với page size 12.

- [ ] **Step 3: Áp dụng cho `ScenarioPicker`**

Đọc file, xác định mảng items, áp dụng với page size 12.

- [ ] **Step 4: Typecheck và build**

Run: `cd src/frontend && npx tsc --noEmit --incremental false && npm run build`
Expected: No errors

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/app/trainee/
git commit -m "feat: add client-side pagination to all trainee list views"
```

---

### Task 5: Cập nhật STATUS.md

**Files:**
- Modify: `docs/STATUS.md`

**Interfaces:**
- Consumes: Kết quả Task 1–4
- Produces: Không

- [ ] **Step 1: Cập nhật STATUS.md**

Thêm dòng vào **Thay đổi gần đây**: ngày, mô tả thêm phân trang client-side cho tất cả trang danh sách (admin/lead/trainee), kết quả typecheck/build.

- [ ] **Step 2: Commit**

```bash
git add docs/STATUS.md
git commit -m "docs: update STATUS.md with pagination changes"
```
