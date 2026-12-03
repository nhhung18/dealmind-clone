# CallRoom Setup UI Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Simplify and restyle the CallRoom voice-practice **setup** screen — remove scenario/STT/consent panels, center the start action, group hardware checks and the controls guide into the right column, enlarge fonts to match chat mode, and add a chat-mode-style page header.

**Architecture:** Pure front-end refactor of one component, `src/frontend/components/app/trainee/CallRoom.tsx`. Project/persona/training already arrive as props (chosen in "Thiết lập" → `PracticeRoom.goToVoice` → `PracticePage`), so the in-room scenario picker is redundant and is deleted. Recording/image consent become implicit defaults (`true`). The Kaggle STT service, previously started by a manual button in a dedicated panel, is auto-started by an effect and surfaced as a compact status + loading spinner under the start button.

**Tech Stack:** Next.js (App Router) client component, React hooks, Tailwind CSS v4 utility classes with DealMind design tokens (`text-ink`, `bg-mist`, `page-header`, …), lucide-react icons.

**Spec:** The user's 6-point request of 2026-10-14 (reproduced in **Requirements** below), as refined by the clarifying answers in **Decisions**. No separate spec doc exists; this plan is the spec of record.

## Requirements (verbatim intent)

1. Delete "Kịch bản cuộc gọi" (set up in "Thiết lập"), "Dịch vụ nhận diện giọng nói", and "Ghi âm và xem lại phiên luyện" (recording always saves & replays).
2. Move "Bắt đầu cuộc gọi" to the center.
3. Combine "Kiểm tra micro" + "Bật camera" into one div labelled "Kiểm tra phần cứng", moved to the right column.
4. Move "Cách điều khiển khi gọi" to the right column.
5. Increase font size.
6. Add a header like chat mode.

## Decisions (from clarifying answers, 2026-10-14)

- **STT gating:** Keep the `sttReady` guard in `begin()`. Auto-start the STT service in the background (no manual panel); show a compact status line **plus a loading animation** under the centered start button while launching/not ready. Keep a minimal "retry" affordance if auto-start errors.
- **Consent:** Default `audioConsent = true` and `imageConsent = true`; remove **all** consent UI (both the "Ghi âm…" and "Thông báo sử dụng hình ảnh" blocks).
- **Layout:** Keep the existing **2-column** grid (`lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]`). "Center column" means the start button is **centered within its block**, not a new third column. Right column = hardware check + controls guide; left column = centered start block + "Mục tiêu phiên này".
- **Fonts:** Match chat mode — `max-w-[1600px]` container and a `text-[16px]` body baseline (as `PracticeRoom` uses).

## Global Constraints

- Edit only `src/frontend/components/app/trainee/CallRoom.tsx` for component logic; `PracticePage.tsx` already passes `userName` (no change needed there — verify the prop reaches CallRoom).
- **No new colours** — use existing CSS variables / design tokens in `src/frontend/app/globals.css`. No new dependencies.
- **No git commits/pushes by the agent.** Each "commit" step below only *suggests* the command for the user to run.
- **STATUS.md:** After the code changes land, update `docs/STATUS.md` (fix the relevant feature state + add one dated line to "Thay đổi gần đây", keep ≤10 lines) — see Task 3, final step.
- **No frontend test runner exists** (no vitest/jest/playwright in `src/frontend/package.json`). Verification for every task = `npm run typecheck -- --incremental false`, `npm run build`, `npm run lint`, plus the manual visual checklist in each task. There are no component unit tests to write; do not invent a harness.
- Preserve all existing call-time behaviour (`begin`, `startYourTurn`, push-to-talk, vision upload, TTS) — this is a setup-screen restyle only. The `phase === "live"` and `phase === "ended"` blocks change only via the shared outer container width and the new header.

## Review Focus

Inputs the requirements imply but no step's happy path exercises — each gets a manual check in the owning task:

