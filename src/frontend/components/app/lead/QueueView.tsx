"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Badge, Dot, EmptyState, TableWrap, Td, Th, Toolbar } from "../kit";
import { StatTile } from "../ui";
import { BTN_PRIMARY, BTN_SECONDARY, Feedback, Flash, LoadError } from "../admin/form";
import { approveQueueItems } from "@/app/actions/lead";
import type { ActionResult } from "@/lib/admin-users";
import { BULK_REASONS, CHANNEL_LABEL, reasonMeta, since, type LeadQueue, type QueueReason } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

const FILTERS = [
  { value: "all", label: "Tất cả" },
  { value: "overdue", label: "Cần duyệt gấp" },
  { value: "appeal", label: "Có khiếu nại" },
  { value: "below_pass_mark", label: "Điểm dưới chuẩn" },
  { value: "borderline", label: "Sát ngưỡng" },
  { value: "flagged", label: "Gắn cờ" },
  { value: "sample", label: "Mẫu ngẫu nhiên" },
];

export default function QueueView({ queue, loadError, now }: { queue: LeadQueue | null; loadError?: string; now: number }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const filter = searchParams.get("filter") ?? "all";
  const q = searchParams.get("q") ?? "";
  const setFilter = (v: string) => {
    const p = new URLSearchParams(searchParams.toString());
    if (v === "all") p.delete("filter"); else p.set("filter", v);
    router.replace(`?${p.toString()}`, { scroll: false });
  };
  const setQ = (v: string) => {
    const p = new URLSearchParams(searchParams.toString());
    if (!v) p.delete("q"); else p.set("q", v);
    router.replace(`?${p.toString()}`, { scroll: false });
  };
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [flash, setFlash] = useState<string | null>(null);
  const [error, setError] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();

  const items = useMemo(() => queue?.items ?? [], [queue]);
  const passMark = queue?.pass_mark ?? 65;
  const meta = reasonMeta(passMark, queue?.margin ?? 7);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return items.filter((s) => {
      if (filter === "overdue" && !s.overdue) return false;
      if (filter === "appeal" && s.reason !== "appeal") return false;
      if (filter === "below_pass_mark" && s.total >= (s.pass_mark ?? passMark)) return false;
      if (filter !== "all" && filter !== "overdue" && filter !== "appeal" && filter !== "below_pass_mark" && s.reason !== filter) return false;
      if (!needle) return true;
      return (
        s.trainee_name.toLowerCase().includes(needle) ||
        s.scenario_name.toLowerCase().includes(needle) ||
        String(s.session_id).includes(needle)
      );
    });
  }, [items, q, filter, passMark]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows);
  useEffect(() => { reset(); }, [rows, reset]);

  const bulk = rows.filter((s) => BULK_REASONS.includes(s.reason));
  const overdue = items.filter((s) => s.overdue).length;
  const appeals = items.filter((s) => s.reason === "appeal").length;

  const approve = (ids: number[], msg: string) =>
    start(async () => {
      const r = await approveQueueItems(ids);
      setError(r.ok ? null : r);
      if (r.ok) setFlash(msg);
      setConfirmBulk(false);
    });

  return (
    <PageShell
      title="Thẩm định luyện tập"
      desc="Chỉ những phiên thật sự cần mắt người. Nếu danh sách này phình lên hàng chục phiên mỗi tuần thì ngưỡng đang đặt sai, không phải bạn làm chậm."
      aside={
        confirmBulk ? (
          <span className="flex flex-wrap items-center gap-2">
            <button type="button" disabled={pending} onClick={() => setConfirmBulk(false)} className={BTN_SECONDARY}>
              Huỷ
            </button>
            <button
              type="button"
              disabled={pending}
              onClick={() => approve(bulk.map((s) => s.id), `Đã giữ điểm máy cho ${bulk.length} phiên.`)}
              className={BTN_PRIMARY}
            >
              {pending ? "Đang duyệt…" : `Giữ điểm máy cho ${bulk.length} phiên`}
            </button>
          </span>
        ) : (
          <button type="button" disabled={bulk.length === 0 || !!loadError} onClick={() => setConfirmBulk(true)} className={BTN_PRIMARY}>
            Duyệt hàng loạt
          </button>
        )
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      {error && (
        <div className="mb-5">
          <Feedback result={error} />
        </div>
      )}
      {confirmBulk && (
        <p className="mb-5 rounded-lg border border-blue-edge bg-blue-soft px-4 py-2.5 text-[14px] leading-[1.55] text-ink2">
          Duyệt hàng loạt chỉ áp dụng cho {bulk.length} phiên <b className="font-semibold text-ink">sát ngưỡng hoặc mẫu ngẫu nhiên</b>{" "}
          đang hiện theo bộ lọc: giữ nguyên điểm máy và chốt điểm. Khiếu nại và gắn cờ luôn phải mở ra thẩm định.
        </p>
      )}

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4" data-tour="queue-stats">
        <StatTile label="Chờ bạn duyệt" value={String(items.length)} unit="phiên" hint={`Trên ${queue?.sessions_week ?? 0} phiên đội luyện 7 ngày qua`} tone="blue" />
        <StatTile label="Quá hạn" value={String(overdue)} hint="Quá hạn duyệt, điểm tạm sắp tự chốt" tone={overdue ? "warn" : "plain"} />
        <StatTile label="Khiếu nại" value={String(appeals)} hint="Sale không đồng ý với điểm" tone={appeals ? "warn" : "plain"} />
        <StatTile label="Bạn đã duyệt" value={String(queue?.reviewed_week ?? 0)} hint="Trong 7 ngày qua" tone="good" />
      </div>

      {queue && (
        <p className="mb-4 rounded-lg border border-line bg-mist px-4 py-2.5 text-[14px] leading-[1.55] text-ink2">
          Đội bạn luyện <b className="font-semibold text-ink">{queue.sessions_week} phiên</b> trong 7 ngày qua, đang có{" "}
          <b className="font-semibold text-ink">{items.length} phiên</b> chờ duyệt — phần còn lại điểm đã rõ nên hệ thống tự ghi nhận.
        </p>
      )}

      <Toolbar tour="queue-filters">
        <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tên sale, kịch bản hoặc mã phiên" />
        <FilterChips label="Lọc theo lý do" options={FILTERS} value={filter} onChange={setFilter} />
        <span className="ml-auto font-mono text-[14px] text-muted">
          {rows.length}/{items.length} phiên
        </span>
      </Toolbar>

      {rows.length === 0 ? (
        <EmptyState
          title={items.length === 0 ? "Không còn phiên nào chờ duyệt" : "Không còn phiên nào khớp"}
          desc={items.length === 0 ? "Bạn đã duyệt hết. Phiên mới sát ngưỡng, khiếu nại hoặc gắn cờ sẽ xuất hiện ở đây." : "Đổi bộ lọc để xem các phiên khác."}
        />
      ) : (
        <TableWrap tour="queue-list">
          <thead>
            <tr>
              <Th>Sale</Th>
              <Th>Kịch bản</Th>
              <Th className="text-right">Điểm quy đổi /100</Th>
              <Th className="text-right">Lỗi tin</Th>
              <Th>Vì sao cần bạn xem</Th>
              <Th>Chờ</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {paged.map((s) => {
              const r = meta[s.reason];
              const canQuickApprove = BULK_REASONS.includes(s.reason);
              return (
                <tr key={s.id} className={`transition-colors hover:bg-mist ${s.overdue ? "bg-flag-soft/40" : ""}`}>
                  <Td>
                    <span className="block text-[14px] font-semibold whitespace-nowrap text-ink">{s.trainee_name}</span>
                    <span className="block font-mono text-[14px] text-muted">
                      #{s.session_id} · {CHANNEL_LABEL[s.channel]}
                    </span>
                  </Td>
                  <Td>
                    <span className="block text-[14px] text-ink2">{s.scenario_name}</span>
                    <span className="block font-mono text-[14px] text-muted">{s.project_name}</span>
                  </Td>
                  <Td className="text-right">
                    <span className={`font-mono text-[14px] font-bold tabular-nums ${s.total >= (s.pass_mark ?? passMark) ? "text-ok" : "text-flag"}`}>
                      {s.total}
                    </span>
                    <span className="block text-[16px] text-muted">v{s.rubric_version ?? "—"} · đạt {s.pass_mark ?? passMark}</span>
                  </Td>
                  <Td className="text-right">
                    {s.info_errors > 0 ? (
                      <span className="font-mono text-[14px] font-semibold tabular-nums text-flag">{s.info_errors}</span>
                    ) : (
                      <span className="font-mono text-[14px] text-muted">—</span>
                    )}
                  </Td>
                  <Td>
                    <Badge tone={r.tone}>{r.label}</Badge>
                    {s.note && <span className="mt-1 block text-[14px] leading-[1.4] text-muted">{s.note}</span>}
                  </Td>
                  <Td>
                    <span className="flex items-center gap-1.5 font-mono text-[14px] whitespace-nowrap text-ink2">
                      <Dot tone={s.overdue ? "warn" : "muted"} />
                      {since(s.enqueued_at, now)}
                      {s.overdue && <span className="text-flag">· quá hạn</span>}
                    </span>
                  </Td>
                  <Td>
                    <span className="flex items-center justify-end gap-2">
                      <Link
                        href={`/lead/tham-dinh?session=${s.session_id}`}
                        className="rounded-lg border border-line bg-paper px-3 py-2 text-[14px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
                      >
                        Thẩm định
                      </Link>
                      {canQuickApprove && (
                        <button
                          type="button"
                          disabled={pending}
                          onClick={() => approve([s.id], `Đã giữ điểm máy ${s.total} cho phiên #${s.session_id} của ${s.trainee_name}.`)}
                          className={BTN_PRIMARY}
                          title="Giữ nguyên điểm máy và chốt điểm"
                        >
                          Duyệt
                        </button>
                      )}
                    </span>
                  </Td>
                </tr>
              );
            })}
          </tbody>
        </TableWrap>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />

      <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {(Object.keys(meta) as QueueReason[]).map((k) => (
          <div key={k} className="rounded-lg border border-line-soft bg-mist px-3.5 py-3">
            <p className="mb-1 text-[14px] font-semibold text-ink">{meta[k].label}</p>
            <p className="text-[14px] leading-[1.5] text-muted">{meta[k].why}</p>
          </div>
        ))}
      </div>
    </PageShell>
  );
}
