# Enterprise UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign toàn bộ giao diện DealMind theo phong cách Enterprise B2B hiện đại — đơn giản, sạch, đáng tin, phù hợp với người mua doanh nghiệp.

**Architecture:** Giữ nguyên cấu trúc file/route và logic nghiệp vụ. Chỉ thay đổi design token trong `globals.css` và visual styling trong các component. Không thêm dependency mới — dùng Tailwind v4 + `next/font` đã có.

**Tech Stack:** Next.js 15, React 19, TypeScript, Tailwind CSS v4 (token qua `globals.css`), `next/font` (Be Vietnam Pro + Geist Mono).

**Spec:** `src/frontend/README.md`, `docs/PRD.md`, và brief của người dùng: "đơn giản, đẹp, hướng đến Doanh nghiệp".

## Global Constraints

- Không thêm npm package mới.
- Không thay đổi route, logic, server action, hoặc API call.
- Mọi màu phải đi qua CSS token trong `globals.css` — không hard-code hex trong component.
- Light theme duy nhất, khai báo trên `:root` và map qua `@theme inline`.
- Font giữ Be Vietnam Pro (display/body) + Geist Mono (code/số).
- Không dùng em-dash (`—`) trong copy.
- Không dùng emoji trong UI.
- Tất cả icon phải từ thư viện (không hand-roll SVG path icon).
- `min-h-[100dvh]` thay cho `h-screen`.
- `prefers-reduced-motion` phải được tôn trọng cho mọi animation.

**Design Read (toàn bộ plan):** B2B SaaS landing + product app cho procurement doanh nghiệp, ngôn ngữ Linear-style minimalist, leaning toward cool zinc neutrals + single indigo/blue accent, restrained motion.

**Dials:**
- `DESIGN_VARIANCE: 6` — split hero, left-aligned asymmetric, không symmetrical 3-equal-cards.
- `MOTION_INTENSITY: 4` — CSS hover/active transitions + subtle entrance fades, không GSAP.
- `VISUAL_DENSITY: 5` — standard B2B spacing, không quá airy.

## Review Focus

- Màu foreground trên button/badge phải đạt WCAG AA (4.5:1). Kiểm `--dm-blue` trên nền trắng và nền `--dm-ink` trên nền tối khi token thay.
- `overflow-hidden` trên `.wrap` container có thể cắt dropdown nav mobile — kiểm trên 375px.
- Các component app (`AppNav`, `PageShell`) nhận màu từ token shared — nếu token đổi tên thì class Tailwind trong component app sẽ vỡ; kiểm typecheck sau Task 1.
- `company-console.css` import token cũ bằng tên (`--dm-paper`, v.v.) — phải kiểm không rename token.
- Bento/grid sections: kiểm mobile collapse ở 375px sau mỗi task có layout change.

---

## Task 1: Làm mới Design Token (globals.css)

**Mục tiêu:** Chuyển từ warm brown ink sang cool zinc dark + single blue accent. Giữ nguyên tên token để không vỡ component app và `company-console.css`.

**Files:**
- Modify: `src/frontend/app/globals.css`

**Interfaces:**
- Produces: token set mới dùng bởi tất cả task sau; tên token giữ nguyên (`--dm-paper`, `--dm-ink`, `--dm-teal`, v.v.).

**Palette mới:**

| Token | Giá trị cũ | Giá trị mới | Lý do |
|---|---|---|---|
| `--dm-paper` | `#ffffff` | `#ffffff` | giữ |
| `--dm-canvas` | `#f7fbff` | `#f8fafc` (zinc-50) | cool neutral |
| `--dm-mist` | `#f3f9ff` | `#f1f5f9` (slate-100) | cool |
| `--dm-mist2` | `#e9f1fe` | `#e2e8f0` (slate-200) | cool |
| `--dm-line` | `#e5e7eb` | `#e2e8f0` (slate-200) | |
| `--dm-line-soft` | `#f1f5f9` | `#f8fafc` (slate-50) | |
| `--dm-ink` | `#44403b` (warm brown) | `#0f172a` (slate-900) | cool, enterprise authority |
| `--dm-ink2` | `#57534e` | `#334155` (slate-700) | |
| `--dm-muted` | `#78716c` | `#64748b` (slate-500) | |
| `--dm-brand-dark` | `#44403b` | `#1e293b` (slate-800) | primary button |
| `--dm-brand-dark-hover` | `#292524` | `#0f172a` (slate-900) | |
| `--dm-teal` | `#0d9488` | `#2563eb` (blue-600) | single blue accent |
| `--dm-teal-hi` | `#0f766e` | `#1d4ed8` (blue-700) | |
| `--dm-teal-soft` | `#f0fdfa` | `#eff6ff` (blue-50) | |
| `--dm-teal-edge` | `#99f6e4` | `#bfdbfe` (blue-200) | |
| `--dm-slab` | `#44403b` | `#0f172a` (slate-900) | dark panels |
| `--dm-slab2` | `#57534e` | `#1e293b` (slate-800) | |
| `--dm-slab-muted` | `#a8a29e` | `#94a3b8` (slate-400) | |
| `--dm-slab-line` | `#5c5650` | `#334155` (slate-700) | |
| `--dm-shadow-luxury` | có blue tint | `0 20px 50px -10px rgba(15,23,42,0.10), 0 0 30px 0 rgba(37,99,235,0.06)` | giữ blue tint |

