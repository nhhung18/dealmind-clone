# CallRoom Setup & Practice Headers Redesign — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign the voice call setup page (CallRoom) to match the Hyperbound reference image, simplify hardware checks, and add consistent page headers across PracticeRoom and CallRoom views.

**Architecture:** Three coordinated changes to two React client components. Task 1 restructures CallRoom's setup phase grid — merging the scenario card and start-call button into a single Hyperbound-style persona card on the left, moving hardware checks and call controls to the right. Task 2 simplifies the mic/camera hardware check UI to use checkbox-style indicators (green text when active). Task 3 replaces PracticeRoom's emoji banner with a `page-header` matching PageShell, and adds page headers to the voice and chat mode views.

**Tech Stack:** Next.js 15, React 19, TypeScript, Tailwind CSS v4, CSS design tokens (`globals.css`)

**Spec:** User requirements (this session) + reference image `docs/fe-improve-image/image.png`

## Global Constraints

- No new dependencies — use existing component library (`Badge`, `Meter`, `GoalsPopover`, `CustomerFace`, `PageNotifications`).
- Colors via CSS design tokens (`--dm-*` in `globals.css`) — no hard-coded hex in components.
- Before any file edit: `git fetch` + compare HEAD with remote; stop if remote has new commits.
- After all edits: update `docs/STATUS.md` (max 10 recent entries).
- No `git commit` or `git push` — suggest commands for user.
- Typecheck: `cd src/frontend && npm run typecheck -- --incremental false` must pass with 0 errors.

## Review Focus

1. **Mic permission denied on first visit** — the hardware check must still show the "Bật micro để kiểm tra" button and the denied/unsupported error states, not just the checkbox. Verify all `mic.state` branches remain in Task 2.
2. **Camera checkbox visibility without camera stream** — the camera checkbox must show the green dot only when `camStream` is truthy, not just when `enableCamera` is checked. Verify `camStream` condition in Task 2.
3. **Push-to-talk button state during live phase** — rearranging setup must not accidentally break refs or callbacks used by the live phase (`begin()`, `hangUp()`, `startYourTurn()`). Verify these functions are not touched in Task 1.
4. **PageNotifications import path** — `PageNotifications` is exported from `"../NotificationBell"` (relative to trainee/), must use correct relative path since both CallRoom and PracticeRoom are in the same directory.
5. **Mobile responsiveness** — the 2-column grid uses `lg:grid-cols-[...]` breakpoint. After swapping columns, the stacking order on mobile must show the persona card (with start button) first, hardware check second. Verify source order matches.

---

### Task 1: Rearrange CallRoom setup phase — merge scenario + start call into left, move hardware + controls to right

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:837-1143` (setup phase JSX)

**Interfaces:**
- Consumes: existing `callScenario`, `activePersona`, `face`, `DIFFICULTY`, `begin()`, `showPicker`, `setShowPicker()`, `GoalsPopover`, `cameraControls`, `Meter`, `Bars`, `mic`, `READY_CHECKS`
- Produces: same visual component, new layout — no interface changes for other files

- [ ] **Step 1: Restructure the 2-column grid source order**

In `CallRoom.tsx`, within the `{phase === "setup" && (...)}` block (lines 838–1143), restructure the grid:

**Left column** — merge "Kịch bản cuộc gọi" card + "Bắt đầu cuộc gọi" button into one section:

```
<section className="card overflow-hidden">
  {/* Scenario picker (existing, no change to picker/collapsed logic) */}
  ...
  {/* Persona summary — Hyperbound style */}
  <div className="flex flex-col items-center gap-3 border-t border-line-soft bg-mist/30 px-5 py-8">
    {avatar or initial circle}
    <p>{persona name} <Badge>[AI]</Badge></p>
    <p className="text-muted">{role / project}</p>
    <div className="flex gap-2">{difficulty badge} {project badge}</div>
  </div>
  {/* Start call button — moved here from right column */}
  <div className="border-t border-line-soft p-4.5">
    <button onClick={begin}>Bắt đầu cuộc gọi</button>
    {startBlockedReason && <p>...</p>}
  </div>
