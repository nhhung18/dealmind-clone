# UI Redesign: Lead & Trainee Roles Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign the trainee (sale) sidebar to match other roles, merge the lead's review queue and session validation into one flow, add document upload with mock pipeline to the lead's scenario page, add personnel CRUD to the lead's people page, and remove demo placeholders.
rently has a special layout with centered branding and card-based user info; it needs to use the same sidebar pattern as lead/admin. The lead role's "Hàng đợi duyệt" and "Thẩ
**Architecture:** All changes are frontend-only (Next.js App Router + React client components). The trainee sidebar curm định phiên" nav items merge into one. The lead's "Kịch bản của nhóm" becomes "Tài liệu & kịch bản" with document upload and a mock ingestion pipeline. Personnel management gets add/edit/delete modals. The footer in the app layout gets removed.

**Tech Stack:** Next.js 14+ (App Router), React, Tailwind CSS, TypeScript

**Spec:** User requirements from conversation (no separate spec document)

## Global Constraints

- All colors must use the project's design token system (`--dm-*` CSS custom properties mapped to Tailwind utilities like `text-ink`, `bg-mist`, `border-line`, etc.)
- Vietnamese language for all user-facing text
- No real backend calls — all data is mock (from `lib/demo/`)
- Maintain dark-mode compatibility via existing token system
- Keep existing component patterns: `PageShell`, `Panel`, `StatTile`, `Badge`, `TableWrap`, kit components

## Review Focus

1. **Sidebar role parity:** After removing trainee-specific sidebar code, the trainee sidebar must still render the correct nav items from `APP_NAV.trainee` — test that the `role` prop propagates correctly through `SidebarBody`.
2. **Merged nav item routing:** When "Hàng đợi duyệt" and "Thẩm định phiên" merge into one nav entry, clicking "Thẩm định" from within the queue must navigate to the detail view — verify the link targets are consistent.
3. **Modal state cleanup:** Add/edit/delete personnel modals must close and reset form state on cancel, on successful submit, and on Escape — stale state in a modal is the most common modal bug.
4. **Document upload file validation:** The mock upload must reject obviously wrong file types (images, executables) and show a clear error — the user expects PDF/DOCX/XLSX only.
5. **Removed footer accessibility:** After removing the footer, the "Về trang giới thiệu" link and backend status indicator lose their home — verify these are either relocated or genuinely unnecessary.

---

### Task 1: Unify Trainee Sidebar to Match Other Roles

**Files:**
- Modify: `src/frontend/components/app/AppNav.tsx:43-69` (remove trainee-specific branding/card in `SidebarBody` header)
- Modify: `src/frontend/components/app/AppNav.tsx:71-106` (remove trainee-specific nav styling)
- Modify: `src/frontend/components/app/AppNav.tsx:108-153` (remove trainee-specific footer card)
- Modify: `src/frontend/components/app/AppNav.tsx:209` (remove trainee width exception `w-60`)
- Modify: `src/frontend/lib/app-nav.ts:51-53` (remove "Kho kịch bản" nav item from trainee)

**Interfaces:**
- Consumes: `APP_NAV` from `lib/app-nav.ts`, `ROLE_META` from `lib/roles.ts`
- Produces: Unified `SidebarBody` that renders identically for all roles (no `isTrainee` branches)

- [ ] **Step 1: Remove "Kho kịch bản" from trainee nav in `lib/app-nav.ts`**

Delete the nav item at lines 51-53 (the one with `label: "Kho kịch bản"` and `href: "/trainee/kich-ban"` under "Học & luyện"). Keep "Chọn tình huống" which also points to `/trainee/kich-ban` but is in the "Tổng quan" group.

- [ ] **Step 2: Remove all `isTrainee` branches in `AppNav.tsx`**