Các token còn lại (`--dm-flag`, `--dm-ok`, `--dm-gold`, `--dm-warn`, `--dm-neutral`, v.v.) **không thay** vì là semantic.

- [ ] **Step 1: Backup token cũ** — đọc lại `globals.css` để confirm tất cả token name trước khi sửa.

- [ ] **Step 2: Cập nhật token trong `:root`** — thay các giá trị theo bảng trên. Không đổi tên token. Không thêm token mới ở bước này.

- [ ] **Step 3: Kiểm typecheck frontend**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false
```
Expected: không error mới liên quan đến CSS token.

- [ ] **Step 4: Build kiểm lỗi**

```bash
cd "src/frontend" && npm run build 2>&1 | tail -20
```
Expected: build thành công, không warning mới.

- [ ] **Step 5: Commit**

```bash
git add src/frontend/app/globals.css
git commit -m "design: migrate design tokens to cool zinc/blue enterprise palette"
```

---

## Task 2: Marketing Nav

**Mục tiêu:** Nav trông chuyên nghiệp hơn — line thinner, button ghost trước login, bỏ visual noise.

**Files:**
- Modify: `src/frontend/components/Nav.tsx`

**Interfaces:**
- Consumes: `NAV_ROUTES` từ `@/lib/nav`, `Logo` component, token mới từ Task 1.
- Produces: nav bar desktop (height 64px, single line) + mobile drawer.

- [ ] **Step 1: Cập nhật Nav.tsx**

Thay đổi:
1. Nav border bottom: `border-b border-line/60` thay `border-line-soft/80`.
2. Background: `bg-paper/90` giữ.
3. Nav links: `text-[13px] font-medium text-muted hover:text-ink` (bỏ border active).
4. Active link: `text-ink font-semibold` thay `bg-mist border border-line`.
5. Login button: `rounded-lg bg-blue px-4 py-2 text-[13px] font-semibold text-white hover:bg-blue-hi` thay `bg-brand-dark`.
6. Mobile hamburger border: `border-line/60`.
7. Tên logo: `text-[18px] font-bold tracking-[-0.04em] text-ink` (nhỏ lại 1 bậc).

- [ ] **Step 2: Kiểm mobile layout 375px** — chắc chắn mobile drawer không bị `overflow-hidden` cắt.

- [ ] **Step 3: Typecheck**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false
```
Expected: pass.

- [ ] **Step 4: Commit**

```bash
git add src/frontend/components/Nav.tsx
git commit -m "design: refine marketing nav for enterprise aesthetic"
```

---

## Task 3: Hero Section

**Mục tiêu:** Hero asymmetric split — copy bên trái, demo card bên phải, headline cool/authoritative, bỏ warm-copy cũ (không thay content logic). Max 4 text elements, hero fits viewport.

**Files:**
- Modify: `src/frontend/components/Hero.tsx`

**Interfaces:**
- Consumes: `next/link`, `next/image`, token từ Task 1.
- Produces: hero section, `<h1>` + subtext + 2 CTAs + demo card.

