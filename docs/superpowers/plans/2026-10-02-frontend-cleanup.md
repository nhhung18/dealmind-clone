# Frontend Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace all hardcoded Tailwind colors with design tokens for dark-mode support, track new files in git, and remove dead code.

**Architecture:** Pure CSS class replacements in 3 files (login page, LoginForm, AppNav) mapping hardcoded gray/teal/blue values to the `--dm-*` token system in `globals.css`. Plus git hygiene: stage 4 new marketing components, add `design_references/` to `.gitignore`, delete orphaned `ValueProps.tsx`, delete unused `ProofStrip.tsx`.

**Tech Stack:** Next.js 15, Tailwind CSS v4 with `@theme inline` tokens

**Spec:** `src/frontend/AUDIT_FRONTEND.md`, `design_references/UI_REDESIGN_PLAN.md`

## Global Constraints

- Never modify `app/actions/auth.ts` — security constraint from redesign plan.
- All colors must use token classes (`bg-paper`, `text-ink`, `border-line`, etc.) — never hardcoded Tailwind (`bg-white`, `text-gray-900`, `border-gray-200`).
- `bg-[#hex]` is forbidden except for colors that have no token equivalent and don't need dark-mode inversion.
- Build (`npx next build`) must pass after every task.

## Review Focus

1. **Dark-mode rendering on login page** — after Task 1+2, switching to dark mode should show correct contrast; white-on-white or black-on-black means a missed replacement.
2. **AppNav trainee vs non-trainee layout** — Task 3 touches both code paths; the trainee-specific `bg-[#f7fbff]` cards and the non-trainee role badge must both render correctly in dark mode.
3. **Active nav state colors** — `bg-[#e8f1ff]` / `text-blue-900` replacements must use `bg-blue-soft` / `text-blue-hi` and their existing dark-mode values, not introduce new tokens.
4. **ProofStrip removal** — Task 5 deletes `ProofStrip.tsx`; verify no other page imports it (currently none do after the home page redesign).
5. **Hover states on logout button** — `hover:border-red-200 hover:text-red-600` has no token; use `hover:border-flag-edge hover:text-flag`.

---

### Task 1: Login page — hardcoded → tokens

**Files:**
- Modify: `src/frontend/app/(auth)/login/page.tsx`

**Interfaces:**
- Consumes: token classes from `globals.css` (`bg-canvas`, `text-ink`, `border-line`, `bg-paper`, `text-muted`, `text-teal`)
- Produces: dark-mode-ready login page layout

**Token mapping (every replacement in this file):**

| Line | From | To |
|------|------|----|
| 20 | `bg-white` | `bg-canvas` |
| 20 | `text-gray-900` | `text-ink` |
| 26 | `text-gray-900` | `text-ink` |
| 34 | `text-gray-900` | `text-ink` |
| 38 | `text-gray-900` | `text-ink` |
| 43 | `border-gray-200 bg-white` | `border-line bg-paper` |
| 57 | `text-gray-500` | `text-muted` |
| 59 | `text-teal-700` | `text-teal` |

- [ ] **Step 1: Replace all hardcoded classes in `login/page.tsx`**

Apply the 8 replacements from the table above. No logic changes.

- [ ] **Step 2: Verify build**

Run: `npx next build 2>&1 | tail -5`
Expected: build succeeds, no errors.

- [ ] **Step 3: Commit**

```bash
git add src/frontend/app/\(auth\)/login/page.tsx
git commit -m "style(login): replace hardcoded colors with design tokens for dark-mode"
```

---

### Task 2: LoginForm — hardcoded → tokens

**Files:**
- Modify: `src/frontend/components/LoginForm.tsx`

**Interfaces:**
- Consumes: token classes (`bg-teal`, `text-ink`, `border-line`, `bg-paper`, `text-muted`, `bg-mist`, `border-flag-edge`, `bg-flag-soft`, `text-flag`, `bg-teal-soft`, `text-teal`)
- Produces: dark-mode-ready login form

**Token mapping:**

| Line | Component | From | To |
|------|-----------|------|----|
| 21 | Submit btn | `bg-[#0d9488]` | `bg-teal` |
| 21 | Submit hover | `hover:bg-teal-700` | `hover:bg-teal-hi` |
| 45 | Label | `text-gray-900` | `text-ink` |
| 57 | Input | `border-gray-300 bg-white text-gray-900` | `border-line bg-paper text-ink` |
| 57 | Placeholder | `placeholder:text-gray-400` | `placeholder:text-muted` |
| 57 | Focus | `focus:border-teal-600 focus:ring-teal-600` | `focus:border-teal focus:ring-teal` |
| 62 | Label | `text-gray-900` | `text-ink` |
| 74 | Input | same pattern as line 57 | same tokens |
| 80 | Error | `border-rose-200 bg-rose-50 text-rose-700` | `border-flag-edge bg-flag-soft text-flag` |
| 96 | OR bg | `bg-white` | `bg-paper` |
| 96 | OR text | `text-gray-500` | `text-muted` |
| 104 | Caption | `text-gray-500` | `text-muted` |
| 115 | Hint btn | `border-gray-200 bg-white text-gray-900` | `border-line bg-paper text-ink` |
| 115 | Hint hover | `hover:bg-gray-50` | `hover:bg-mist` |
| 117 | Badge | `bg-teal-50 text-teal-800` | `bg-teal-soft text-teal` |
| 121 | Name | `text-gray-900` | `text-ink` |
| 124 | Email | `text-gray-500` | `text-muted` |

