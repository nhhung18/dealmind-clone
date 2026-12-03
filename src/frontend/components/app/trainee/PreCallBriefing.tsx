"use client";

import { useEffect, useState } from "react";
import { Crosshair, Flame, Lightbulb, RotateCw, ShieldAlert, UserRound } from "lucide-react";
import { reportQuotaError } from "@/lib/quota";
import type { BriefingGroup, BriefingTarget, PracticeBriefingResponse, PreCallBattlecard } from "@/lib/trainee";

/* Tài liệu hỗ trợ trước cuộc gọi (tờ phao) — "1-Minute Scannable Battlecard".
   Mọi con số và mã claim do backend cắt nguyên văn từ kịch bản đã duyệt (src/scenario/briefing.py);
   component chỉ trình bày, không tự viết số. Trưởng nhóm có thể tắt theo dự án hoặc theo kịch bản:
   khi đó sale nhận thông báo rõ thay vì tờ phao. Bản ghim khi đang gọi chỉ còn số liệu và vùng cấm. */

type Card = PreCallBattlecard;
type Step = Card["objection_cheatsheet"][number]["key_points"][number]["step"];
export type BriefingStatus = "loading" | "error" | PracticeBriefingResponse["status"];

// Cùng một bộ chọn thì cùng một kết quả: bản ghim lúc gọi đọc lại ngay, không gọi backend lần nữa.
const loaded = new Map<string, PracticeBriefingResponse>();

const GROUP: Record<BriefingGroup, { label: string; tone: string }> = {
  tai_chinh: { label: "Tài chính", tone: "border-blue-edge bg-blue-soft text-blue" },
  phap_ly: { label: "Pháp lý", tone: "border-gold-edge bg-gold-soft text-gold" },
  tien_do: { label: "Tiến độ", tone: "border-teal-edge bg-teal-soft text-teal" },
  san_pham: { label: "Sản phẩm", tone: "border-neutral-edge bg-neutral-soft text-neutral-ink" },
};
const BADGE: Record<Card["customer_radar"]["badge_tone"], string> = {
  flag: "border-flag-edge bg-flag-soft text-flag",
  warn: "border-warn-edge bg-warn-soft text-warn",
  blue: "border-blue-edge bg-blue-soft text-blue",
  ok: "border-ok-edge bg-ok-soft text-ok",
  neutral: "border-line bg-mist text-ink2",
};
const STEP: Record<Step, string> = {
  ghi_nhan: "Ghi nhận", hoi_ro: "Hỏi rõ", du_kien: "Dữ kiện", chot_lai: "Chốt lại", tranh: "Tránh",
};
const CONSEQUENCE = "Hứa vượt thẩm quyền bị gắn cờ và chuyển trưởng nhóm xem lại; nói sai số so với tài liệu thì lượt đó tối đa 40 điểm và có thể bị trừ điểm tổng.";

export function useBriefing(target: BriefingTarget | null) {
  const key = target ? JSON.stringify(target) : "";
  const [state, setState] = useState<{ key: string; result?: PracticeBriefingResponse; error?: string }>(() => ({ key, result: loaded.get(key) }));
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!key) return;
    const known = loaded.get(key);
    if (known) { setState({ key, result: known }); return; }
    const abort = new AbortController();
    setState({ key });
    void (async () => {
      try {
        const response = await fetch("/api/practice-chat/briefing", {
          method: "POST", headers: { "Content-Type": "application/json" }, body: key, signal: abort.signal,
        });
        const data = await response.json().catch(() => null);
        reportQuotaError(response.status, data?.error);
        const valid = data && ["available", "disabled", "no_data"].includes(data.status)
          && (data.status !== "available" || data.card?.customer_radar);
        if (!response.ok || !valid) throw new Error(data?.error ?? "Chưa tải được tài liệu hỗ trợ. Hãy thử lại.");
        loaded.set(key, data as PracticeBriefingResponse);
        if (!abort.signal.aborted) setState({ key, result: data as PracticeBriefingResponse });
      } catch (err) {
        if (!abort.signal.aborted) setState({ key, error: err instanceof Error ? err.message : "Chưa tải được tài liệu hỗ trợ. Hãy thử lại." });
      }
    })();
    return () => abort.abort();
  }, [key, attempt]);
  const current: typeof state = state.key === key ? state : { key };
  const status: BriefingStatus = current.error ? "error" : current.result?.status ?? "loading";
  return { ...current, status, retry: () => setAttempt((n) => n + 1) };
}

