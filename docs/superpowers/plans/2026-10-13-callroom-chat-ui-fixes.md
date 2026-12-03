# CallRoom & ChatRoom UI Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix three UI issues in CallRoom setup phase and PracticeRoom chat view.

**Architecture:** Pure JSX/state changes in two existing client components (`CallRoom.tsx`, `PracticeRoom.tsx`) and one hook (`use-mic.ts`). No new files, no new dependencies. Typecheck is the verification gate.

**Tech Stack:** Next.js 15, React 19, TypeScript, Tailwind CSS v4

**Spec:** This plan implements user feedback on the current `refactor/redesignUI` branch state.

## Global Constraints

- No hard-coded hex colors — use CSS design tokens (`--dm-ok`, `--dm-flag`, etc.)
- No new dependencies
- No commits or pushes
- All three changes are independent; Tasks 1 and 2 touch different sections of `CallRoom.tsx` and can be reviewed separately

## Review Focus

1. Turning off mic resets state to "idle" but `micStop` is also called from `hangUp()` — verify resetting state in `reset()` does not break the live call phase (phase already changes to "ended", so the setup view is unmounted).
2. Collapsed scenario card with no "Đổi lựa chọn" button — when `showPicker=false` and `initialProjectId`/`initialPersonaId` are absent, user has no way to open the picker; confirm `showPicker` defaults to `true` when initial values are missing.
3. `GoalsPopover` absolute popover in a right column — verify `overflow: visible` allows the popover to escape the card boundary.

---

### Task 1: Fix micro checkbox behavior in CallRoom

**Files:**
- Modify: `src/frontend/lib/use-mic.ts`
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx` (hardware check micro section, lines ~979–1024)

**Interfaces:**
- Consumes: `useMic()` — adds `reset: () => void` to the returned object
- Produces: `mic.reset()` — stops stream + resets `state` to `"idle"`

- [ ] **Step 1: Add `reset` to `useMic`**

  In `src/frontend/lib/use-mic.ts`:
  - After the existing `stop` callback (line 27), add:
    ```ts
    const reset = useCallback(() => {
      stop();
      setState("idle");
    }, [stop]);
    ```
  - Add `reset` to the return object on line 104:
    ```ts
    return { state, bands, level: muted ? 0 : level, muted, start, stop, reset, toggleMute, getStream } as const;
    ```

- [ ] **Step 2: Replace mic button with checkbox in CallRoom**

  In `src/frontend/components/app/trainee/CallRoom.tsx`, replace the entire micro section inside `{/* Micro */}<div>` (lines ~980–1024). The new structure:

  - **When `mic.state === "ok"`** (active): interactive checkbox calling `mic.reset()` on uncheck:
    ```jsx
    <label className="flex cursor-pointer items-center gap-2 text-[13px] font-semibold">
      <input type="checkbox" checked onChange={() => mic.reset()} className="h-4 w-4 accent-ok" />
      <span className="text-ok">Micro đang hoạt động</span>
    </label>
    ```
    Keep the `<Meter>` and the "Chưa nhận được tiếng" warning below unchanged.

  - **When `mic.state === "idle"` or `"asking"`** (not yet started): unchecked checkbox that calls `mic.start()`:
    ```jsx
    <label className="flex cursor-pointer items-center gap-2 text-[13px] font-semibold">
      <input type="checkbox" checked={false} disabled={mic.state === "asking" || working}
        onChange={() => void mic.start()} className="h-4 w-4 accent-ok" />
      <span className="text-ink">
        {mic.state === "asking" ? "Đang xin quyền…" : "Bật micro để kiểm tra"}
      </span>
    </label>
    ```

  - **When `mic.state === "denied"` or `"unsupported"`**: keep the existing error message blocks unchanged.

- [ ] **Step 3: Run typecheck**

  Run: `cd "src/frontend" && ./node_modules/.bin/tsc --noEmit --incremental false`
  Expected: 0 errors

---

### Task 2: Remove "Đổi lựa chọn" button and GoalsPopover in PracticeRoom

**Files:**
- Modify: `src/frontend/components/app/trainee/CallRoom.tsx` (collapsed scenario card, lines ~900–910)
- Modify: `src/frontend/components/app/trainee/PracticeRoom.tsx` (chat view right column, lines ~823–843)

**Interfaces:**
- Consumes: `GoalsPopover` from `"./GoalsPopover"`, `NEUTRAL_GOALS` (already defined in PracticeRoom at line 58)
- Produces: nothing consumed by other tasks

**2a — Remove "Đổi lựa chọn" from CallRoom collapsed scenario card**

- [ ] **Step 1: Simplify collapsed scenario view**

  In `CallRoom.tsx`, replace the collapsed branch of the scenario card (`showPicker === false`, lines ~900–910):

  ```jsx
  ) : (
    <div className="p-4.5">
      <p className="truncate text-[14.5px] font-semibold text-ink">{callScenario.customer}</p>
      <p className="truncate font-mono text-[11px] text-muted">{callScenario.project} · {sessionDate}</p>
    </div>
  )}
  ```
  
  Remove the flex container and the "Đổi lựa chọn" `<button>` entirely.

**2b — Replace Mục tiêu card in PracticeRoom chat view with GoalsPopover**

- [ ] **Step 2: Add GoalsPopover import to PracticeRoom**

  At the top of `PracticeRoom.tsx`, add:
  ```ts
  import GoalsPopover from "./GoalsPopover";
  ```

- [ ] **Step 3: Replace the goals section card with GoalsPopover**

  In `PracticeRoom.tsx`, replace the entire right-column block in the chat view (lines ~823–843):
  ```jsx
  {/* Cột phải: Mục tiêu & Cách kiểm chứng */}
  <div className="flex flex-col gap-4">
    <section className="card overflow-hidden">
      <div className="border-b border-line-soft px-4 py-3">
        <h2 className="text-[13.5px] font-bold">Mục tiêu phiên rèn luyện</h2>
      </div>
      <ul className="flex list-none flex-col gap-2.5 p-4">
        {NEUTRAL_GOALS.map((goal, idx) => (
          <li key={idx} className="flex items-start gap-2.5">
            <span aria-hidden="true" className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-[4px] border border-blue bg-blue-soft font-mono text-[9px] font-bold text-blue">
              {idx + 1}
            </span>
            <span className="text-[13px] leading-[1.45] text-ink2">{goal}</span>
          </li>
        ))}
      </ul>
    </section>
  </div>
  ```

  With:
  ```jsx
  {/* Cột phải: Mục tiêu */}
  <div className="flex flex-col gap-4">
    <GoalsPopover goals={NEUTRAL_GOALS} />
  </div>
  ```

- [ ] **Step 4: Run typecheck**

  Run: `cd "src/frontend" && ./node_modules/.bin/tsc --noEmit --incremental false`
  Expected: 0 errors