- **No project/persona available** (user lands on voice mode directly, nothing chosen in Thiết lập, catalog empty): the deleted picker means there is no in-room way to fix it — the centered start block must show a message linking back to Thiết lập instead of a permanently-blocked button. (Task 3)
- **STT auto-start fails or never becomes ready:** the loading spinner must not spin forever with no recourse — show the error and a "Thử lại kết nối" button (replacing the removed Kaggle button). (Task 2)
- **`prefers-reduced-motion`:** the loading spinner must use `motion-safe:animate-spin` so it is static for users who opt out (matches `NotificationBell.tsx:199`). (Task 2)
- **Mic/camera error states** (denied / unsupported / cameraError): still render inside the new "Kiểm tra phần cứng" div, not lost in the merge. (Task 3)
- **Narrow / phone width:** 2 columns stack cleanly, 16px text and `max-w-[1600px]` cause no horizontal page scroll, 16px side gutter preserved. (Task 3)

---

## File Structure

- **Modify:** `src/frontend/components/app/trainee/CallRoom.tsx` — the only component file touched.
  - Props/signature (Task 1), header + container width (Task 1), consent/STT state & effects (Task 2), setup-phase JSX rewrite + fonts (Task 3).
- **Modify:** `docs/STATUS.md` — status line (Task 3).
- **Reference, do not edit:** `PracticeRoom.tsx` (header pattern, lines 394–408; `text-[16px]` baseline), `PracticePage.tsx` (already passes `userName`), `NotificationBell.tsx:199` (spinner pattern), `src/frontend/app/globals.css` (tokens, `page-header`).

---

## Task 1: Page header, `userName` prop, and container width

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx` — props (CallRoom.tsx:157-163), imports (CallRoom.tsx:5-9), return wrapper (CallRoom.tsx:850-851).

**Interfaces:**
- Consumes: `userName?: string` from `PracticePage` (already passed at `PracticePage.tsx:59`).
- Produces: the component now renders a fragment whose first child is a `page-header`; the main content div uses `max-w-[1600px]`. Tasks 2–3 render inside that same `max-w-[1600px]` container.

- [ ] **Step 1: Add `userName` to the prop type and destructure.** In the `CallRoom({ … })` signature (CallRoom.tsx:157-163) add `userName?: string` to the type and `userName` to the destructure, mirroring `PracticeRoom.tsx:90,97`.

- [ ] **Step 2: Import `PageNotifications`.** Add `import { PageNotifications } from "../NotificationBell";` alongside the other imports (near CallRoom.tsx:5-9), matching `PracticeRoom.tsx:9`.

- [ ] **Step 3: Wrap the return in a fragment and prepend the header.** Change the top of the returned JSX (currently a single `<div className="mx-auto w-full max-w-[1400px] px-5 py-6 sm:px-7">` at CallRoom.tsx:850-851) to a `<>` fragment whose first child is:

```jsx
<header className="page-header px-5 py-6 sm:px-8">
  <div className="mx-auto w-full max-w-[1600px] flex items-start justify-between gap-4">
    <div>
      <h1 className="font-display text-[clamp(24px,2.7vw,28px)] font-bold text-ink">Phòng gọi thoại</h1>
      <p className="mt-1 max-w-[85ch] text-[16px] leading-[1.6] text-muted">Luyện gọi điện cùng khách hàng AI.</p>
    </div>
    <PageNotifications />
  </div>
</header>
```

Then the existing content div, with its width changed to `max-w-[1600px]`: `<div className="mx-auto w-full max-w-[1600px] px-5 py-6 sm:px-7">`. Close the fragment at the matching end (the final `</div>` of the old root becomes `</div></>`).

- [ ] **Step 4: Verify it compiles and renders.**
  - Run: `cd src/frontend && npm run typecheck -- --incremental false` → Expected: no errors.
  - Run: `npm run build` → Expected: build succeeds.
  - Manual: header shows "Phòng gọi thoại" + subtitle + the notifications bell on the top-right, in all three phases; no layout regression in `live`/`ended`.

- [ ] **Step 5: Suggest commit** (do not run it): propose to the user:
  `git add src/frontend/components/app/trainee/CallRoom.tsx && git commit -m "feat(call): add chat-mode header and widen CallRoom container"`

---

## Task 2: Default consent + background STT auto-start with loading state

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx` — consent state (CallRoom.tsx:178-179), `startBlockedReason` (CallRoom.tsx:796-801), add one effect near the existing STT polling effect (CallRoom.tsx:460-477), add `Loader2` import (CallRoom.tsx:7).