const NOTICE: Record<"disabled" | "no_data", { badge: string; tone: string }> = {
  disabled: { badge: "Không có tài liệu hỗ trợ", tone: "border-line bg-mist text-ink2" },
  no_data: { badge: "Chưa có tài liệu hỗ trợ", tone: "border-warn-edge bg-warn-soft text-warn" },
};

export default function PreCallBriefing({ target, variant = "full", pinAllowed = false, pinned = false, onPinnedChange, onClose, onStatus }: {
  target: BriefingTarget | null;
  variant?: "full" | "pocket";
  /** Chỉ phiên có trợ giúp mới được ghim tờ phao khi đang gọi. */
  pinAllowed?: boolean;
  pinned?: boolean;
  onPinnedChange?: (pinned: boolean) => void;
  onClose?: () => void;
  /** Báo cho phòng gọi biết có tài liệu hỗ trợ không — chỉ "available" mới mở được ngăn ghim. */
  onStatus?: (status: BriefingStatus) => void;
}) {
  const { result, error, status, retry } = useBriefing(target);
  useEffect(() => { onStatus?.(status); }, [status, onStatus]);
  if (!target) return null;
  const card = result?.status === "available" ? result.card ?? undefined : undefined;
  if (variant === "pocket") return card || error || status === "loading" ? <Pocket card={card} error={error} onClose={onClose} /> : null;
  const notice = result && result.status !== "available" ? NOTICE[result.status] : null;
  return (
    <section aria-labelledby="pre-call-briefing-title" aria-busy={status === "loading"} className="flex flex-col gap-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 id="pre-call-briefing-title">Tài liệu hỗ trợ trước cuộc gọi</h2>
          <p>Tờ phao lướt 60 giây: số liệu và mã claim lấy nguyên văn từ kịch bản đã duyệt.</p>
        </div>
        {card && <span className="rounded-lg border border-ok-edge bg-ok-soft px-2.5 py-1 font-mono text-[12px] text-ok">
          Có tài liệu hỗ trợ · {card.generated_by === "llm" ? "AI viết lời, số do hệ thống đối chiếu" : "bản hệ thống dựng từ kịch bản"}</span>}
        {notice && <span className={`rounded-lg border px-2.5 py-1 font-mono text-[12px] ${notice.tone}`}>{notice.badge}</span>}
      </div>
      {card && (pinAllowed
        ? <label><input type="checkbox" checked={pinned} onChange={(e) => onPinnedChange?.(e.target.checked)} />
            Ghim tờ phao (con số và vùng cấm) bên cạnh khi gọi</label>
        : <p>Chế độ tự lực: tờ phao ẩn khi bắt đầu gọi.</p>)}
      {notice && result ? (
        <p role="status" className={`rounded-xl border px-4 py-3 text-[13px] leading-[1.55] ${notice.tone}`}>{result.message}</p>
      ) : error ? (
        <div role="alert" className="rounded-xl border border-flag-edge bg-flag-soft px-4 py-3 text-[13px] text-flag">
          {error}
          <button type="button" onClick={retry} className="ml-3 inline-flex items-center gap-1 font-semibold underline">
            <RotateCw className="h-3.5 w-3.5" aria-hidden="true" />Thử lại</button>
        </div>
      ) : !card ? (
        <div role="status" className="grid gap-3 md:grid-cols-2">
          <span className="sr-only">Đang tải tài liệu hỗ trợ từ kịch bản…</span>
          {[0, 1, 2, 3].map((i) => <div key={i} aria-hidden="true" className="h-28 animate-pulse rounded-2xl bg-mist" />)}
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
          <Radar radar={card.customer_radar} />
          <Numbers numbers={card.must_remember_numbers} />
          <Objections cards={card.objection_cheatsheet} />
          <RedLines lines={card.red_lines} />
          {card.warnings.length > 0 && <details className="text-[12px] text-muted md:col-span-2">
            <summary className="cursor-pointer">Ghi chú khi dựng tờ phao ({card.warnings.length})</summary>
            <ul className="mt-1 list-disc pl-5">{card.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
          </details>}
        </div>
      )}
    </section>
  );
}

function CardTitle({ id, children }: { id: string; children: string }) {
  return <h3 id={id} className="mb-3 font-mono text-[12px] font-semibold tracking-[0.08em] text-muted uppercase">{children}</h3>;
}

function Radar({ radar }: { radar: Card["customer_radar"] }) {
  const pct = radar.buy_readiness === null ? null : Math.round(radar.buy_readiness * 100);
  const rows = [
    { icon: UserRound, label: "Tính cách", text: radar.personality },
    { icon: Flame, label: "Điểm đau", text: radar.pain_point },
    { icon: Lightbulb, label: "Mẹo ứng xử", text: radar.tactic_tip },
  ];
  return (
    <article aria-labelledby="brief-radar" className="rounded-2xl border border-line bg-paper p-4">
      <CardTitle id="brief-radar">Hồ sơ đối kháng</CardTitle>
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-mist2 font-display text-[16px] font-bold text-ink">
          {radar.name.trim().charAt(0).toUpperCase() || "K"}</span>
        <div className="min-w-0">
          <p className="truncate text-[15px] font-semibold text-ink">{radar.name}</p>
          <span className={`mt-1 inline-flex rounded-md border px-2 py-0.5 text-[12px] font-semibold ${BADGE[radar.badge_tone]}`}>{radar.badge}</span>
        </div>
      </div>
      {pct !== null && <div className="mt-3">
        <div className="flex justify-between text-[12px] text-muted"><span>Sẵn sàng mua{radar.readiness_label ? ` · ${radar.readiness_label}` : ""}</span><span className="tabular-nums">{pct}%</span></div>
        <div role="meter" aria-label="Mức sẵn sàng mua" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct}
          className="mt-1 h-2 overflow-hidden rounded-full bg-mist"><div className="h-full rounded-full bg-blue" style={{ width: `${pct}%` }} /></div>
      </div>}
      {pct === null && radar.readiness_label && <p className="mt-3 text-[12px] text-muted">Ý định mua: {radar.readiness_label}</p>}
      <ul className="mt-3 flex flex-col gap-2">
        {rows.map(({ icon: Icon, label, text }) => <li key={label} className="flex gap-2 text-[13px] leading-[1.5] text-ink2">
          <Icon className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
          <span><span className="font-semibold text-ink">{label}: </span>{text}</span></li>)}
      </ul>
      <p className="mt-3 flex gap-2 border-t border-line-soft pt-3 text-[13px] font-semibold leading-[1.5] text-ink">
        <Crosshair className="mt-0.5 h-4 w-4 shrink-0 text-blue" aria-hidden="true" />{radar.core_tactic}</p>
    </article>
  );
}