</section>
<div className="flex justify-center"><GoalsPopover ... /></div>
```

**Right column** — move hardware check + call controls:

```
<div className="flex flex-col gap-4">
  {/* Kiểm tra phần cứng (simplified — see Task 2) */}
  {/* Cách điều khiển khi gọi */}
</div>
```

Key layout: left column has the persona card with integrated start button. Right column has hardware check + keyboard shortcuts. GoalsPopover sits below the left column.

- [ ] **Step 2: Move persona display into the scenario card**

Inside the left-column card, after the picker/collapsed section and before the start button, add the persona display area. Use the `TextCustomerFace` pattern or a simple initial-letter circle for the avatar:

```tsx
<div className="flex flex-col items-center gap-3 border-t border-line-soft bg-mist/30 px-5 py-8 sm:py-10 text-center">
  <div className="grid h-20 w-20 place-items-center rounded-full border-2 border-blue-edge bg-blue-soft text-[28px] font-bold text-blue">
    {activePersona?.name?.charAt(0) ?? "?"}
  </div>
  <div>
    <p className="font-display text-[17px] font-bold text-ink">
      {callScenario.customer} <span className="ml-1 inline-flex items-center rounded bg-blue px-1.5 py-0.5 font-mono text-[9px] font-bold text-white">AI</span>
    </p>
    <p className="mt-0.5 font-mono text-[11.5px] text-muted">{callScenario.project}</p>
  </div>
  <div className="flex flex-wrap justify-center gap-2">
    {scenarioBadges}
    <Badge tone="warn">{callScenario.difficulty}</Badge>
  </div>
</div>
```

- [ ] **Step 3: Move the "Bắt đầu cuộc gọi" button into the same card**

Take the existing button section (currently its own `<section className="card p-4.5">` in right column, lines 1108–1136) and place it as a `<div className="border-t border-line-soft p-4.5">` inside the left-column card, after the persona display. Remove the standalone card wrapper. Keep the `startBlockedReason` message.

- [ ] **Step 4: Move hardware check and call controls sections to right column**

Move the `<section className="card overflow-hidden">` for "Kiểm tra phần cứng" (lines 937–1049) and `<section className="card overflow-hidden">` for "Cách điều khiển khi gọi" (lines 1051–1073) into the right column `<div>`, replacing the old start-call button position. Wrap them in `<div className="flex flex-col gap-4">`.

- [ ] **Step 5: Verify typecheck passes**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: 0 errors

---

### Task 2: Simplify hardware check UI — checkbox style for mic + camera

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:937-1049` (hardware check section, now in right column after Task 1)

**Interfaces:**
- Consumes: `mic` (from `useMic`), `enableCamera`, `camStream`, `cameraError`, `Meter`
- Produces: simplified hardware check UI — no interface changes

- [ ] **Step 1: Replace mic "ok" state UI**

When `mic.state === "ok"`, replace the current block (lines 949–969: green dot + "Đang hoạt động" + percentage + `<Meter>` + `<Bars>` + low-level warning) with:

```tsx
<>
  <label className="flex cursor-pointer items-center gap-2 text-[13px] font-semibold">
    <input type="checkbox" checked readOnly className="h-4 w-4 accent-ok" />
    <span className="text-ok">Micro đang hoạt động</span>
  </label>
  <Meter value={Math.min(100, Math.round(mic.level * 165))}
    tone={mic.level > 0.06 ? "good" : "warn"} />
  {mic.level <= 0.02 && (
    <p className="mt-2 text-[12px] leading-[1.5] text-muted">
      Chưa nhận được tiếng. Kiểm tra thiết bị thu đúng chưa.
    </p>
  )}
</>
```

Changes: remove percentage `{Math.round(mic.level * 100)}%`, remove `<Bars>` oscillating display (the `<div className="mt-3 rounded-lg border border-line bg-mist px-3 py-2"><Bars .../></div>` block), add checkbox with green text (`text-ok`) when active.

