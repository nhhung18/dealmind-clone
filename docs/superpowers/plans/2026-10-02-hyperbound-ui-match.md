# Hyperbound UI Match — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rewrite DealMind's app shell, card primitives, and call interface to visually match the Hyperbound design reference in `design_references/src/`.

**Architecture:** Four targeted layers — (1) global `.card` primitive and page backgrounds in `globals.css`, (2) the `AppNav` sidebar component, (3) the `PageShell` page wrapper, (4) the `CallRoom` call interface avatar+controls. Business logic, server actions, routing, and data are untouched. Only JSX presentation and CSS utilities change.

**Tech Stack:** Next.js 15 App Router, Tailwind CSS v4 with `@theme inline`, TypeScript 5, lucide-react.

**Spec:** `design_references/src/` — primary screenshots and code are in `design_references/src/Improve_UI/` (images) and `design_references/src/components/sites/app-hyperbound-ai-3863d298/` + `design_references/src/app/(app)/` (code). Current token system lives in `src/frontend/app/globals.css`.

## Global Constraints

- All existing `--dm-*` CSS custom properties must remain untouched — other components depend on them.
- No new npm packages; use existing lucide-react, clsx, tailwind-merge.
- No changes to any server action, API route, hook, redirect logic, or data model.
- `npm run typecheck -- --incremental false` and `npm run build` must pass after every task.
- Run commands with `export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"` prepended.
- Working directory for npm commands: `src/frontend/`.
- Dark-mode variants must be included for every new utility class.

## Review Focus

- **Sidebar icon mismatch**: `AppNav` maps `item.icon` through a custom `<Icon name={...}>` component — if an icon name string has no lucide mapping the icon silently disappears; verify every nav item still shows an icon after the sidebar rewrite.
- **Mobile overlay regression**: `AppNav` has a mobile drawer that opens on small screens; the width and `bg` change must not break the backdrop-click-to-close or Escape key handler already wired up.
- **Dark mode contrast**: the new Hyperbound palette uses near-white (`#f7fbff`) sidebar bg which in dark mode must map to the existing `--dm-mist` value, not stay hard-coded white.
- **Card hover state**: `.card:hover` currently applies `shadow-bento-hover`; this must be preserved even after the border/radius update so hover feedback still works.
- **CallRoom slab-* token usage**: `CallRoom.tsx` uses `text-slab-*`, `bg-slab`, `border-slab-line` tokens inside the transcript area — these tokens remain valid; only the *outer* setup/live avatar sections change.

---

## File Map

| File | Change |
|------|--------|
| `src/frontend/app/globals.css` | Add `.sidebar-hb` and update `.card` + `.page-header` utilities |
| `src/frontend/components/app/AppNav.tsx` | Full sidebar visual rewrite: bg, active state, structure, user card |
| `src/frontend/components/app/PageShell.tsx` | Header bg/border, content wrapper bg |
| `src/frontend/app/(app)/layout.tsx` | Outer wrapper bg |
| `src/frontend/components/app/trainee/CallRoom.tsx` | Setup screen avatar, Begin Call button; live screen AI avatar with glow |

---

## Task 1: Update `.card` primitive and add page-header utility

**Files:**
- Modify: `src/frontend/app/globals.css` — `@layer components` block around line 355

**Interfaces:**
- Produces: `.card` class with `rounded-xl border border-gray-200 bg-white shadow-sm`; `.page-header` utility; `.sidebar-hb` utility for sidebar background.
- Other tasks consume `.page-header` (Task 3) and `.sidebar-hb` (Task 2).

- [ ] **Step 1: Update `.card` component class**

In the `@layer components` block, replace the existing `.card` definition:
```css
.card {
  background: var(--dm-paper);
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  box-shadow: 0 1px 3px rgb(0 0 0 / 4%), 0 1px 2px rgb(0 0 0 / 3%);
  transition: box-shadow 0.2s ease, border-color 0.2s ease;
}
.card:hover {
  box-shadow: 0 4px 12px rgb(0 0 0 / 7%), 0 1px 3px rgb(0 0 0 / 4%);
}
```

- [ ] **Step 2: Add `.page-header` utility after `.card`**

```css
.page-header {
  background: var(--dm-paper);
  border-bottom: 1px solid #e5e7eb;
  padding: 20px 32px;
}
```

