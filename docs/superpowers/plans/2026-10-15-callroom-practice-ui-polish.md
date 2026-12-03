# CallRoom & PracticeRoom UI Polish Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Polish CallRoom setup, ended phases, and PracticeRoom chat flow — mic check as checkbox, consent popup with localStorage persistence, split call buttons, matched ended screens, and fix chat start flow.

**Architecture:** Five independent UI changes in `CallRoom.tsx` and `PracticeRoom.tsx`. Consent uses `localStorage` key `dealmind.call.consent` to persist a single "agreed" flag. Mic check replaces `<Meter>` with a checkbox toggle + mic.start() test. Chat flow moves the "Bắt đầu phiên" confirmation from the modal popup into the `mode=chat` page view.

**Tech Stack:** React 19 (Next.js App Router), CSS design tokens from `globals.css`, `localStorage` for consent persistence.

**Spec:** User request (no formal spec — requirements captured in this plan from user's message).

## Global Constraints

- No new dependencies — use existing design system (`.btn`, `.btn-primary`, `.btn-secondary`, `Badge`, CSS tokens).
- No hard-coded colors — use CSS variables from `globals.css`.
- Update `docs/STATUS.md` after changes.
- Do not commit or push.
- All existing tests (43/49 passing) must remain passing.

## Review Focus

1. **localStorage unavailable** (incognito, storage full): consent reads must wrap in try/catch and fall back to showing the popup. Test: verify setup renders consent popup when `localStorage.getItem` throws.
2. **Mic permission denied after checkbox toggle**: user checks "Bật micro" but browser denies permission. Test: verify mic row shows warning badge when `mic.state === "denied"` after toggle.
3. **Camera consent not yet given + "Gọi video" clicked**: must show error, not silently start. Test: verify error message appears when imageConsent is false and beginVideo fires.
4. **Chat mode=chat without session**: user navigates directly to `?mode=chat` without going through setup. Test: PracticeRoom shows setup when `sessionId` is null regardless of `mode` param.
5. **Consent popup dismissed without agreeing**: user closes the popup → consent stays false → "Bắt đầu cuộc gọi" blocked. Test: verify `startBlockedReason` is set when `audioConsent` is false.

---

### Task 1: Mic Check as Checkbox Toggle

Replace the `<Meter>` audio signal indicator in "Kiểm tra thiết bị" with a checkbox toggle matching the camera section pattern.

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:1224-1235` (mic row in setup)
- Test: `src/frontend/tests/call-room.test.mjs` (update assertions for mic row)

**Interfaces:**
- Consumes: `mic` hook (`.state`, `.start()`, `.reset()`, `.level`), `micTestStatus` state
- Produces: checkbox toggle that calls `mic.start()` on check, `mic.reset()` on uncheck

- [ ] **Step 1: Update mic row in "Kiểm tra thiết bị" section**

Replace lines 1224-1235 (the mic row with `<Meter>`) with a checkbox toggle. Pattern from `cameraPanel`:

```tsx
{/* Mic row */}
<div className="border-b border-line-soft p-4">
  <label className="flex cursor-pointer items-center justify-between">
    <span className="text-[13px] font-medium text-ink">Bật micro</span>
    <input
      type="checkbox"
      checked={mic.state === "ok"}
      disabled={working || mic.state === "denied"}
      onChange={(e) => {
        if (e.target.checked) {
          setMicTestStatus("testing");
          void mic.start();
        } else {
          mic.reset();
          setMicTestStatus(null);
        }
      }}
      className="h-4 w-4 accent-blue"
    />
  </label>
  {mic.state === "ok" && (
    <p className="mt-1.5 text-[12px] text-ok">Micro đã sẵn sàng</p>
  )}
  {mic.state === "denied" && (
    <p className="mt-1.5 text-[12px] text-flag">Trình duyệt đang chặn micro</p>
  )}
</div>
```

- [ ] **Step 2: Remove `Meter` import if no longer used elsewhere**

Check if `Meter` is used anywhere else in CallRoom. If not, remove from import: `import { Badge, Meter } from "../kit"` → `import { Badge } from "../kit"`.

- [ ] **Step 3: Update tests for mic row change**

In `call-room.test.mjs`, find assertions referencing "Tín hiệu âm thanh" or `meter` and update to "Bật micro" and checkbox. Also update mock if `Meter` was in it.

- [ ] **Step 4: Run tests**

Run: `node --experimental-vm-modules --no-warnings tests/call-room.test.mjs`
Expected: 43/49 pass (same as before)

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/app/trainee/CallRoom.tsx src/frontend/tests/call-room.test.mjs
git commit -m "refactor(callroom): replace mic meter with checkbox toggle"
```

---

### Task 2: Consent Popup with localStorage Persistence

Move the inline audio/image consent sections into a one-time popup dialog. After the user agrees, store `dealmind.call.consent=1` in `localStorage` so the popup never shows again.

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:1088-1142` (consent sections) + state declarations (~line 200-210)
- Test: `src/frontend/tests/call-room.test.mjs`

**Interfaces:**
- Consumes: `audioConsent`, `imageConsent` state; `localStorage` API
- Produces: `consentDismissed` boolean (from localStorage); popup dialog component; auto-sets `audioConsent=true`, `imageConsent=true` when consent was previously given

- [ ] **Step 1: Add consent persistence state**

Near the existing `useState` declarations (around line 200), add:

```tsx
const [consentDismissed, setConsentDismissed] = useState(false);
const [showConsentPopup, setShowConsentPopup] = useState(false);
```

In the existing `useEffect` that reads localStorage (around line 280), add:

```tsx
try {
  if (window.localStorage.getItem("dealmind.call.consent") === "1") {
    setConsentDismissed(true);
    setAudioConsent(true);
    setImageConsent(true);
  }
} catch {}
```

- [ ] **Step 2: Show popup on setup mount when consent not yet given**

Add a `useEffect` that sets `showConsentPopup = true` when `phase === "setup"` and `!consentDismissed` (after the localStorage read). The popup auto-opens once.

- [ ] **Step 3: Replace inline consent with popup dialog**

Remove the inline consent sections (lines 1088-1142). Replace with a conditional popup:

```tsx
{showConsentPopup && !consentDismissed && (
  <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 backdrop-blur-sm">
    <div className="w-full max-w-md rounded-2xl border border-line bg-paper p-6 shadow-xl">
      <h2 className="font-display text-[18px] font-bold text-ink">Chính sách dữ liệu</h2>
      <p className="mt-2 text-[13px] leading-[1.55] text-muted">...</p>
      {/* audio consent checkbox */}
      {/* image consent checkbox */}
      <button onClick={() => {
        setConsentDismissed(true);
        try { window.localStorage.setItem("dealmind.call.consent", "1"); } catch {}
        setShowConsentPopup(false);
      }} disabled={!audioConsent} className="btn btn-primary mt-4 w-full">
        Đồng ý và tiếp tục
      </button>
    </div>
  </div>
)}
```

- [ ] **Step 4: Update `startBlockedReason` to not block when consent was given via localStorage**

The existing `startBlockedReason` checks `!audioConsent`. Since `audioConsent` is auto-set to `true` from localStorage, this should work without changes. Verify.

- [ ] **Step 5: Update tests**

Update test assertions that check for consent checkboxes in the setup page. They should now check the popup dialog instead.

- [ ] **Step 6: Run tests**

Run: `node --experimental-vm-modules --no-warnings tests/call-room.test.mjs`
Expected: 43/49 pass

- [ ] **Step 7: Commit**

```bash
git add src/frontend/components/app/trainee/CallRoom.tsx src/frontend/tests/call-room.test.mjs
git commit -m "feat(callroom): consent popup with localStorage persistence"
```

---

### Task 3: Split "Bắt đầu cuộc gọi" into "Gọi video" / "Gọi thường"

Replace the single "Bắt đầu cuộc gọi" button with two buttons. "Gọi video" enables camera + starts; "Gọi thường" disables camera + starts. Uses existing `beginVideo()` and `beginAudio()` callbacks (already defined at lines 853-869).

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:1183-1202` (action buttons section)
- Test: `src/frontend/tests/call-room.test.mjs`

**Interfaces:**
- Consumes: `beginVideo()`, `beginAudio()` callbacks (already exist); `imageConsent`, `working`, `startBlockedReason`, `loadError`
- Produces: two buttons replacing "Bắt đầu cuộc gọi"

- [ ] **Step 1: Replace single button with two buttons**

Replace lines 1193-1201 with:

```tsx
<div className="flex gap-2">
  <button
    type="button"
    className="btn btn-primary rounded-lg bg-blue px-5 py-2.5 text-[13.5px] font-semibold text-white shadow-sm transition-colors hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50"
    onClick={beginVideo}
    disabled={working || !!startBlockedReason || !!loadError || !imageConsent}
    aria-describedby={startBlockedReason ? "call-start-blocked" : undefined}
  >
    {working && callCheckType === "video" ? "Đang mở…" : "Gọi video"}
  </button>
  <button
    type="button"
    className="btn btn-secondary rounded-lg border border-line bg-paper px-5 py-2.5 text-[13.5px] font-semibold text-ink transition-colors hover:border-ink hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
    onClick={beginAudio}
    disabled={working || !!startBlockedReason || !!loadError}
    aria-describedby={startBlockedReason ? "call-start-blocked" : undefined}
  >
    {working && callCheckType === "audio" ? "Đang mở…" : "Gọi thường"}
  </button>
</div>
```

- [ ] **Step 2: Remove the old `begin()` direct call from the button**

The `beginVideo` and `beginAudio` callbacks already handle the check phase flow and eventually call `begin()` internally via the `callCheckPhase === "ready"` effect. No separate `begin()` button needed.

- [ ] **Step 3: Update tests**

Replace all test references to "Bắt đầu cuộc gọi" button with "Gọi thường" (for tests that test basic call flow without camera). For tests that need video, use "Gọi video".

- [ ] **Step 4: Run tests**

Run: `node --experimental-vm-modules --no-warnings tests/call-room.test.mjs`
Expected: 43/49 pass

- [ ] **Step 5: Commit**

```bash
git add src/frontend/components/app/trainee/CallRoom.tsx src/frontend/tests/call-room.test.mjs
git commit -m "feat(callroom): split start button into video and audio call options"
```

---

### Task 4: Match Call Ended Screen with Chat Ended Screen

The chat ended screen (PracticeRoom) redirects to `/trainee/bao-cao?session=...` immediately on end. The call ended screen already has a hero + metrics + actions layout from the previous redesign. This task aligns the call ended hero to be cleaner: green check icon (like a successful completion) instead of red PhoneOff, and ensure the text/badge pattern matches.

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx:1708-1721` (ended hero section)
- Test: `src/frontend/tests/call-room.test.mjs`

**Interfaces:**
- Consumes: `snap`, `callScenario`, `sessionId`, `ConnectedStatGrid`, `StatCell`
- Produces: updated hero section with success-oriented styling

- [ ] **Step 1: Update ended hero icon and text**

Replace PhoneOff red icon (lines 1710-1711) with a green check circle:

```tsx
<div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-ok-soft">
  <svg viewBox="0 0 24 24" className="h-7 w-7 text-ok" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
    <polyline points="22 4 12 14.01 9 11.01" />
  </svg>
</div>
```

Update description text (line 1713-1714) to match chat flow:
```tsx
<p className="mt-1 text-[13.5px] text-muted">
  Phiên luyện tập đã hoàn thành. Hệ thống đang đối chiếu tài liệu và chấm điểm.
</p>
```

- [ ] **Step 2: Update tests for ended hero changes**

Any test asserting PhoneOff icon text or "Hệ thống đang đối chiếu tài liệu và chấm điểm ở chế độ nền" should be updated.

- [ ] **Step 3: Run tests**

Run: `node --experimental-vm-modules --no-warnings tests/call-room.test.mjs`
Expected: 43/49 pass

- [ ] **Step 4: Commit**

```bash
git add src/frontend/components/app/trainee/CallRoom.tsx src/frontend/tests/call-room.test.mjs
git commit -m "refactor(callroom): align ended screen with chat completion design"
```

---

### Task 5: Fix Chat "Nhắn tin" Flow — Move Start Confirmation to mode=chat Page

Currently clicking "Nhắn tin" in the mode-selection modal shows a `confirmChat` step popup. Instead: clicking "Nhắn tin" should navigate to `?mode=chat` immediately (same way "Gọi thoại" navigates to `/trainee/phong-goi`), and the "Bắt đầu phiên" confirmation should appear in the chat page view itself (when `mode=chat` and `sessionId === null`).

**Files:**
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx:664-741` (modal confirmChat step) + chat tab section (~748+)
- Test: `src/frontend/tests/practice-mode.test.mjs`

**Interfaces:**
- Consumes: `modalStep`, `setModalStep`, `router`, `mode`, `sessionId`, `startSession()`
- Produces: direct navigation to `?mode=chat` from modal; inline start confirmation in chat view

- [ ] **Step 1: Change "Nhắn tin" button in modal to navigate directly**

Replace line 666 (`onClick={() => setModalStep("confirmChat")`) with:

```tsx
onClick={() => {
  setShowModeModal(false);
  router.push(`/trainee/phong-luyen?mode=chat&practice_mode=${mode}&project=${selectedProjectId}&persona=${selectedPersonaId}`);
}}
```

- [ ] **Step 2: Remove `confirmChat` modal step**

Remove the entire `confirmChat` section (lines 689-741) from the modal. Remove `"confirmChat"` from `modalStep` type — simplify to just `"choose"`. The modal now only has the two-button choice view.

- [ ] **Step 3: Add inline "Bắt đầu phiên" confirmation in chat view**

In the chat tab section (`!showSetup &&`), when `sessionId === null` (no active session), show the confirmation UI inline instead of the chat input:

```tsx
{!showSetup && !sessionId && (
  <section className="card overflow-hidden">
    <div className="p-6 text-center">
      <h2 className="font-display text-[18px] font-bold text-ink">Bắt đầu phiên nhắn tin</h2>
      <p className="mt-1 text-[13.5px] text-muted">Kiểm tra lựa chọn trước khi tạo phiên.</p>
      <dl className="mt-4 ...">...</dl>
      {startError && <div>...</div>}
      <div className="mt-4 flex justify-center gap-3">
        <button onClick={() => router.push("/trainee/phong-luyen?mode=setup")} className="btn btn-secondary">Quay lại</button>
        <button onClick={() => void startSession()} className="btn btn-primary">Bắt đầu phiên</button>
      </div>
    </div>
  </section>
)}
```

- [ ] **Step 4: Guard chat input section behind `sessionId !== null`**

The existing chat message list and input should only render when there IS an active session (`locked` / `sessionId !== null`).

- [ ] **Step 5: Update tests**

Update `practice-mode.test.mjs` if it tests the "Nhắn tin" → confirmChat flow. The new flow is: click "Nhắn tin" → navigate to `?mode=chat`.

- [ ] **Step 6: Run tests**

Run: `node --experimental-vm-modules --no-warnings tests/practice-mode.test.mjs`
Expected: 2/2 pass

- [ ] **Step 7: Commit**

```bash
git add src/frontend/components/app/trainee/PracticeRoom.tsx src/frontend/tests/practice-mode.test.mjs
git commit -m "refactor(practice): move chat start confirmation from popup to inline view"
```

---

### Task 6: Update STATUS.md

**Files:**
- Modify: `docs/STATUS.md`

- [ ] **Step 1: Add entry to "Thay đổi gần đây"**

```
- 2026-10-15: CallRoom UI polish — mic checkbox, consent popup with localStorage, split call buttons, aligned ended screen, fixed chat start flow. Tests: 43/49 pass.
```

- [ ] **Step 2: Trim to 10 entries if needed**

- [ ] **Step 3: Commit**

```bash
git add docs/STATUS.md
git commit -m "docs: update STATUS.md with UI polish changes"
```