Keep the `mic.state === "denied"`, `"unsupported"`, and default `"Bật micro để kiểm tra"` states unchanged — only the `"ok"` state changes.

- [ ] **Step 2: Simplify camera section to match mic checkbox style**

Replace the camera section (lines 1000–1020) with a unified checkbox pattern. When camera is enabled and `camStream` is truthy, show green text:

```tsx
<div>
  <p className="mb-2 font-mono text-[10px] font-bold tracking-[0.1em] uppercase text-muted">Camera (tuỳ chọn)</p>
  <label className="flex cursor-pointer items-center gap-2 text-[13px] font-semibold">
    <input type="checkbox" checked={enableCamera} disabled={working || ending || snap.mode === "you"}
      onChange={(e) => {
        setEnableCamera(e.target.checked);
        try { window.localStorage.setItem("dealmind.call.camera", e.target.checked ? "1" : "0"); } catch {}
      }} className="h-4 w-4 accent-ok" />
    <span className={enableCamera && camStream ? "text-ok" : "text-ink"}>
      {enableCamera && camStream ? "Camera đang hoạt động" : "Bật camera"}
    </span>
  </label>
  <p className="mt-1 text-[11.5px] leading-[1.5] text-muted">Video từng lượt nói được phân tích khuôn mặt, chưa dùng để chấm điểm.</p>
  {enableCamera && sttReady && sttStatus.health && !sttStatus.health.vision?.enabled &&
    <p role="status" className="mt-2 text-[11.5px] text-flag">...</p>}
  {enableCamera && cameraError && <p role="status" className="mt-2 text-[12px] text-flag">{cameraError}</p>}
  {enableCamera && camStream && <video ref={selfVideoRef} ... />}
  {enableCamera && !camStream && !cameraError && <p role="status" className="mt-2 text-[12px] text-muted">Đang mở camera…</p>}
</div>
```

Key changes: remove the separate dot indicator (`<span className="h-2 w-2 rounded-full ..."`), use text color to indicate status (`text-ok` when working), keep video preview.

- [ ] **Step 3: Verify typecheck passes**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: 0 errors

---

### Task 3: Add page headers for PracticeRoom (setup/chat) and CallRoom (voice)

**Files:**
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx:360-414` (return block, banner)
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:799-835` (add header before content)

**Interfaces:**
- Consumes: `PageNotifications` from `"../NotificationBell"`, `.page-header` CSS class from `globals.css`
- Produces: consistent page headers across all practice views

- [ ] **Step 1: Replace PracticeRoom emoji banner with page-header**

In `PracticeRoom.tsx`, add import at top:
```tsx
import { PageNotifications } from "../NotificationBell";
```

Replace the return block structure. Currently (lines 360–414):
```tsx
return (
  <div className="mx-auto w-full max-w-[1400px] px-5 py-6 sm:px-7">
    {loadError && ...}
    {showModePicker && ...}
    {/* BANNER CHÀO */}
    {showSetup && (
      <div className="card mb-4 flex items-start gap-3 px-4.5 py-3.5">
        <span className="mt-0.5 text-xl" aria-hidden="true">👋</span>
        ...
      </div>
    )}
    ...
```

Replace with:
```tsx
return (
  <>
    {showSetup && (
      <header className="page-header px-5 py-6 sm:px-8">
        <div className="mx-auto w-full max-w-[1400px] flex items-start justify-between gap-4">
          <div>
            <h1 className="font-display text-[clamp(22px,2.5vw,26px)] font-bold text-ink">
              Phòng luyện tập
            </h1>
            <p className="mt-1 max-w-[68ch] text-[14.5px] leading-[1.6] text-muted">
              Thiết lập dự án và chân dung khách hàng, sau đó chọn chế độ để bắt đầu phiên.
            </p>
          </div>
          <PageNotifications />
        </div>
      </header>
    )}
    {!showSetup && (
      <header className="page-header px-5 py-6 sm:px-8">
        <div className="mx-auto w-full max-w-[1400px] flex items-start justify-between gap-4">
          <div>
            <h1 className="font-display text-[clamp(22px,2.5vw,26px)] font-bold text-ink">
              Phòng nhắn tin
            </h1>
            <p className="mt-1 max-w-[68ch] text-[14.5px] leading-[1.6] text-muted">
              Luyện hội thoại tương tác cùng khách hàng AI.
            </p>
          </div>
          <PageNotifications />
        </div>
      </header>
    )}
    <div className="mx-auto w-full max-w-[1400px] px-5 py-6 sm:px-7">
      {loadError && ...}
      {showModePicker && ...}
      {/* Remove emoji banner entirely */}
      ...rest of content unchanged...
    </div>
  </>
);
```