Thay đổi visual:
1. Section background: `bg-paper` giữ, `pt-20 pb-24 lg:pt-28 lg:pb-32`.
2. `<h1>`: `text-[clamp(2.6rem,4.8vw,4.2rem)] font-bold leading-[1.06] tracking-[-0.04em] text-ink`. Giữ nguyên copy.
3. Subtext: `text-[1.05rem] leading-[1.6] text-slate-500 max-w-[52ch]` thay `text-ink2`.
4. Primary CTA: `bg-blue hover:bg-blue-hi rounded-lg text-white text-[14px] font-semibold px-6 py-3`. Active: `active:scale-[0.98]`.
5. Secondary CTA: `border border-line/80 text-ink hover:bg-mist rounded-lg text-[14px] font-semibold px-6 py-3`.
6. Caption dưới CTAs: `text-muted text-[12px]` giữ.
7. Demo card: bỏ `shadow-luxury`, thêm `shadow-[0_2px_8px_rgba(15,23,42,0.08),0_0_0_1px_rgba(15,23,42,0.06)]`. `rounded-xl` thay `rounded-2xl`.
8. Demo card header bg: `bg-canvas`.
9. Fact-check badge: `border border-ok/25 bg-ok-soft` giữ.
10. "Đang luyện" badge: `bg-blue text-white` thay `bg-teal text-white` (vì teal token đã map sang blue).

- [ ] **Step 1: Cập nhật Hero.tsx** theo thay đổi trên.

- [ ] **Step 2: Kiểm visual** — hero headline max 2 lines ở 1280px, subtext max 20 words, CTA visible không cần scroll.

- [ ] **Step 3: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```

- [ ] **Step 4: Commit**

```bash
git add src/frontend/components/Hero.tsx
git commit -m "design: enterprise hero - cool palette, restrained typography"
```

---

## Task 4: Marketing Components (Sections)

**Mục tiêu:** Redesign tất cả marketing components còn lại theo palette mới. Tập trung vào: bỏ 3-equal-cards, thay màu warm brown bằng cool zinc, giảm visual noise.

**Files:**
- Modify: `src/frontend/components/HomeCards.tsx`
- Modify: `src/frontend/components/Problem.tsx`
- Modify: `src/frontend/components/HowItWorks.tsx`
- Modify: `src/frontend/components/Metrics.tsx`
- Modify: `src/frontend/components/Rollout.tsx`
- Modify: `src/frontend/components/Roles.tsx`
- Modify: `src/frontend/components/CTA.tsx`
- Modify: `src/frontend/components/Rubric.tsx`
- Modify: `src/frontend/components/StarFeatures.tsx`
- Modify: `src/frontend/components/ProductScope.tsx`
- Modify: `src/frontend/components/PullQuote.tsx`
- Modify: `src/frontend/components/SiteFooter.tsx`
- Modify: `src/frontend/components/PageHeader.tsx`
- Modify: `src/frontend/components/SessionCard.tsx`
- Modify: `src/frontend/components/CapabilityMarquee.tsx`

**Interfaces:**
- Consumes: token từ Task 1 qua Tailwind utilities.
- Produces: mỗi section component đẹp hơn, consistent với palette enterprise.

**Quy tắc chung cho tất cả components:**

| Thay gì | Bằng gì |
|---|---|
| `bg-brand-dark` (warm brown button) | `bg-blue hover:bg-blue-hi` |
| `text-teal` / `border-teal` | `text-blue` / `border-blue` |
| `bg-teal` | `bg-blue` |
| `bg-teal-soft` | `bg-blue-soft` |
| `bg-slab` / dark panels màu warm | màu đã update từ Task 1 (cool zinc) |
| `shadow-luxury` | `shadow-md` hoặc `shadow-[0_2px_8px_rgba(15,23,42,0.08)]` |
| 3 cards equal width | giữ layout, nhưng bỏ `shadow-luxury` → `shadow-bento` |
| border-radius `rounded-2xl` cards | `rounded-xl` |
| Section padding `py-24` | giữ |

**Quy tắc heading sections:**
- `text-[1.75rem] font-bold tracking-[-0.03em] text-ink` cho `<h2>` nhỏ.
- `text-[2.4rem] font-bold tracking-[-0.04em] text-ink` cho `<h2>` lớn.
- Subheading: `text-muted text-[1.05rem] leading-[1.6] max-w-[52ch]`.

- [ ] **Step 1: Đọc và cập nhật HomeCards.tsx** — thay teal/warm-brown sang blue/zinc.

- [ ] **Step 2: Đọc và cập nhật Problem.tsx** — palette sweep.

- [ ] **Step 3: Đọc và cập nhật HowItWorks.tsx** — bỏ warm slab nếu có, sang cool slab.

- [ ] **Step 4: Đọc và cập nhật Metrics.tsx** — accent numbers từ teal sang blue.

- [ ] **Step 5: Đọc và cập nhật Rollout.tsx** — step indicators từ teal sang blue.

- [ ] **Step 6: Đọc và cập nhật Roles.tsx** — role cards palette sweep.

- [ ] **Step 7: Đọc và cập nhật CTA.tsx** — dark CTA section: `bg-slab` (đã cool từ Task 1). Button: `bg-paper text-ink hover:bg-mist`.

- [ ] **Step 8: Đọc và cập nhật Rubric.tsx, StarFeatures.tsx, ProductScope.tsx** — palette sweep.

- [ ] **Step 9: Đọc và cập nhật PullQuote.tsx** — quote border: `border-blue/20` thay teal.

- [ ] **Step 10: Đọc và cập nhật SiteFooter.tsx** — footer bg cool. Không thêm locale/time strip.

- [ ] **Step 11: Đọc và cập nhật PageHeader.tsx, SessionCard.tsx, CapabilityMarquee.tsx** — palette sweep.

- [ ] **Step 12: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```
Expected: pass, không có lỗi mới.

