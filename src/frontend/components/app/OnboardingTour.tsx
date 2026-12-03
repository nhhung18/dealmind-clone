"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Check, ChevronRight, CircleHelp, List, X } from "lucide-react";
import Icon from "./Icon";
import { findNavItem } from "@/lib/app-nav";
import type { Role } from "@/lib/roles";
import { TOUR_EVENT, TOUR_INTRO, TOURS, claimAutoTour, markSectionSeen, seenSections } from "@/lib/onboarding";

type Box = { top: number; left: number; width: number; height: number };
type View = { mode: "closed" } | { mode: "index" } | { mode: "step"; section: number; step: number };

const MARGIN = 16;       // khoảng cách tối thiểu tới mép màn hình
const GAP = 14;          // khoảng cách giữa vùng làm sáng và khung giải thích
const CARD_WIDTH = 380;
const TOP_BAR = 72;      // thanh trên cùng dính đầu trang: cuộn để mốc không bị che
const FIND_TRIES = 28;   // ~4 giây chờ trang mới tải xong mốc

/** Phần tử đang hiện cho một mốc; bỏ qua mốc bị ẩn hoặc nằm trong sidebar đã thu gọn (cắt ngang quá nửa). */
function findTarget(ids: string[]): HTMLElement | null {
  for (const id of ids) {
    for (const el of Array.from(document.querySelectorAll<HTMLElement>(`[data-tour="${id}"]`))) {
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      let [left, right] = [Math.max(r.left, 0), Math.min(r.right, window.innerWidth)];
      for (let p = el.parentElement; p; p = p.parentElement) {
        if (getComputedStyle(p).overflowX !== "visible") {
          const c = p.getBoundingClientRect();
          [left, right] = [Math.max(left, c.left), Math.min(right, c.right)];
        }
      }
      if (right - left >= r.width / 2) return el;
    }
  }
  return null;
}

/** Đưa mốc vào giữa màn hình (mốc cao thì sát dưới thanh trên); mục menu thì cuộn trong sidebar. */
function bringIntoView(el: HTMLElement) {
  if (el.closest("aside, [role=dialog]")) {
    el.scrollIntoView?.({ block: "nearest" });
    return;
  }
  const r = el.getBoundingClientRect();
  const room = window.innerHeight - TOP_BAR - MARGIN;
  const top = window.scrollY + r.top - (r.height < room - 220 ? TOP_BAR + (room - r.height) / 3 : TOP_BAR);
  window.scrollTo?.({ top: Math.max(0, top), behavior: "smooth" });
}

/** Vị trí khung giải thích quanh vùng làm sáng: phải → dưới → trên → trái; vùng quá lớn thì neo góc dưới phải. */
function placeCard(box: Box, height: number): { top: number; left: number } {
  const w = Math.min(CARD_WIDTH, window.innerWidth - 2 * MARGIN);
  const maxTop = window.innerHeight - height - MARGIN;
  const clampTop = (t: number) => Math.max(MARGIN, Math.min(t, maxTop));
  const clampLeft = (l: number) => Math.max(MARGIN, Math.min(l, window.innerWidth - w - MARGIN));
  if (box.left + box.width + GAP + w <= window.innerWidth - MARGIN) return { top: clampTop(box.top), left: box.left + box.width + GAP };
  if (box.top + box.height + GAP + height <= window.innerHeight - MARGIN) return { top: box.top + box.height + GAP, left: clampLeft(box.left) };
  if (box.top - GAP - height >= MARGIN) return { top: box.top - GAP - height, left: clampLeft(box.left) };
  if (box.left - GAP - w >= MARGIN) return { top: clampTop(box.top), left: box.left - GAP - w };
  return { top: maxTop, left: window.innerWidth - w - MARGIN };
}

/** Phần nhìn thấy của vùng làm sáng (vùng nội dung dài hơn màn hình chỉ làm sáng phần đang hiện). */
function clip(box: Box): Box {
  const top = Math.max(box.top, TOP_BAR - 8), bottom = Math.min(box.top + box.height, window.innerHeight - 8);
  return { top, left: box.left, width: box.width, height: Math.max(0, bottom - top) };
}

/**
 * Hướng dẫn sử dụng theo vai trò: mục lục các phần bấm vào được; chọn một phần thì chuyển tới trang đó và làm sáng
 * lần lượt từng nút/ô thật (mốc `data-tour`), khung giải thích đặt cạnh. Nội dung và quy tắc tự hiện: lib/onboarding.ts.
 *
 * Mọi chữ trong khung dùng một font (Be Vietnam Pro, đủ dấu tiếng Việt), không dùng thẻ h1–h4: các thẻ đó mang font,
 * cỡ chữ và giãn dòng chung của trang (globals.css), dễ lấn vào khung và cắt dấu.
 */