In `SidebarBody`:
- Remove the `const isTrainee = role === "trainee";` variable
- Header section (lines 47-68): remove the ternary. Use the non-trainee branch for all roles (Brand left-aligned, role badge below)
- Nav section (line 71): remove `isTrainee ? "bg-mist" : ""` — use no background
- Nav group titles (line 75): remove `isTrainee ? "sr-only" : ""` — always show titles
- Nav list spacing (line 72): remove ternary — always use `gap-5`
- Footer section (lines 108-152): remove `isTrainee` ternary. Use the non-trainee branch for all roles (avatar + name + logout button)
- Aside width (line 209): change `${props.role === "trainee" ? "w-60" : "w-64"}` to always `w-64`

- [ ] **Step 3: Verify the app builds without type errors**

Run: `cd "src/frontend" && npx next build --no-lint 2>&1 | tail -20`
Expected: Build succeeds (or only unrelated warnings)

- [ ] **Step 4: Commit**

```bash
git add src/frontend/components/app/AppNav.tsx src/frontend/lib/app-nav.ts
git commit -m "refactor(sidebar): unify trainee sidebar to match lead/admin layout

Remove trainee-specific centered branding, card-based user info, and
Kho kịch bản duplicate nav item. All roles now share the same sidebar
structure."
```

---

### Task 2: Merge "Hàng đợi duyệt" and "Thẩm định phiên" into One Nav Entry