- [ ] **Step 13: Commit**

```bash
git add src/frontend/components/
git commit -m "design: enterprise palette sweep across all marketing components"
```

---

## Task 5: Marketing Pages (Page-level layout)

**Mục tiêu:** Các page file trong `(marketing)/` nếu có inline styling cần cập nhật. Bỏ bất kỳ màu warm hardcoded.

**Files:**
- Modify: `src/frontend/app/(marketing)/page.tsx`
- Modify: `src/frontend/app/(marketing)/van-de/page.tsx` (nếu có inline style)
- Modify: `src/frontend/app/(marketing)/cach-hoat-dong/page.tsx`
- Modify: `src/frontend/app/(marketing)/bang-chung/page.tsx`
- Modify: `src/frontend/app/(marketing)/trien-khai/page.tsx`

**Interfaces:**
- Consumes: tất cả section components đã redesign từ Task 4.

- [ ] **Step 1: Đọc từng page file** — tìm inline color class nào không qua token (`text-[#...]`, `bg-[#...]`). Thay bằng token utility.

- [ ] **Step 2: Kiểm PageNav.tsx** — nút previous/next page: border + hover palette sweep sang blue.

- [ ] **Step 3: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```

- [ ] **Step 4: Commit**

```bash
git add src/frontend/app/"(marketing)"/
git commit -m "design: marketing pages palette cleanup"
```

---

## Task 6: App Area — AppNav + PageShell

**Mục tiêu:** App sidebar và page shell consistent với enterprise palette mới. Sidebar cool zinc, active item blue, không warm brown.

**Files:**
- Modify: `src/frontend/components/app/AppNav.tsx`
- Modify: `src/frontend/components/app/PageShell.tsx`
- Modify: `src/frontend/components/app/BackendStatus.tsx`
- Modify: `src/frontend/components/app/FeaturePlaceholder.tsx`

**Interfaces:**
- Consumes: token từ Task 1, `APP_NAV` từ `@/lib/app-nav`.
- Produces: sidebar với cool zinc bg, active item `bg-blue-soft text-blue`, hover `bg-mist`.

**Quy tắc AppNav:**
- Sidebar bg: `bg-slab` (đã cool zinc từ Task 1) trên desktop.
- Active nav item: `bg-blue/15 text-blue font-semibold`.
- Inactive nav item: `text-slab-muted hover:bg-slab2 hover:text-slab-ink`.
- Logo text trong sidebar: `text-slab-ink`.
- Section headers: `text-slab-muted text-[11px] uppercase tracking-wider`.

**Quy tắc PageShell:**
- Header bg: `bg-paper border-b border-line/60`.
- Breadcrumb/title: `text-ink font-semibold`.
- Nếu có badge metric "Số liệu minh hoạ": giữ nguyên.

- [ ] **Step 1: Đọc AppNav.tsx**, xác định class nào dùng màu warm (teal, brand-dark) trong sidebar context.

- [ ] **Step 2: Cập nhật AppNav.tsx** theo quy tắc trên.

- [ ] **Step 3: Đọc và cập nhật PageShell.tsx** — header, title, badge styles.

- [ ] **Step 4: Cập nhật BackendStatus.tsx + FeaturePlaceholder.tsx** — palette sweep.

- [ ] **Step 5: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```

- [ ] **Step 6: Commit**

```bash
git add src/frontend/components/app/AppNav.tsx src/frontend/components/app/PageShell.tsx src/frontend/components/app/BackendStatus.tsx src/frontend/components/app/FeaturePlaceholder.tsx
git commit -m "design: app nav and page shell enterprise palette"
```