Dark-mode override inside the existing dark `:root` blocks in `globals.css` — add inside each:
```css
--dm-card-border: #263347;
```
Then update `.card` border to `border: 1px solid var(--dm-card-border, #e5e7eb);` and `.page-header` border similarly.

- [ ] **Step 3: Add `.sidebar-hb` utility**

```css
.sidebar-hb {
  background: #f7fbff;
  border-right: 1px solid #e9f0f8;
}
```
Dark-mode: inside the `:root[data-theme="dark"]` and `@media (prefers-color-scheme: dark) :root:not([data-theme="light"])` blocks, add `--dm-sidebar-hb-bg: var(--dm-mist);` and update `.sidebar-hb` to use `background: var(--dm-sidebar-hb-bg, #f7fbff);`.

- [ ] **Step 4: Run typecheck**

```bash
export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh" && cd "src/frontend" && npm run typecheck -- --incremental false 2>&1 | tail -5
```
Expected: no errors (CSS-only change).

- [ ] **Step 5: Commit**

```bash
git add src/frontend/app/globals.css
git commit -m "style: update .card primitive and add .page-header/.sidebar-hb utilities to match Hyperbound reference

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 2: Redesign AppNav sidebar

**Files:**
- Modify: `src/frontend/components/app/AppNav.tsx`

**Interfaces:**
- Consumes: `.sidebar-hb` from Task 1.
- Props unchanged: `{ role: Role; name: string; email: string }`.

The reference sidebar (`design_references/src/components/sites/app-hyperbound-ai-3863d298/shared/AppSidebar.tsx`) shows:
- Bg: `#f7fbff`, border-right `border-gray-100`
- Active item: `bg-[#e8f1ff] text-blue-900`, icon `text-blue-600`
- Inactive item: `text-gray-600 hover:bg-gray-100 hover:text-gray-900`
- No section-group headers (or make them very subtle)
- Width `w-64` (up from `w-60`)
- User card at bottom: same structure, but border `border-gray-200`, subtle shadow

- [ ] **Step 1: Update `SidebarBody` — background and active nav styles**

In `SidebarBody`, change:
- Outer `<div>` class: replace `flex h-full flex-col` → `flex h-full flex-col bg-[#f7fbff] dark:bg-mist`
- Top brand/role section `border-b border-line-soft px-4 py-4` → `border-b border-gray-100 dark:border-line-soft px-4 py-4`
- Role badge: keep structure, but change from teal chip → gray pill: `rounded-full border border-gray-200 bg-white dark:border-line dark:bg-mist px-2.5 py-0.5 text-[11px] font-medium text-gray-600 dark:text-muted`
- Active nav item: replace `bg-teal-soft font-semibold text-teal` → `bg-[#e8f1ff] font-semibold text-blue-900 dark:bg-blue-soft dark:text-blue-hi`
- Active nav icon: replace `text-teal` → `text-blue-600 dark:text-blue-hi`
- Inactive hover: replace `hover:bg-mist hover:text-ink` → `hover:bg-gray-100 hover:text-gray-900 dark:hover:bg-mist2 dark:hover:text-ink`
- Section group titles `text-muted` → `text-[9px] font-bold tracking-[0.15em] text-gray-400 dark:text-muted`

- [ ] **Step 2: Update `SidebarBody` — bottom user card**

Replace bottom `<div>` styling:
- Outer border: `border-t border-gray-100 dark:border-line-soft px-3 py-3`
- Avatar circle: keep initials logic, update class → `grid h-8 w-8 shrink-0 place-items-center rounded-full bg-gray-100 dark:bg-mist2 font-mono text-[11px] font-bold text-gray-600 dark:text-ink2`
- Logout button: `w-full rounded-lg border border-gray-200 dark:border-line bg-white dark:bg-mist px-3 py-1.5 text-[13px] font-medium text-gray-700 dark:text-ink2 transition-colors hover:bg-gray-50 dark:hover:bg-mist2 hover:border-red-200 hover:text-red-600`

- [ ] **Step 3: Update desktop `<aside>` width and bg**

In `AppNav`, change desktop aside:
```
className="sticky top-0 hidden h-dvh w-64 shrink-0 sidebar-hb lg:block"
```
(was `w-60 border-r border-line bg-paper`)

- [ ] **Step 4: Update mobile header and drawer**

Mobile header (`<div className="sticky top-0 ...">`) — change `bg-paper/80` → `bg-white/80 dark:bg-mist/80`.
Mobile drawer width: change `w-[17rem]` → `w-64`, remove `border-r border-line bg-paper`, add `sidebar-hb`.