**Files:**
- Modify: `src/frontend/lib/app-nav.ts:118-138` (merge two nav items into one, remove standalone "Thẩm định phiên")
- Modify: `src/frontend/components/app/lead/QueueView.tsx:139-145` (ensure "Thẩm định" link in table navigates correctly)
- Modify: `src/frontend/app/(app)/lead/tham-dinh/page.tsx` (keep page, it's the detail view)

**Interfaces:**
- Consumes: `APP_NAV` from `lib/app-nav.ts`, `QueueView` component
- Produces: Single "Hàng đợi duyệt" nav item; clicking "Thẩm định" action in queue table goes to `/lead/tham-dinh`

- [ ] **Step 1: Merge nav items in `lib/app-nav.ts`**

In the `lead` section's "Duyệt & thẩm định" group, remove the "Thẩm định phiên" item (lines 127-131). Keep "Hàng đợi duyệt" (lines 121-126) and "Góp ý & chỉnh điểm" (lines 132-137). The `/lead/tham-dinh` page remains — it's accessed via the "Thẩm định" button in the queue table, not via the sidebar.

- [ ] **Step 2: Verify queue table "Thẩm định" link still points to `/lead/tham-dinh`**

Read `QueueView.tsx` line 140 — confirm the `<Link href="/lead/tham-dinh">` is present and unchanged.

- [ ] **Step 3: Verify build**

Run: `cd "src/frontend" && npx next build --no-lint 2>&1 | tail -20`
Expected: Build succeeds

- [ ] **Step 4: Commit**

```bash
git add src/frontend/lib/app-nav.ts
git commit -m "refactor(lead-nav): merge queue and validation into single nav entry

Thẩm định phiên is now accessed via the queue table action button
rather than a separate sidebar link."
```

---

### Task 3: Transform "Kịch bản của nhóm" into "Tài liệu & kịch bản" with Document Upload and Mock Pipeline

**Files:**
- Modify: `src/frontend/lib/app-nav.ts:162-167` (rename nav item, update desc and icon)
- Modify: `src/frontend/app/(app)/lead/kich-ban/page.tsx` (update metadata title)
- Create: `src/frontend/components/app/lead/DocsAndScenarios.tsx` (new tabbed view replacing ScenarioStudio iframe)
- Create: `src/frontend/lib/demo/documents.ts` (mock document data and pipeline state types)

**Interfaces:**
- Consumes: `PageShell` from `components/app/PageShell`, kit components from `components/app/kit`, `ScenarioStudio` from `components/app/lead/ScenarioStudio`
- Produces: `DocsAndScenarios` component with two tabs: "Tài liệu" (upload + list + pipeline status) and "Kịch bản" (existing ScenarioStudio iframe)

- [ ] **Step 1: Create mock document data in `lib/demo/documents.ts`**

Define and export:
- `type DocStatus = "uploading" | "processing" | "indexed" | "error"`
- `type Document = { id: string; name: string; type: "pdf" | "docx" | "xlsx"; project: string; uploadedAt: string; status: DocStatus; pages?: number; size: string }`
- `type PipelineStep = { label: string; status: "done" | "running" | "pending" | "error"; detail?: string }`
- `MOCK_DOCUMENTS: Document[]` — 4-5 sample documents across projects
- `MOCK_PIPELINE: PipelineStep[]` — steps: "Tải lên", "Trích xuất văn bản", "Phân đoạn nội dung", "Tạo embedding", "Cập nhật cây quyết định"
- `ACCEPTED_TYPES = [".pdf", ".docx", ".xlsx"]` constant

- [ ] **Step 2: Update nav item in `lib/app-nav.ts`**

Change the nav item at lines 162-167:
- `label`: `"Tài liệu & kịch bản"`
- `desc`: `"Upload tài liệu dự án, theo dõi pipeline xử lý và quản lý kịch bản của nhóm."`
- `icon`: keep `"doc"` (more fitting for documents)

- [ ] **Step 3: Update page metadata in `lead/kich-ban/page.tsx`**

Change `title` to `"Tài liệu & kịch bản"`.

- [ ] **Step 4: Create `DocsAndScenarios.tsx` component**

Build a `"use client"` component with two tabs ("Tài liệu" and "Kịch bản") using `useState` for active tab.

**"Tài liệu" tab content:**
- Upload area: a dashed-border drop zone with accepted file types listed (`.pdf`, `.docx`, `.xlsx`). On file select via `<input type="file">`, add the file to a local state array with status `"uploading"`, then after a 1.5s `setTimeout` transition to `"processing"`, then show the mock pipeline steps advancing every 1s each, then `"indexed"`.
- Document table using `TableWrap`/`Th`/`Td` from kit: columns Name, Project, Size, Status (with `Badge`), Upload date, Actions (delete button).
- Pipeline visualization: when a document is processing, show the `PipelineStep[]` as a vertical stepper below the upload area with `Dot` indicators for each step's status.

**"Kịch bản" tab content:**
- Render the existing `ScenarioStudio` component (the iframe).

Use the project's token-based colors throughout (`text-ink`, `bg-mist`, `border-line`, `text-muted`, etc.) — no hardcoded colors.

- [ ] **Step 5: Wire up `DocsAndScenarios` in `lead/kich-ban/page.tsx`**

Replace `ScenarioStudio` import with `DocsAndScenarios`. Render `<DocsAndScenarios />`.

- [ ] **Step 6: Verify build**

Run: `cd "src/frontend" && npx next build --no-lint 2>&1 | tail -20`
Expected: Build succeeds

- [ ] **Step 7: Commit**

```bash
git add src/frontend/lib/demo/documents.ts src/frontend/components/app/lead/DocsAndScenarios.tsx src/frontend/app/\(app\)/lead/kich-ban/page.tsx src/frontend/lib/app-nav.ts
git commit -m "feat(lead): add document upload with mock pipeline to Tài liệu & kịch bản

Replace standalone ScenarioStudio with tabbed view: Tài liệu tab has
file upload, ingestion pipeline visualization, and document list;
Kịch bản tab preserves the existing scenario studio iframe."
```

---

### Task 4: Add Personnel CRUD (Add/Edit/Delete) to "Danh sách nhân sự"

**Files:**
- Modify: `src/frontend/components/app/lead/PeopleView.tsx` (add toolbar actions, modal triggers, delete confirmation)
- Create: `src/frontend/components/app/lead/PersonModal.tsx` (shared add/edit modal form)

**Interfaces:**
- Consumes: `PageShell`, kit components (`Badge`, `Avatar`, `TableWrap`, `Toolbar`, etc.), `TEAM_LAN` from `lib/demo/org`, `WriteAction` from `Filters`
- Produces: `PersonModal` component with `mode: "add" | "edit"`, `onClose`, `onSave`, `initial?: Partial<Trainee>` props. `PeopleView` gains local state management for the people list with add/edit/delete operations.

- [ ] **Step 1: Create `PersonModal.tsx`**

Build a `"use client"` modal component:
- Props: `{ mode: "add" | "edit"; initial?: { name: string; email: string; months: number }; onSave: (data: { name: string; email: string; months: number }) => void; onClose: () => void }`
- Render a backdrop (`fixed inset-0 z-50 bg-ink/40`) + centered card
- Form fields: Họ tên (text input), Email (email input), Số tháng kinh nghiệm (number input)
- Two buttons: "Lưu" (calls `onSave`) and "Huỷ" (calls `onClose`)
- Close on Escape key via `useEffect` + `keydown` listener
- Title: "Thêm nhân sự" for add mode, "Sửa thông tin" for edit mode
- Style using token classes: `bg-paper`, `border-line`, `text-ink`, input focus rings with `ring-blue`

- [ ] **Step 2: Add delete confirmation modal logic**

In `PeopleView.tsx`, add state for `pendingDelete: string | null` (email of person to delete). When set, render a simple confirmation dialog: "Xóa {name} khỏi nhóm?" with "Xóa" (flag-colored) and "Huỷ" buttons.

- [ ] **Step 3: Add local people state and CRUD handlers to `PeopleView`**

Convert `PeopleView` to manage a local `people` state initialized from `TEAM_LAN`:
- `const [people, setPeople] = useState(TEAM_LAN)`
- `handleAdd(data)`: create a new `Trainee` with default axes `{need:50, objection:50, close:50, attitude:50}`, status `"active"`, empty certified, zero sessions/errors. Prepend to list.
- `handleEdit(email, data)`: update name, email, months for matching entry.
- `handleDelete(email)`: remove from list.
- Add "Thêm nhân sự" button to PageShell's `aside` prop using `WriteAction`.
- Replace all `TEAM_LAN` references in stat calculations with `people`.
- Add "Sửa" and "Xóa" action buttons next to existing "Giao bài" in table rows.

- [ ] **Step 4: Wire modals into `PeopleView` render**

Add state: `modalMode: "add" | "edit" | null`, `editTarget: string | null` (email). Conditionally render `PersonModal` and delete confirmation based on state. On save/delete, update `people` state and close modal.

- [ ] **Step 5: Verify build**

Run: `cd "src/frontend" && npx next build --no-lint 2>&1 | tail -20`
Expected: Build succeeds

- [ ] **Step 6: Commit**

```bash
git add src/frontend/components/app/lead/PersonModal.tsx src/frontend/components/app/lead/PeopleView.tsx
git commit -m "feat(lead): add/edit/delete personnel in Danh sách nhân sự

Add PersonModal for creating and editing team members, delete
confirmation dialog, and local state management for the people list."
```

---

### Task 5: Remove Footer, SampleDataNotice, and Demo Placeholders

**Files:**
- Modify: `src/frontend/app/(app)/layout.tsx:36-49` (remove `<footer>` element)
- Modify: `src/frontend/app/(app)/lead/page.tsx` (remove `<SampleDataNotice />`)
- Modify: `src/frontend/app/(app)/lead/tham-dinh/page.tsx` (remove `<SampleDataNotice />` and the dashed-border "Vì sao phiên này cần bạn" illustrative section at lines 260-269)
- Modify: `src/frontend/components/app/lead/QueueView.tsx` (remove `<SampleDataNotice />`)
- Modify: `src/frontend/components/app/lead/PeopleView.tsx` (remove `<SampleDataNotice />`)

**Interfaces:**
- Consumes: None
- Produces: Cleaner layout without footer bar and demo notices

- [ ] **Step 1: Remove footer from `layout.tsx`**

Delete the entire `<footer>` element (lines 36-49). Keep `<main>` as the last child of the flex container. Also remove the `BackendStatus` import if it becomes unused.

- [ ] **Step 2: Remove `<SampleDataNotice />` from lead pages**

In each of these files, delete the `<SampleDataNotice />` call and remove the import if it becomes the only usage:
- `src/frontend/app/(app)/lead/page.tsx`
- `src/frontend/app/(app)/lead/tham-dinh/page.tsx`
- `src/frontend/components/app/lead/QueueView.tsx`
- `src/frontend/components/app/lead/PeopleView.tsx`

- [ ] **Step 3: Remove "Vì sao phiên này cần bạn" section from `tham-dinh/page.tsx`**

Delete the dashed-border section at lines 260-269 (the `<section className="rounded-xl border border-dashed...">` block). This is illustrative demo content.

- [ ] **Step 4: Verify build**

Run: `cd "src/frontend" && npx next build --no-lint 2>&1 | tail -20`
Expected: Build succeeds

- [ ] **Step 5: Commit**

```bash
git add src/frontend/app/\(app\)/layout.tsx src/frontend/app/\(app\)/lead/page.tsx src/frontend/app/\(app\)/lead/tham-dinh/page.tsx src/frontend/components/app/lead/QueueView.tsx src/frontend/components/app/lead/PeopleView.tsx
git commit -m "refactor(ui): remove footer, SampleDataNotice, and demo placeholders

Footer bar with backend status removed from app layout. Demo data
notices and illustrative explanation sections removed from lead pages."
```

---

### Task 6: Fix Color Tone Consistency for "Tài liệu & kịch bản" Page

**Files:**
- Modify: `src/frontend/components/app/lead/DocsAndScenarios.tsx` (audit and fix any hardcoded colors)

**Interfaces:**
- Consumes: `DocsAndScenarios` from Task 3
- Produces: Color-consistent `DocsAndScenarios` using only design-token Tailwind classes

- [ ] **Step 1: Audit `DocsAndScenarios.tsx` for hardcoded colors**

Grep for any hex color values (`#`), arbitrary Tailwind values (`[#...]`), or raw color names (`text-gray-*`, `bg-gray-*`, `border-gray-*`). Replace each with the corresponding design token:
- `text-gray-900` / `text-gray-800` → `text-ink`
- `text-gray-600` / `text-gray-500` → `text-ink2` or `text-muted`
- `bg-gray-50` → `bg-mist`
- `border-gray-200` → `border-line`
- `border-gray-300` → `border-line`
- `text-blue-600` → `text-blue`
- `bg-blue-50` → `bg-blue-soft`
- Status colors: use `text-ok`/`bg-ok-soft` for success, `text-flag`/`bg-flag-soft` for error, `text-gold`/`bg-gold-soft` for warning
- Active tab: use `border-[#44403b] text-ink font-semibold` (matching sidebar active style)
- Inactive tab: use `text-muted hover:text-ink2`

- [ ] **Step 2: Audit the ScenarioStudio iframe theme sync**

Confirm `ScenarioStudio.tsx` already maps its internal CSS variables to `--dm-*` tokens (it does — via the `aliases` object). No changes needed unless Task 3 moved the iframe.

- [ ] **Step 3: Verify build**

Run: `cd "src/frontend" && npx next build --no-lint 2>&1 | tail -20`
Expected: Build succeeds

- [ ] **Step 4: Commit**

```bash
git add src/frontend/components/app/lead/DocsAndScenarios.tsx
git commit -m "style(lead): align Tài liệu & kịch bản colors with design tokens

Replace any hardcoded colors with token-based Tailwind classes to
maintain consistency with the rest of the system."
```