**Interfaces:**
- Consumes: existing `canStartVoice` (CallRoom.tsx:207-208), `startVoice` (CallRoom.tsx:479-495), `voiceLaunching`/`sttReady`/`sttStatus`/`error` (CallRoom.tsx:202-208).
- Produces: `audioConsent`/`imageConsent` are always `true`; an auto-start effect; these are consumed by the start block JSX built in Task 3. No new exported names.

- [ ] **Step 1: Default both consents to `true` and drop their setters' UI role.** Change `useState(false)` → `useState(true)` for `audioConsent` (CallRoom.tsx:179) and `imageConsent` (CallRoom.tsx:178). Keep the state variables (still read by `begin()` at CallRoom.tsx:724 and sent to `start`); the `setAudioConsent`/`setImageConsent` callbacks become unused once Task 3 removes the checkboxes — leave the setters defined only if still referenced, otherwise remove to satisfy lint.

- [ ] **Step 2: Remove the consent branch from `startBlockedReason`.** In CallRoom.tsx:796-801 delete the `!audioConsent ? …` leading branch so the first reason becomes `!projectId ? "Chọn dự án trước khi gọi." : …`. (Audio consent is now always true; `begin()`'s own `if (!audioConsent)` guard at CallRoom.tsx:709 becomes dead but harmless — leave it or remove it, implementer's call.)

- [ ] **Step 3: Import the spinner icon.** Add `Loader2` to the lucide import at CallRoom.tsx:7: `import { Loader2, Mic, MicOff, PhoneOff } from "lucide-react";`.

- [ ] **Step 4: Add the STT auto-start effect.** After the STT status-polling effect (CallRoom.tsx:460-477) add:

```jsx
// Tự khởi động dịch vụ STT khi đủ điều kiện (thay cho nút "Khởi động Kaggle" đã gỡ).
// voiceStartRef trong startVoice đảm bảo không gọi trùng.
useEffect(() => {
  if (canStartVoice) void startVoice();
  // eslint-disable-next-line react-hooks/exhaustive-deps
}, [canStartVoice]);
```

The `eslint-disable` line is required because `startVoice` is a plain (non-memoised) function; the `voiceStartRef` guard inside it makes re-invocation idempotent. Do not list `startVoice` in deps (it would re-fire every render).

- [ ] **Step 5: Verify.**
  - Run: `cd src/frontend && npm run typecheck -- --incremental false` → Expected: no errors.
  - Run: `npm run lint` → Expected: no new errors/warnings (confirm the disable comment silences exhaustive-deps).
  - Run: `npm run build` → Expected: build succeeds.
  - Manual (Review Focus — STT failure & reduced-motion): the status + spinner JSX is added in Task 3; after Task 3, confirm (a) the spinner is `motion-safe:animate-spin`, and (b) a failed auto-start surfaces `error` and a "Thử lại kết nối" button that calls `startVoice`.

- [ ] **Step 6: Suggest commit** (do not run): `git add src/frontend/components/app/trainee/CallRoom.tsx && git commit -m "feat(call): default consent and auto-start STT service"`

---