- [ ] **Step 1: Replace all hardcoded classes in `LoginForm.tsx`**

Apply all replacements from the table. No logic changes.

- [ ] **Step 2: Verify build**

Run: `npx next build 2>&1 | tail -5`
Expected: build succeeds.

- [ ] **Step 3: Commit**

```bash
git add src/frontend/components/LoginForm.tsx
git commit -m "style(LoginForm): replace hardcoded colors with design tokens for dark-mode"
```

---

### Task 3: AppNav — unify color system

**Files:**
- Modify: `src/frontend/components/app/AppNav.tsx`

**Interfaces:**
- Consumes: token classes (`text-ink`, `border-line-soft`, `bg-mist`, `bg-paper`, `text-muted`, `bg-blue-soft`, `text-blue-hi`, `text-blue`, `border-blue-edge`, `text-ink2`, `border-line`, `hover:bg-mist`, `hover:text-flag`, `border-flag-edge`)
- Produces: fully token-based sidebar, dark-mode-ready

**Token mapping (key replacements):**

| From | To | Notes |
|------|----|-------|
| `text-gray-900` | `text-ink` | Brand, labels, names |
| `border-gray-100` | `border-line-soft` | Section dividers |
| `border-gray-200` | `border-line` | Cards, buttons |
| `bg-white` | `bg-paper` | Cards, buttons |
| `bg-[#f7fbff]` | `bg-mist` | Trainee background |
| `bg-[#e8f1ff]` | `bg-blue-soft` | Active nav item, avatar |
| `text-blue-900` | `text-blue-hi` | Active nav text |
| `text-blue-600` | `text-blue` | Active icon |
| `border-blue-200` | `border-blue-edge` | Active nav border |
| `text-gray-600` | `text-ink2` | Inactive nav, role badge |
| `text-gray-500` | `text-muted` | Email, demo label |
| `text-gray-400` | `text-muted` | Group headings, demo label |
| `text-gray-700` | `text-ink2` | Button text |
| `bg-gray-100` | `bg-mist` | Avatar bg, mobile avatar |
| `bg-gray-50` | `bg-mist` | Hover states |
| `hover:bg-gray-50` | `hover:bg-mist` | Buttons |
| `hover:text-gray-900` | `hover:text-ink` | Inactive nav hover |
| `hover:border-red-200` | `hover:border-flag-edge` | Logout hover |
| `hover:text-red-600` | `hover:text-flag` | Logout hover |
| `bg-white/80` | `bg-paper/80` | Mobile top bar |

Also remove all `dark:` overrides that are now redundant (tokens handle both modes automatically):
- `dark:border-line-soft`, `dark:border-line`, `dark:bg-mist`, `dark:text-muted`, `dark:text-ink2`, `dark:text-ink`, `dark:bg-mist2`, `dark:hover:bg-mist2`, `dark:hover:text-ink`, `dark:bg-blue-soft`, `dark:text-blue-hi`

- [ ] **Step 1: Replace all hardcoded classes and remove redundant `dark:` overrides**

Apply all replacements. Remove every `dark:` class whose base class is now a token (the token already has dark values). No logic changes.

- [ ] **Step 2: Verify build**

Run: `npx next build 2>&1 | tail -5`
Expected: build succeeds.

- [ ] **Step 3: Commit**

```bash
git add src/frontend/components/app/AppNav.tsx
git commit -m "style(AppNav): replace hardcoded colors with design tokens, remove redundant dark: overrides"
```

---

### Task 4: Git hygiene — stage new files, gitignore design_references

**Files:**
- Stage: `src/frontend/components/AnnouncementBanner.tsx`
- Stage: `src/frontend/components/CapabilityMarquee.tsx`
- Stage: `src/frontend/components/FAQSection.tsx`
- Stage: `src/frontend/components/RevenueActivation.tsx`
- Modify: `.gitignore` (root)

- [ ] **Step 1: Add `design_references/` to root `.gitignore`**

Append `design_references/` at the end of the root `.gitignore`.

- [ ] **Step 2: Stage and commit**

```bash
git add src/frontend/components/AnnouncementBanner.tsx \
        src/frontend/components/CapabilityMarquee.tsx \
        src/frontend/components/FAQSection.tsx \
        src/frontend/components/RevenueActivation.tsx \
        .gitignore
git commit -m "chore: track new marketing components, gitignore design_references"
```

---

### Task 5: Remove dead files

**Files:**
- Delete: `src/frontend/components/ValueProps.tsx`
- Delete: `src/frontend/components/ProofStrip.tsx`

**Pre-check:** `ProofStrip` is no longer imported by any file (removed from `page.tsx` in the home page redesign). `ValueProps` is not imported by any file.

- [ ] **Step 1: Verify no imports exist**

Run: `grep -rl "import.*ProofStrip\|import.*ValueProps" src/frontend/ --include="*.tsx" --include="*.ts"`
Expected: no output.

- [ ] **Step 2: Delete files and commit**



### Task 6: Other tasks 
- In HomePage, delete div "Phân quyền & Vai trò người dùng", "Tìm hiểu chi tiết", "Câu hỏi thường gặp" 
- Sync color, use #44403b


```bash
git rm src/frontend/components/ValueProps.tsx src/frontend/components/ProofStrip.tsx
git commit -m "chore: remove orphaned ValueProps and unused ProofStrip components"
```