function Numbers({ numbers }: { numbers: Card["must_remember_numbers"] }) {
  return (
    <article aria-labelledby="brief-numbers" className="rounded-2xl border border-line bg-paper p-4">
      <CardTitle id="brief-numbers">Con số sống còn</CardTitle>
      {numbers.length === 0 ? <p className="text-[13px] text-muted">Kịch bản chưa có dữ kiện có số còn hiệu lực.</p> : (
        <ul className="grid grid-cols-2 gap-2 lg:grid-cols-3">
          {numbers.map((n) => <li key={n.claim_id} className={`flex flex-col gap-1 rounded-xl border p-3 ${GROUP[n.group].tone}`}>
            <span className="text-[11.5px] font-semibold">{GROUP[n.group].label} · {n.label}</span>
            <strong className="font-display text-[22px] leading-tight font-extrabold text-ink tabular-nums">{n.value}</strong>
            <span className="font-mono text-[11px]">[{n.claim_id}]{n.focus ? " · trọng tâm" : ""}</span>
            <span className="line-clamp-2 text-[11.5px] leading-[1.4] text-ink2" title={n.claim_text}>{n.claim_text}</span>
          </li>)}
        </ul>
      )}
    </article>
  );
}

function Objections({ cards }: { cards: Card["objection_cheatsheet"] }) {
  return (
    <article aria-labelledby="brief-objections" className="rounded-2xl border border-line bg-paper p-4 md:col-span-2">
      <CardTitle id="brief-objections">Phao xử lý từ chối</CardTitle>
      {cards.length === 0 ? <p className="text-[13px] text-muted">Cây chưa có nhánh phản đối khớp khách này.</p> : (
        <div className="flex flex-col gap-2">
          {cards.map((c, i) => <details key={c.edge_id} open={i === 0} className="rounded-xl border border-line-soft bg-canvas">
            <summary className="cursor-pointer px-3.5 py-2.5 text-[13.5px] font-semibold text-ink">Nếu khách nói: “{c.customer_says}”</summary>
            <div className="grid gap-3 border-t border-line-soft px-3.5 py-3 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
              <div className="text-[13px] leading-[1.55] text-ink2">
                <p className="font-mono text-[11px] text-muted uppercase">Khách vặn</p>
                <p className="mt-1 text-[14px] text-ink">“{c.customer_says}”</p>
                {c.opening && <p className="mt-2 text-[12px] text-muted">Sau câu mở: “{c.opening}”</p>}
              </div>
              <ol className="flex flex-col gap-1.5">
                <li className="font-mono text-[11px] text-muted uppercase">Key points cần nói (LAARC)</li>
                {c.key_points.map((p, j) => <li key={j} className={`flex gap-2 text-[13px] leading-[1.5] ${p.step === "tranh" ? "text-flag" : "text-ink2"}`}>
                  <span className="w-[68px] shrink-0 font-semibold text-ink">{STEP[p.step]}</span>
                  <span className="min-w-0">{p.value && <strong className="mr-1.5 text-ink tabular-nums">{p.value}</strong>}
                    {p.claim_id && <span className="mr-1.5 font-mono text-[11px] text-blue">[{p.claim_id}]</span>}{p.text}</span>
                </li>)}
              </ol>
            </div>
          </details>)}
        </div>
      )}
    </article>
  );
}

