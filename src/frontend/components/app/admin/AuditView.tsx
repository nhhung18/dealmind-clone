"use client";

import { useEffect, useMemo, useState } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Badge, EmptyState, TableWrap, Td, Th, Toolbar } from "../kit";
import type { Tone } from "../kit";
import { LoadError } from "./form";
import { formatDateTime, type AuditEntry, type AuditKind } from "@/lib/admin";
import { usePagination } from "@/lib/use-pagination";

const KIND_META: Record<AuditKind, { label: string; tone: Tone }> = {
  score: { label: "Sửa điểm", tone: "blue" },
  doc: { label: "Tài liệu", tone: "plain" },
  user: { label: "Người dùng", tone: "plain" },
  config: { label: "Cấu hình", tone: "warn" },
  appeal: { label: "Khiếu nại", tone: "warn" },
  scenario: { label: "Kịch bản", tone: "plain" },
};

const FILTERS = [
  { value: "all", label: "Tất cả" },
  ...(Object.keys(KIND_META) as AuditKind[]).map((k) => ({ value: k, label: KIND_META[k].label })),
];

export default function AuditView({ entries, limit, loadError }: { entries: AuditEntry[]; limit: number; loadError?: string }) {
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("all");

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return entries.filter((e) => {
      if (kind !== "all" && e.kind !== kind) return false;
      if (!needle) return true;
      return (
        (e.actor_name ?? "hệ thống").toLowerCase().includes(needle) ||
        e.target_id.toLowerCase().includes(needle) ||
        e.detail.toLowerCase().includes(needle)
      );
    });
  }, [entries, q, kind]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows);
  useEffect(() => { reset(); }, [rows, reset]);

  return (
    <PageShell
      title="Nhật ký hệ thống"
      desc="Ai đã làm gì với tài khoản, điểm số và cấu hình. Khi sale khiếu nại một điểm đã ảnh hưởng tới đánh giá của họ, đây là chỗ đối chiếu."
    >
      <LoadError message={loadError} />

      <p className="mb-4 rounded-lg border border-line bg-mist px-4 py-2.5 text-[14px] leading-[1.55] text-ink2">
        Nhật ký <b className="font-semibold text-ink">chỉ đọc</b> và không xoá được. Hiện {entries.length === limit ? `${limit} bản ghi gần nhất` : "toàn bộ bản ghi"}.
      </p>

      <Toolbar>
        <SearchBox value={q} onChange={setQ} placeholder="Tìm theo người, đối tượng hoặc nội dung" />
        <FilterChips label="Lọc theo loại thao tác" options={FILTERS} value={kind} onChange={setKind} />
        <span className="ml-auto font-mono text-[14px] text-muted">
          {rows.length}/{entries.length} bản ghi
        </span>
      </Toolbar>

      {rows.length === 0 ? (
        <EmptyState
          title={entries.length === 0 ? "Chưa có bản ghi nào" : "Không có bản ghi nào khớp"}
          desc={
            entries.length === 0
              ? "Thao tác ghi của quản trị (tài khoản, nhóm, dự án, tài liệu, cấu hình…) sẽ xuất hiện ở đây."
              : "Thử bỏ bộ lọc loại thao tác, hoặc tìm bằng tên người thực hiện."
          }
        />
      ) : (
        <TableWrap>
          <thead>
            <tr>
              <Th>Thời điểm</Th>
              <Th>Người thực hiện</Th>
              <Th>Loại</Th>
              <Th>Nội dung</Th>
            </tr>
          </thead>
          <tbody>
            {paged.map((e) => {
              const m = KIND_META[e.kind];
              return (
                <tr key={e.id} className="transition-colors hover:bg-mist">
                  <Td className="font-mono text-[14px] whitespace-nowrap tabular-nums text-ink">{formatDateTime(e.created_at)}</Td>
                  <Td className="text-[14px] whitespace-nowrap text-ink2">{e.actor_name ?? "Hệ thống"}</Td>
                  <Td>
                    <Badge tone={m.tone}>{m.label}</Badge>
                  </Td>
                  <Td className="text-[14px] leading-[1.5] text-muted">{e.detail}</Td>
                </tr>
              );
            })}
          </tbody>
        </TableWrap>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />
    </PageShell>
  );
}