- [ ] **Step 5: Run typecheck + build**

```bash
export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh" && cd "src/frontend" && npm run typecheck -- --incremental false 2>&1 | tail -5 && npm run build 2>&1 | tail -10
```
Expected: 0 type errors, build completes with all routes.

- [ ] **Step 6: Commit**

```bash
git add src/frontend/components/app/AppNav.tsx
git commit -m "style(AppNav): redesign sidebar to match Hyperbound reference — blue active state, #f7fbff bg, w-64

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 3: Update PageShell and app layout backgrounds

**Files:**
- Modify: `src/frontend/components/app/PageShell.tsx`
- Modify: `src/frontend/app/(app)/layout.tsx`

**Interfaces:**
- Consumes: `.page-header` from Task 1.
- No interface changes — `PageShell` props stay identical.

The reference app layout (`design_references/src/app/(app)/layout.tsx`) shows:
- Outer `<div>`: `bg-[#f7fbff]`
- Main content area: `bg-[#f3f9ff]` wrapper, then each page is `bg-white`
- Page header: `border-b border-gray-200 px-8 py-5 bg-white`, `text-xl font-bold text-gray-900`
- Page content body: `px-8 py-6 bg-white`

- [ ] **Step 1: Update `(app)/layout.tsx` outer wrapper**

Change outer `<div className="lg:flex">` → `<div className="lg:flex min-h-dvh bg-[#f3f9ff] dark:bg-canvas">`.
Change main content `<div className="flex min-h-dvh min-w-0 flex-1 flex-col">` — add `bg-white dark:bg-paper`.

- [ ] **Step 2: Update `PageShell` header**

Replace `<header className="border-b border-line-soft bg-mist px-5 py-7 sm:px-7">` →
```tsx
<header className="page-header px-5 py-6 sm:px-8 dark:bg-paper dark:border-line-soft">
```
Change `h1` class: `font-display text-[clamp(20px,2.5vw,24px)] font-bold text-gray-900 dark:text-ink` (smaller, matching reference's `text-xl font-bold`).
Change `p` desc: `text-[13.5px] leading-[1.55] text-gray-500 dark:text-ink2`.

- [ ] **Step 3: Update `PageShell` content wrapper**

Replace `<div className="mx-auto w-full max-w-[1200px] px-5 py-7 sm:px-7">` →
```tsx
<div className="mx-auto w-full max-w-[1200px] px-5 py-6 sm:px-8">
```

- [ ] **Step 4: Update `SampleDataNotice`**

Change from teal-soft box → gray style matching reference info notice:
```tsx
<p className="mb-6 flex items-start gap-2.5 rounded-xl border border-dashed border-gray-200 dark:border-line bg-gray-50 dark:bg-mist px-4 py-2.5 text-[12.5px] leading-[1.5] text-gray-600 dark:text-ink2">
```
Keep the SVG icon but change `text-teal` → `text-gray-400 dark:text-muted`.

- [ ] **Step 5: Run typecheck + build**

```bash
export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh" && cd "src/frontend" && npm run typecheck -- --incremental false 2>&1 | tail -5 && npm run build 2>&1 | tail -10
```
Expected: 0 errors.

- [ ] **Step 6: Commit**

```bash
git add src/frontend/components/app/PageShell.tsx src/frontend/app/(app)/layout.tsx
git commit -m "style(layout): update app shell backgrounds and PageShell header to match Hyperbound reference

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 4: Redesign CallRoom — setup avatar and live call interface

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx`

**Interfaces:**
- No prop changes. Only the JSX for (a) setup screen persona card and begin-call button, and (b) live screen AI avatar circle change.
- The transcript area (lines using `slab-*` tokens), the score panel, and post-call sections are **not changed**.

The reference `CallInterface.tsx` shows:
- Avatar: 140×140 px circle, `bg-gradient-to-br from-[#31c393] to-[#2091ae]`, glow via `shadow-*` when talking/thinking
- State `"talking"`: `shadow-[0_0_16px_rgba(255,255,255,0.8),0_0_4px_#31c393]`
- State `"thinking"`: `shadow-[0_0_16px_#c29432,0_0_4px_#c39531]`
- Timer: `font-mono text-3xl tabular-nums text-gray-900`
- Status label: `text-sm text-gray-500` below timer
- Mic button: `h-12 w-12 rounded-full bg-gray-100 hover:bg-gray-200`
- End call: `h-14 w-14 rounded-full bg-red-500 hover:bg-red-600`

The reference `BotPersonaCard.tsx` (in buyers) shows the setup/persona card before starting. Map this to the existing setup phase persona display in `CallRoom.tsx`.

- [ ] **Step 1: Update setup-phase persona card**

Locate the section in `CallRoom.tsx` where the persona is displayed during `phase === "setup"` (look for `CALL_SCENARIO.customer` or similar). Update the avatar circle from the current slab-theme style to:
```tsx
className="flex h-[120px] w-[120px] items-center justify-center rounded-full bg-gradient-to-br from-[#31c393] to-[#2091ae] text-3xl font-bold text-white select-none shadow-lg"
```
Wrap this section in `bg-white dark:bg-paper rounded-2xl border border-gray-200 dark:border-line p-6`.

- [ ] **Step 2: Update Begin Call button**

Locate the "Bắt đầu cuộc gọi" button (currently `bg-teal`). Update to:
```tsx
className="flex w-full items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r from-[#31c393] to-[#2091ae] px-5 py-3.5 text-[15px] font-bold text-white transition-all hover:brightness-105 hover:shadow-lg"
```

- [ ] **Step 3: Update live-call AI avatar in `phase === "live"`**

Locate the customer avatar circle in the live section (currently `border-slab-blue bg-slab2 text-slab-blue`). Replace the outer animated ping and avatar circle with:

```tsx
{/* animated ping for "customer speaking" state */}
{snap.mode === "customer" && (
  <span aria-hidden="true"
    className="absolute inset-0 animate-ping rounded-full bg-[#31c393]/20"
  />
)}
<span
  className={`relative grid h-20 w-20 place-items-center rounded-full
    bg-gradient-to-br from-[#31c393] to-[#2091ae]
    font-display text-[22px] font-extrabold text-white
    transition-shadow duration-500
    ${snap.mode === "customer"
      ? "shadow-[0_0_16px_rgba(49,195,147,0.6),0_0_4px_#31c393]"
      : "shadow-none"
    }`}
>
  KH
</span>
```

Keep all surrounding `statusText`, `Bars`, timer, and transcript code unchanged.

- [ ] **Step 4: Run typecheck + build**

```bash
export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh" && cd "src/frontend" && npm run typecheck -- --incremental false 2>&1 | tail -5 && npm run build 2>&1 | tail -10
```
Expected: 0 errors, build passes.

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/app/trainee/CallRoom.tsx
git commit -m "style(CallRoom): gradient avatar and glow effects matching Hyperbound call interface reference

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

---

## Task 5: Full build verification + STATUS.md update

**Files:**
- Modify: `docs/STATUS.md`

- [ ] **Step 1: Full typecheck**

```bash
export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh" && cd "src/frontend" && npm run typecheck -- --incremental false 2>&1 | tail -5
```
Expected: exit 0, no errors.

- [ ] **Step 2: Full production build**

```bash
export NVM_DIR="$HOME/.nvm" && [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh" && cd "src/frontend" && npm run build 2>&1 | tail -15
```
Expected: all pages compile, no build errors.

- [ ] **Step 3: Check for remaining hard-coded colors**

```bash
grep -rn --include='*.tsx' --include='*.ts' 'bg-paper\|bg-canvas\|bg-mist[^2]' src/frontend/components/app/AppNav.tsx src/frontend/components/app/PageShell.tsx src/frontend/app/\(app\)/layout.tsx
```
Scan the output. Any remaining `bg-paper` or `bg-canvas` in these three files that should have changed to white/sidebar-hb must be addressed.

- [ ] **Step 4: Update docs/STATUS.md**

Add a row to the "Thay đổi gần đây" table:
```
| 2026-10-02 | Redesign UI to match Hyperbound design reference: updated `.card` primitive (border-gray-200, rounded-xl, shadow-sm), sidebar bg (`#f7fbff`) and active nav (blue), PageShell white header, app layout outer bg, CallRoom gradient avatar. Login page already redesigned separately. | Frontend typecheck và `npm run build` đạt; smoke-checked sidebar active state, card hover, dark-mode token fallbacks. |
```

- [ ] **Step 5: Commit**

```bash
git add docs/STATUS.md
git commit -m "docs: update STATUS.md with Hyperbound UI match redesign

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```