Remove the old emoji banner `<div className="card mb-4 flex items-start gap-3 ...">` entirely.

Also remove the info banner in the chat view (lines 547–562, the dashed border banner with "Luyện hội thoại tương tác cùng AI") since the page header now serves this purpose.

- [ ] **Step 2: Add page-header to CallRoom**

In `CallRoom.tsx`, add import at top:
```tsx
import { PageNotifications } from "../NotificationBell";
```

Wrap the return block. Currently (line 799):
```tsx
return (
  <div className="mx-auto w-full max-w-[1400px] px-5 py-6 sm:px-7">
    {error && ...}
    {/* Banner giới thiệu */}
    <p className="mb-4 flex ...">...</p>
    ...
```

Replace with:
```tsx
return (
  <>
    <header className="page-header px-5 py-6 sm:px-8">
      <div className="mx-auto w-full max-w-[1400px] flex items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-[clamp(22px,2.5vw,26px)] font-bold text-ink">
            Phòng gọi thoại
          </h1>
          <p className="mt-1 max-w-[68ch] text-[14.5px] leading-[1.6] text-muted">
            Luyện gọi cùng khách AI — giữ để nói, thả ra để nhận dạng tiếng Việt và nhận lời khách.
          </p>
        </div>
        <PageNotifications />
      </div>
    </header>
    <div className="mx-auto w-full max-w-[1400px] px-5 py-6 sm:px-7">
      {error && ...}
      ...rest of content...
    </div>
  </>
);
```

Remove the info banner (lines 818–834, the dashed border `<p>` with "Luyện gọi cùng khách AI") since the page header description now covers this.

- [ ] **Step 3: Verify typecheck passes**

Run: `cd src/frontend && npm run typecheck -- --incremental false`
Expected: 0 errors

- [ ] **Step 4: Update `docs/STATUS.md`**

Add entry under "Thay đổi gần đây":
```
| 2026-10-13 | Redesign CallRoom setup (merge scenario + start button, move hardware right, checkbox mic/camera), add page headers for PracticeRoom setup/chat + CallRoom voice. Typecheck passed. |
```

Remove oldest entry if exceeding 10 rows.

---

## Execution Order

Task 3 (headers) → Task 1 (rearrange grid) → Task 2 (simplify hardware check) → final typecheck.

Task 3 first because wrapping the return in `<>...</>` changes the component root — easier to do before rearranging internals. Tasks 1 and 2 both modify CallRoom setup phase but touch different sections (grid layout vs. hardware check content), so they can conceptually be done in either order, but Task 1 should go first since Task 2 modifies code that Task 1 moves.

## Verification

After all tasks:
- `cd src/frontend && npm run typecheck -- --incremental false` → 0 errors
- Manual: `./dev.sh` → trainee login
  - `/trainee/phong-luyen` → setup view has PageShell-style header "Phòng luyện tập", no emoji banner
  - Select chat → chat view has header "Phòng nhắn tin", no info banner
  - Select voice → CallRoom has header "Phòng gọi thoại", no info banner
  - CallRoom setup: left column = persona card (avatar + name + [AI] + badges + start button), right column = hardware check (checkbox mic/camera) + call controls
  - Mic working → checkbox checked + green "Micro đang hoạt động" text + green meter bar, no oscillating bars, no percentage
  - Camera on + stream → checkbox checked + green "Camera đang hoạt động" text
  - Start call button works, push-to-talk works, hang up works