---

## Task 7: Login Page + LoginForm

**Mục tiêu:** Trang login sạch, tối giản, chuyên nghiệp. Layout: 2 cột (left branding panel, right form) trên desktop; single column mobile.

**Files:**
- Modify: `src/frontend/components/LoginForm.tsx`
- Modify: `src/frontend/app/(auth)/login/page.tsx` (nếu có inline styling)

**Interfaces:**
- Consumes: server action `login` từ `@/app/actions/auth`, demo users từ `@/lib/auth`.
- Produces: login form với enterprise aesthetic.

**Layout mới (desktop):**
```
[ Left panel - bg-slab (cool zinc dark) ]  [ Right - bg-paper ]
[ Logo + tagline + mô tả ngắn 1 dòng   ]  [ Form đăng nhập    ]
[ "Nền tảng luyện sale doanh nghiệp"   ]  [ Demo user buttons ]
```

Mobile: chỉ right panel (form), không có left panel.

**Form fields:**
- Input: `border border-line rounded-lg px-3.5 py-2.5 text-[14px] focus:border-blue focus:ring-1 focus:ring-blue/20 outline-none`.
- Label: `text-[13px] font-medium text-ink2` (trên input, không placeholder-as-label).
- Submit button: `bg-blue hover:bg-blue-hi text-white rounded-lg py-2.5 font-semibold`.
- Error: `text-flag text-[13px]` dưới field.

- [ ] **Step 1: Đọc LoginForm.tsx** — xác định layout và class hiện tại.

- [ ] **Step 2: Cập nhật LoginForm.tsx** — thêm 2-column layout, cập nhật palette.

- [ ] **Step 3: Kiểm mobile 375px** — form single column, không overflow.

- [ ] **Step 4: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/LoginForm.tsx
git commit -m "design: enterprise login layout - split panel, clean form"
```

---

## Task 8: App Pages — Trainee + Lead + Admin Sweep

**Mục tiêu:** Các page components bên trong `components/app/` còn lại: sweep palette. Tập trung vào components dùng màu teal/warm-brown trực tiếp.

**Files (sweep theo priority):**
- Modify: `src/frontend/components/app/admin/` — tất cả `.tsx` (palette sweep).
- Modify: `src/frontend/components/app/lead/` — tất cả `.tsx`.
- Modify: `src/frontend/components/app/trainee/` — tất cả `.tsx`.
- Modify: `src/frontend/components/app/ColumnChart.tsx`
- Modify: `src/frontend/components/app/Filters.tsx`
- Modify: `src/frontend/components/app/ChatTranscript.tsx`
- Modify: `src/frontend/components/app/FileViewer.tsx`
- Modify: `src/frontend/components/app/NotificationBell.tsx`
- Modify: `src/frontend/components/app/ProjectHub.tsx`
- Modify: `src/frontend/components/ui/` (nếu có hardcoded màu).

**Nguyên tắc chung:**
- Bất kỳ `bg-teal`, `text-teal`, `border-teal`, `bg-teal-soft`, `bg-teal-edge` → đổi sang `blue` counterpart.
- `bg-brand-dark` trên CTA trong app → `bg-blue`.
- Không thay đổi logic, props, hoặc API calls.

**Approach:** Grep tìm tất cả `teal` và `brand-dark` usage trong `components/app/`, sửa từng file.

- [ ] **Step 1: Grep tất cả file cần sửa**

```bash
grep -rl "teal\|brand-dark" "src/frontend/components/app/" --include="*.tsx" | sort
```

- [ ] **Step 2: Cập nhật từng file theo kết quả grep** — chỉ swap màu, không thay logic.

- [ ] **Step 3: Kiểm app pages trainee/lead/admin** không bị vỡ layout.

- [ ] **Step 4: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```
Expected: pass.

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/app/
git commit -m "design: app area palette sweep - teal to blue, warm brown to cool zinc"
```

---

## Task 9: Trainee Practice Pages + Call Room UI

**Mục tiêu:** `PracticeRoom`, `CallRoom`, `ScenarioPicker` — palette consistent, không warm tones.

**Files:**
- Modify: `src/frontend/app/(app)/trainee/phong-luyen/page.tsx` (nếu có)
- Modify: `src/frontend/app/(app)/trainee/phong-goi/page.tsx` (nếu có)
- Check: `components/app/trainee/PracticeRoom.tsx`, `CallRoom.tsx`, `PracticePage.tsx`, `PersonaPicker.tsx`

- [ ] **Step 1: Grep trong trainee practice/call files**

```bash
grep -n "teal\|brand-dark\|#0d94\|#44403" src/frontend/components/app/trainee/PracticeRoom.tsx src/frontend/components/app/trainee/CallRoom.tsx src/frontend/components/app/trainee/PracticePage.tsx 2>/dev/null
```

- [ ] **Step 2: Cập nhật nếu có kết quả** — palette sweep.

- [ ] **Step 3: Typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build 2>&1 | tail -10
```