export default function OnboardingTour({ role, email }: { role: Role; email: string }) {
  const sections = TOURS[role];
  const router = useRouter();
  const pathname = usePathname();
  const [view, setView] = useState<View>({ mode: "closed" });
  const [box, setBox] = useState<Box | null>(null);
  const [searching, setSearching] = useState(false);
  const [seen, setSeen] = useState<string[]>([]);
  const [cardHeight, setCardHeight] = useState(300);
  const card = useRef<HTMLDivElement>(null);
  const primary = useRef<HTMLButtonElement>(null);

  const openIndex = useCallback(() => {
    setSeen(seenSections(role, email));
    setView({ mode: "index" });
  }, [role, email]);

  useEffect(() => {
    if (claimAutoTour(role, email)) openIndex();
    window.addEventListener(TOUR_EVENT, openIndex);
    return () => window.removeEventListener(TOUR_EVENT, openIndex);
  }, [role, email, openIndex]);

  const close = useCallback(() => setView({ mode: "closed" }), []);

  const goto = useCallback((section: number, step = 0) => {
    const href = sections[section].href;
    setBox(null);
    setView({ mode: "step", section, step });
    if (pathname !== href) router.push(href);
  }, [sections, pathname, router]);

  const current = view.mode === "step" ? sections[view.section] : undefined;
  const step = view.mode === "step" ? current?.steps[view.step] : undefined;
  const lastStep = view.mode === "step" && !!current && view.step === current.steps.length - 1;
  const lastSection = view.mode === "step" && view.section === sections.length - 1;

  const next = useCallback(() => {
    if (view.mode !== "step") return;
    if (!lastStep) setView({ ...view, step: view.step + 1 });
    else if (!lastSection) goto(view.section + 1);
    else close();
  }, [view, lastStep, lastSection, goto, close]);
  const back = useCallback(() => {
    if (view.mode !== "step") return;
    if (view.step > 0) setView({ ...view, step: view.step - 1 });
    else if (view.section > 0) goto(view.section - 1, sections[view.section - 1].steps.length - 1);
  }, [view, goto, sections]);

  // Xem tới bước cuối của phần thì đánh dấu đã xem (✓ ở mục lục)
  useEffect(() => {
    if (lastStep && current) setSeen(markSectionSeen(role, email, current.href));
  }, [lastStep, current, role, email]);

  // Tìm mốc của bước trên trang (chờ trang mới tải), đưa vào giữa màn hình, đo lại khi cuộn/đổi cỡ
  useEffect(() => {
    if (view.mode !== "step" || !step) return;
    const ids = step.target ?? [];
    let el: HTMLElement | null = null;
    let tries = 0;
    const measure = () => {
      if (!el || !el.isConnected) return;
      const r = el.getBoundingClientRect();
      setBox({ top: r.top, left: r.left, width: r.width, height: r.height });
    };
    setSearching(ids.length > 0);
    setBox(null);
    const timer = window.setInterval(() => {
      el = ids.length ? findTarget(ids) : null;
      if (el || ++tries >= FIND_TRIES || !ids.length) {
        window.clearInterval(timer);
        setSearching(false);
        if (el) {
          bringIntoView(el);
          measure();
        }
      }
    }, 150);
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [view, step, pathname]);

  useEffect(() => {
    if (view.mode === "closed") return;
    const h = card.current?.offsetHeight;
    if (h && h !== cardHeight) setCardHeight(h);
    primary.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
      else if (view.mode === "step" && e.key === "ArrowRight") next();
      else if (view.mode === "step" && e.key === "ArrowLeft") back();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [view, box, cardHeight, close, next, back]);

  if (view.mode === "closed" || !sections.length) return null;

  if (view.mode === "index") {
    const intro = TOUR_INTRO[role];
    const firstUnseen = sections.findIndex((s) => !seen.includes(s.href));
    const startAt = firstUnseen === -1 ? 0 : firstUnseen;
    const seenCount = sections.filter((s) => seen.includes(s.href)).length;
    return (
      <div className="fixed inset-0 z-[70] flex items-center justify-center bg-ink/45 p-4 font-body">
        <div
          ref={card}
          role="dialog"
          aria-modal="true"
          aria-labelledby="dm-tour-title"
          className="flex max-h-[calc(100dvh-32px)] w-full max-w-[860px] flex-col overflow-hidden rounded-2xl border border-line bg-paper font-body text-ink shadow-2xl"
        >
          <div className="relative border-b border-line bg-blue-soft px-6 pb-5 pt-6 sm:px-8">
            <button type="button" onClick={close} aria-label="Đóng hướng dẫn"
              className="absolute right-4 top-4 grid h-9 w-9 place-items-center rounded-lg text-ink2 hover:bg-paper hover:text-ink">
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
            <p className="text-[12.5px] font-semibold uppercase leading-[1.5] tracking-wide text-blue">Hướng dẫn sử dụng</p>
            <p id="dm-tour-title" className="mt-1 pr-10 text-[22px] font-bold leading-[1.35] text-ink">{intro.title}</p>
            <p className="mt-1.5 max-w-[62ch] text-[14px] leading-[1.6] text-ink2">{intro.body}</p>
            <div className="mt-4 flex items-center gap-3">
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-paper" aria-hidden="true">
                <div className="h-full rounded-full bg-blue transition-all" style={{ width: `${(seenCount / sections.length) * 100}%` }} />
              </div>
              <span className="shrink-0 text-[13px] font-medium leading-[1.5] text-ink2">Đã xem {seenCount}/{sections.length} phần</span>
            </div>
          </div>

          <ul className="grid min-h-0 flex-1 list-none grid-cols-1 gap-2.5 overflow-y-auto p-4 sm:grid-cols-2 sm:p-5">
            {sections.map((s, i) => {
              const done = seen.includes(s.href);
              const icon = findNavItem(role, s.href)?.icon ?? "doc";
              return (
                <li key={s.href}>
                  <button
                    type="button"
                    onClick={() => goto(i)}
                    className="group flex h-full w-full items-start gap-3 rounded-xl border border-line bg-paper p-3.5 text-left transition-colors hover:border-blue hover:bg-blue-soft/40"
                  >
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-soft text-blue">
                      <Icon name={icon} className="h-5 w-5" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2">
                        <span className="text-[12px] font-semibold leading-[1.5] text-muted">{i + 1}</span>
                        <span className="text-[15px] font-semibold leading-[1.45] text-ink group-hover:text-blue">{s.title}</span>
                      </span>
                      <span className="mt-0.5 block text-[13px] leading-[1.55] text-ink2">{s.summary}</span>
                      <span className="mt-1.5 flex items-center gap-2 text-[12px] font-medium leading-[1.5]">
                        <span className="text-muted">{s.steps.length} bước</span>
                        {done && <span className="flex items-center gap-1 text-ok"><Check className="h-3.5 w-3.5" aria-hidden="true" />Đã xem</span>}
                      </span>
                    </span>
                    <ChevronRight className="h-4 w-4 shrink-0 self-center text-muted group-hover:text-blue" aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>

          <div className="flex flex-wrap items-center gap-3 border-t border-line px-5 py-4 sm:px-6">
            <p className="mr-auto flex items-center gap-1.5 text-[13px] leading-[1.5] text-muted">
              <CircleHelp className="h-4 w-4 shrink-0" aria-hidden="true" />
              Xem lại bất cứ lúc nào bằng nút «Hướng dẫn» trên thanh trên cùng.
            </p>
            <button type="button" onClick={close}
              className="whitespace-nowrap rounded-lg border border-line px-3.5 py-2 text-[14px] font-medium leading-[1.5] text-ink hover:bg-mist">
              Để sau
            </button>
            <button ref={primary} type="button" onClick={() => goto(startAt)}
              className="whitespace-nowrap rounded-lg bg-blue px-4 py-2 text-[14px] font-semibold leading-[1.5] text-paper hover:bg-blue-hi">
              {seenCount === 0 ? "Bắt đầu hướng dẫn" : seenCount === sections.length ? "Xem lại từ đầu" : `Xem tiếp: ${sections[startAt].title}`}
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!current || !step) return null;
  const shown = box ? clip(box) : null;
  const placed = shown && shown.height > 0 ? placeCard(shown, cardHeight) : null;
  const icon = findNavItem(role, current.href)?.icon ?? "doc";
  const primaryLabel = !lastStep ? "Tiếp" : !lastSection ? "Phần tiếp theo" : "Hoàn tất";

  return (
    <>
      {/* Chặn bấm vào trang phía sau; chưa có vùng để chỉ thì tự làm tối nền */}
      <div className={`fixed inset-0 z-[70] ${shown ? "" : "bg-ink/45"}`} aria-hidden="true" />
      {shown && (
        <>
          <div
            aria-hidden="true"
            className="pointer-events-none fixed z-[71] rounded-xl transition-all duration-300"
            style={{
              top: shown.top - 6, left: shown.left - 6, width: shown.width + 12, height: shown.height + 12,
              boxShadow: "0 0 0 9999px color-mix(in srgb, var(--color-ink) 50%, transparent)",
            }}
          />
          <div
            aria-hidden="true"
            className="pointer-events-none fixed z-[71] animate-pulse rounded-xl ring-[3px] ring-blue transition-all duration-300"
            style={{ top: shown.top - 6, left: shown.left - 6, width: shown.width + 12, height: shown.height + 12 }}
          />
        </>
      )}
      <div
        ref={card}
        role="dialog"
        aria-modal="true"
        aria-labelledby="dm-tour-title"
        aria-describedby="dm-tour-body"
        className="fixed z-[72] flex max-h-[calc(100dvh-32px)] flex-col overflow-hidden rounded-2xl border border-line bg-paper font-body text-ink shadow-2xl transition-[top,left] duration-300"
        style={{
          width: `min(${CARD_WIDTH}px, calc(100vw - ${2 * MARGIN}px))`,
          ...(placed ?? { top: "50%", left: "50%", transform: "translate(-50%, -50%)" }),
        }}
      >
        <div className="flex items-center gap-2.5 border-b border-line bg-blue-soft px-4 py-3">
          <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-paper text-blue">
            <Icon name={icon} className="h-[18px] w-[18px]" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-semibold leading-[1.45] text-ink">{current.title}</span>
            <span className="block text-[12px] leading-[1.45] text-ink2">
              Phần {view.section + 1}/{sections.length} · Bước {view.step + 1}/{current.steps.length}
            </span>
          </span>
          <button type="button" onClick={close} aria-label="Thoát hướng dẫn"
            className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-ink2 hover:bg-paper hover:text-ink">
            <X className="h-[18px] w-[18px]" aria-hidden="true" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-2 pt-3.5">
          <p id="dm-tour-title" className="text-[16.5px] font-semibold leading-[1.45] text-ink">{step.title}</p>
          <div id="dm-tour-body" className="mt-1.5 text-[14px] leading-[1.65] text-ink2">
            <p>{step.body}</p>
            {step.items && (
              <ol className="mt-2 flex list-none flex-col gap-2 p-0">
                {step.items.map((item, i) => (
                  <li key={item} className="flex gap-2.5">
                    <span className="mt-[2px] grid h-5 w-5 shrink-0 place-items-center rounded-full bg-blue text-[11.5px] font-semibold leading-none text-paper">
                      {i + 1}
                    </span>
                    <span className="min-w-0">{item}</span>
                  </li>
                ))}
              </ol>
            )}
            {searching && <p className="mt-2 text-[12.5px] leading-[1.5] text-muted">Đang mở trang và tìm vị trí trên màn hình…</p>}
            {!searching && !shown && step.target?.length ? (
              <p className="mt-2 rounded-lg bg-mist px-2.5 py-1.5 text-[12.5px] leading-[1.5] text-muted">
                Mục này chưa hiện trên màn hình của bạn (thường do chưa có dữ liệu) — đọc mô tả rồi bấm «Tiếp».
              </p>
            ) : null}
          </div>
          <div className="mt-3 flex gap-1" aria-hidden="true">
            {current.steps.map((_, i) => (
              <span key={i} className={`h-1 rounded-full transition-all ${i === view.step ? "w-5 bg-blue" : i < view.step ? "w-2.5 bg-blue/60" : "w-2.5 bg-line"}`} />
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 border-t border-line px-3 py-2.5">
          <button type="button" onClick={openIndex} aria-label="Mục lục" title="Mục lục"
            className="mr-auto flex items-center gap-1.5 whitespace-nowrap rounded-lg px-2 py-2 text-[13px] font-medium leading-[1.5] text-ink2 hover:bg-mist hover:text-ink sm:px-2.5">
            <List className="h-4 w-4" aria-hidden="true" />
            <span className="hidden sm:inline">Mục lục</span>
          </button>
          {!lastSection && !lastStep && (
            <button type="button" onClick={() => goto(view.section + 1)}
              className="whitespace-nowrap rounded-lg px-2.5 py-2 text-[13px] font-medium leading-[1.5] text-blue hover:bg-blue-soft">
              Bỏ qua phần này
            </button>
          )}
          {(view.section > 0 || view.step > 0) && (
            <button type="button" onClick={back}
              className="whitespace-nowrap rounded-lg border border-line px-3 py-2 text-[13px] font-medium leading-[1.5] text-ink hover:bg-mist">
              Quay lại
            </button>
          )}
          <button ref={primary} type="button" onClick={next}
            className="whitespace-nowrap rounded-lg bg-blue px-3.5 py-2 text-[13px] font-semibold leading-[1.5] text-paper hover:bg-blue-hi">
            {primaryLabel}
          </button>
        </div>
      </div>
    </>
  );
}