## Task 3: Rewrite the setup phase — delete panels, regroup columns, center start, 16px fonts

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx` — the entire `phase === "setup"` block (CallRoom.tsx:895-1185) and the `cameraPanel` helper (CallRoom.tsx:804-824).
- Modify: `docs/STATUS.md`.

**Interfaces:**
- Consumes: Task 1's `max-w-[1600px]` container + fragment; Task 2's defaulted consents, `canStartVoice`/`startVoice`/`Loader2`, auto-start effect.
- Produces: the final setup screen. No new exported names.

**Target structure** (replaces CallRoom.tsx:895-1185; keep the outer `{phase === "setup" && ( … )}` and the grid wrapper `<div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:items-start">`):

- **LEFT column** `<div className="flex flex-col gap-4">`:
  1. **Start-call card** — `<section className="card p-6 flex flex-col items-center text-center">`:
     - The existing "Bắt đầu cuộc gọi" `<button>` (moved from CallRoom.tsx:1143-1163), kept full-width (`w-full`) but inside the centered card so its helper text centers. Keep its `onClick={() => void begin()}`, `disabled`, icon, and label logic.
     - **STT status + loading animation** under the button, shown while `!sttReady`: `<Loader2 className="h-4 w-4 motion-safe:animate-spin" aria-hidden="true" />` next to text `voiceLaunching ? "Đang khởi động dịch vụ nhận diện giọng nói…" : sttReady ? … : (sttStatus?.label ?? "Đang kết nối dịch vụ nhận diện giọng nói…")`. When ready, show a small green-dot "sẵn sàng" line (reuse the dot pattern from old CallRoom.tsx:1095).
     - **STT retry** (Review Focus): when `!sttReady && !voiceLaunching && error`, render a "Thử lại kết nối" button → `onClick={() => void startVoice()}` (reuses the removed Kaggle button's handler).
     - The existing `startBlockedReason` note (CallRoom.tsx:1164-1168) and the "Giữ phím cách…" hint (CallRoom.tsx:1169-1174).
     - **No-scenario fallback** (Review Focus): when `!projectId || !activePersona`, render a line + `<Link href="/trainee/phong-luyen?mode=setup">` reading "Chọn dự án và chân dung ở Thiết lập trước khi gọi." instead of relying on the blocked button. (`Link` is already imported, CallRoom.tsx:5.)
  2. **"Mục tiêu phiên này" card** — moved verbatim from CallRoom.tsx:1177-1182 (renders `{sessionGoals}`).

- **RIGHT column** `<div className="flex flex-col gap-4">`:
  1. **"Kiểm tra phần cứng" card** `<section className="card overflow-hidden">` with header `<h2>Kiểm tra phần cứng</h2>`, containing, in order:
     - The mic-test body (all four `mic.state` branches from CallRoom.tsx:984-1030) — preserve `ok`/`denied`/`unsupported`/default exactly.
     - The `READY_CHECKS` list (CallRoom.tsx:1032-1057) — keep; the start-note count at CallRoom.tsx:1171-1173 still references it.
     - The camera toggle from `cameraPanel` (see Step 2) — the "Bật camera" checkbox + preview.
  2. **"Cách điều khiển khi gọi" card** — moved verbatim from CallRoom.tsx:1062-1084.

- **DELETE** entirely: "Kịch bản cuộc gọi" section (CallRoom.tsx:899-974), "Dịch vụ nhận diện giọng nói" section (CallRoom.tsx:1089-1117), and the "Ghi âm…/Thông báo sử dụng hình ảnh/Start button container" section (CallRoom.tsx:1119-1175) — the start button is relocated (not deleted); the two consent blocks are deleted.

- [ ] **Step 1: Simplify `cameraPanel`.** In CallRoom.tsx:804-824, since `imageConsent` is now always `true`, remove the `!imageConsent` disabled condition and the two `!imageConsent` helper paragraphs (CallRoom.tsx:815). Keep: the checkbox + localStorage persistence, the explanatory `<p>`, the vision-not-enabled warning (CallRoom.tsx:816-817), `cameraError`, and the preview `<video>`. The `preview` param still gates the live-phase usage at CallRoom.tsx:1303, so keep the signature `cameraPanel(preview: boolean)`.

- [ ] **Step 2: Rewrite the `phase === "setup"` block** per the Target structure above — delete the three panels, build the two-column arrangement, relocate the start button into the centered left card, add STT status/spinner/retry and the no-scenario fallback. Reference moved blocks by their original line ranges; do not alter their internal logic.

- [ ] **Step 3: Font pass to match chat mode (16px).** Within the setup block and the mic/camera/controls cards, raise the body/label sizes to a `text-[16px]` baseline and headings proportionally (mirror `PracticeRoom`: section `<h2>` ~`text-[16px] font-bold`, body/`<p>`/labels `text-[16px]`, secondary notes `text-[13px]`+). Do not touch `font-mono` metric readouts' `tabular-nums` sizing in the live/ended phases. Keep all colours as tokens.

- [ ] **Step 4: Verify compile/build/lint.**
  - Run: `cd src/frontend && npm run typecheck -- --incremental false` → Expected: no errors (watch for now-unused vars: `sessionDate` setter, `setReady` usage, removed consent setters, `sttNeedsKaggle`, `voiceLaunching` if unused — remove or keep as used).
  - Run: `npm run lint` → Expected: no new errors.
  - Run: `npm run build` → Expected: build succeeds.

- [ ] **Step 5: Manual verification checklist** (Review Focus):
  - Start button is centered in the left card; "Kiểm tra phần cứng" (mic + READY_CHECKS + camera) and "Cách điều khiển khi gọi" are in the right column; "Mục tiêu phiên này" under the start card.
  - No "Kịch bản cuộc gọi", "Dịch vụ nhận diện giọng nói", or consent blocks remain; no consent checkboxes.
  - STT: while connecting, spinner spins (and is static under `prefers-reduced-motion`); on failure, error + "Thử lại kết nối" appears; when ready, the start button enables.
  - Empty catalog / no persona: the "Thiết lập" fallback link shows instead of a dead blocked button.
  - Mic denied/unsupported and camera error states still render inside "Kiểm tra phần cứng".
  - Phone width (~375px): columns stack, text is 16px and readable, no horizontal page scroll.
  - `live` and `ended` phases unchanged apart from width/header.

- [ ] **Step 6: Update `docs/STATUS.md`.** Fix the relevant feature line if its state changed and add one line to "Thay đổi gần đây": date `2026-10-14`, what changed (CallRoom setup redesign: removed scenario/STT/consent panels, hardware-check + controls grouped right, centered start, 16px fonts, chat-mode header), and the checks run (typecheck + build + lint). Keep ≤10 lines (drop the oldest if needed).

- [ ] **Step 7: Suggest commit** (do not run): `git add src/frontend/components/app/trainee/CallRoom.tsx docs/STATUS.md && git commit -m "feat(call): redesign CallRoom setup — grouped hardware check, centered start, larger fonts"`

---

## Self-Review

- **Spec coverage:** (1) delete 3 panels → Task 3 Step 2 + `cameraPanel` simplification + Task 2 consent defaults; (2) center start → Task 3 left card; (3) "Kiểm tra phần cứng" div in right column → Task 3 right column #1; (4) controls → right column #2; (5) fonts → Task 3 Step 3 + Task 1 width; (6) header → Task 1. All six covered.
- **Type consistency:** `cameraPanel(preview: boolean)` signature preserved (used in both setup and live). `userName?: string`, `Loader2`, `PageNotifications` names consistent across tasks. `audioConsent`/`imageConsent` remain `boolean` state read by `begin()`.
- **Review Focus:** all five items have an owning task + a manual check (no automated harness exists, so checks are manual by necessity).
- **Proportion:** plan gives anchors (line ranges) and exact tokens/classes rather than full JSX transcripts; longer than the raw request only because it pins the ~290-line setup block's new structure and the behavioural guards the request leaves implicit.
- **Open risk:** removing the in-room scenario picker assumes users always reach voice mode via Thiết lập; the no-scenario fallback link mitigates direct navigation but does not restore in-room selection — acceptable per the Decisions.