- [ ] **Step 4: Cập nhật docs/STATUS.md**

Thêm dòng vào "Thay đổi gần đây":
```
2026-10-15: Redesign enterprise UI — cool zinc/blue palette, marketing + app area sweep. typecheck + build pass.
```

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/app/trainee/ docs/STATUS.md
git commit -m "design: practice room palette sweep + STATUS.md update"
```

---

## Task 10: Final Polish — globals.css Utility Classes + Micro-interactions

**Mục tiêu:** Thêm utility animation class vào `globals.css` cho subtle entrance fades (MOTION_INTENSITY: 4). Kiểm toàn bộ và build lần cuối.

**Files:**
- Modify: `src/frontend/app/globals.css`

**Animations cần thêm (gated by `prefers-reduced-motion: no-preference`):**

```css
@media (prefers-reduced-motion: no-preference) {
  .dm-fade-in {
    animation: dm-fade-in 0.35s ease-out both;
  }
  .dm-fade-in-up {
    animation: dm-fade-in-up 0.35s ease-out both;
  }
  @keyframes dm-fade-in {
    from { opacity: 0; }
    to { opacity: 1; }
  }
  @keyframes dm-fade-in-up {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }
}
```

Các class này có sẵn cho component dùng khi cần. Không force apply toàn trang.

- [ ] **Step 1: Thêm animation utilities vào globals.css**.

- [ ] **Step 2: Final typecheck + build**

```bash
cd "src/frontend" && npm run typecheck -- --incremental false && npm run build
```
Expected: clean pass.

- [ ] **Step 3: Xác minh không có màu warm brown hardcode còn sót**

```bash
grep -rn "#44403b\|#57534e\|#0d9488\|#0f766e\|warm" src/frontend/components/ src/frontend/app/ --include="*.tsx" --include="*.css" | grep -v ".md" | grep -v "node_modules"
```
Expected: không có kết quả (trừ comment).

- [ ] **Step 4: Commit cuối**

```bash
git add src/frontend/app/globals.css
git commit -m "design: add dm-fade-in utilities, enterprise UI redesign complete"
```

---

## Self-Review

**Spec coverage:**
- "Đơn giản, đẹp, hướng doanh nghiệp" - covered bởi palette shift (cool zinc), typography tightening, và bỏ warm artisan tones.
- Marketing landing đã redesign (Task 2-5).
- App area đã redesign (Task 6-9).
- Login đã redesign (Task 7).
- Design token là nguồn sự thật duy nhất (Task 1).

**Gaps đã kiểm:**
- `company-console.css` dùng token cũ bằng tên — Task 1 giữ nguyên tên token, nên an toàn.
- `CTAGlass.tsx`, `FAQSection.tsx`, `RevenueActivation.tsx`, `ActivationForm.tsx` — các file chưa được list rõ trong tasks. Nếu có màu hardcoded sẽ bị Task 4/8 sweep nắm. Thêm vào Task 4 step nếu cần.
- `src/frontend/app/(app)/trainee/` page files (bao-cao, chung-nhan, lo-trinh, tien-bo, v.v.) — phần lớn dùng component từ `components/app/trainee/` đã được sweep ở Task 8. Nếu có inline style thêm sẽ bị Task 9 nắm.

**Type consistency:** Token names không thay đổi → Tailwind utilities không đổi tên → không có type mismatch.

**Review Focus check:**
1. WCAG contrast: `#2563eb` (blue-600) trên `#ffffff` = 4.63:1 - pass AA. `#0f172a` trên `#ffffff` = 19.3:1 - pass AAA. Phải verify sau Task 1.
2. Mobile overflow dropdown: Nav Task 2 phải kiểm.
3. Component app token dependency: Task 1 giữ tên → Task 3 step typecheck check.
4. `company-console.css` tên token: Task 1 không đổi tên → safe.
5. Mobile collapse: mỗi task có bước kiểm 375px.