function RedLines({ lines }: { lines: Card["red_lines"] }) {
  const items = lines.filter((l) => l.kind !== "phrase");
  const phrases = lines.filter((l) => l.kind === "phrase");
  return (
    <article aria-labelledby="brief-red-lines" className="rounded-2xl border-2 border-flag-edge bg-flag-soft p-4 md:col-span-2">
      <h3 id="brief-red-lines" className="mb-2 flex items-center gap-2 text-[14px] font-bold text-flag">
        <ShieldAlert className="h-4 w-4" aria-hidden="true" />Vùng cấm — không hứa, không cam kết</h3>
      {items.length > 0 && <ul className="flex flex-col gap-1.5">
        {items.map((l) => <li key={`${l.kind}:${l.claim_id ?? l.node_id}:${l.text}`} className="text-[13px] leading-[1.5] text-ink">
          {l.claim_id && <span className="mr-1.5 font-mono text-[11px] text-flag">[{l.claim_id}]</span>}
          {l.kind === "claim" ? `Không hứa: ${l.text}` : l.text}</li>)}
      </ul>}
      {phrases.length > 0 && <ul aria-label="Cụm từ cấm hứa" className="mt-2 flex flex-wrap gap-1.5">
        {phrases.map((l) => <li key={l.text} className="rounded-md border border-flag-edge bg-paper px-2 py-0.5 text-[12px] text-flag">«{l.text}»</li>)}
      </ul>}
      <p className="mt-2 text-[12px] leading-[1.5] text-ink2">{CONSEQUENCE}</p>
    </article>
  );
}

function Pocket({ card, error, onClose }: { card?: Card; error?: string; onClose?: () => void }) {
  const lines = card?.red_lines ?? [];
  return (
    <aside className="call-pocket" aria-label="Tờ phao ghim">
      <div className="call-pocket-heading"><h2>Tờ phao</h2>
        <button type="button" aria-label="Ẩn tờ phao" onClick={onClose}>×</button></div>
      {error ? <p role="alert">{error}</p> : !card ? <p role="status">Đang tải tài liệu hỗ trợ…</p> : <>
        <section aria-label="Con số sống còn">
          <h3>Con số sống còn</h3>
          <ul className="call-pocket-numbers">
            {card.must_remember_numbers.map((n) => <li key={n.claim_id} title={n.claim_text}>
              <span>{n.label}</span><small>[{n.claim_id}]</small><strong>{n.value}</strong></li>)}
          </ul>
        </section>
        <section aria-label="Vùng cấm" className="call-pocket-red">
          <h3>Vùng cấm</h3>
          <ul>{lines.filter((l) => l.kind !== "phrase").map((l) => <li key={`${l.kind}:${l.claim_id ?? l.node_id}:${l.text}`}>
            {l.kind === "claim" ? `Không hứa: ${l.text}` : l.text}</li>)}</ul>
          <p>Cấm nói: {lines.filter((l) => l.kind === "phrase").map((l) => `«${l.text}»`).join(", ")}</p>
        </section>
      </>}
    </aside>
  );
}
