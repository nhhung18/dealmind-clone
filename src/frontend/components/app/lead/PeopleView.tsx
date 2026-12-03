"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Avatar, Badge, Dot, EmptyState, TableWrap, Td, Th, Toolbar } from "../kit";
import { StatTile } from "../ui";
import { LoadError } from "../admin/form";
import { labelsFor, weakestAxis } from "@/lib/axes";
import { type LeadMember, type LeadTeam, MEMBER_STATUS } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

const FILTERS = [
  { value: "all", label: "Tất cả" },
  { value: "attention", label: "Cần để ý" },
  { value: "new", label: "Dưới 3 tháng" },
  { value: "certified", label: "Đã đủ chứng nhận" },
];

function isFullyCertified(m: LeadMember, projectCount: number): boolean {
  return projectCount > 0 && m.certified.length >= projectCount;
}

export default function PeopleView({
  team,
  loadError,
}: {
  team: LeadTeam | null;
  loadError?: string;
}) {
  const people = useMemo(() => team?.members ?? [], [team]);
  const [q, setQ] = useState("");
  const [filter, setFilter] = useState("all");

  const passMark = team?.pass_mark ?? 65;
  const AXIS_SHORT = labelsFor(team?.axis_labels);
  const projectCount = team?.selling_projects.length ?? 0;

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return people.filter((m) => {
      const total = m.score ?? 0;
      if (filter === "attention" && total >= passMark && m.status === "active") return false;
      if (filter === "new" && m.months >= 3) return false;
      if (filter === "certified" && !isFullyCertified(m, projectCount)) return false;
      if (!needle) return true;
      return m.full_name.toLowerCase().includes(needle) || m.email.toLowerCase().includes(needle);
    });
  }, [people, q, filter, passMark, projectCount]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows);
  useEffect(() => { reset(); }, [rows, reset]);

  const scores = people.map((m) => m.score).filter((s): s is number => s !== null);
  const teamAvg = scores.length
    ? Number((scores.reduce((a, b) => a + b, 0) / scores.length).toFixed(10))
    : 0;
  const attention = people.filter(
    (m) => (m.score ?? 0) < passMark || m.status !== "active",
  ).length;
  const certifiedCount = people.filter(
    (m) => isFullyCertified(m, projectCount),
  ).length;

  return (
    <>
      <PageShell
        title="Danh sách nhân sự"
        desc="Những người bạn đang kèm. Cột trục yếu nhất cho biết nên giao bài gì cho ai, thay vì giao đại cùng một kịch bản cho cả nhóm."
      >
        <LoadError message={loadError} />
        <p className="mb-5 text-sm text-muted">Tài khoản và cơ cấu nhóm do quản trị công ty quản lý. Bạn theo dõi nhân sự và giao bài luyện tại đây.</p>

        <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
          <StatTile label="Nhân sự" value={String(people.length)} hint="Trong nhóm của bạn" />
          <StatTile label="Điểm trung bình" value={String(teamAvg)} unit="/100" hint={`Ngưỡng đạt ${passMark}`} tone="blue" />
          <StatTile label="Cần để ý" value={String(attention)} hint="Dưới ngưỡng hoặc đã ngưng luyện" tone="warn" />
          <StatTile label="Đủ chứng nhận" value={`${certifiedCount}/${people.length}`} hint={`${projectCount} dự án đang mở bán`} />
        </div>

        <Toolbar tour="people-filters">
          <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tên hoặc email" />
          <FilterChips label="Lọc nhân sự" options={FILTERS} value={filter} onChange={setFilter} />
          <span className="ml-auto font-mono text-[14px] text-muted">
            {rows.length}/{people.length} người
          </span>
        </Toolbar>

        {rows.length === 0 ? (
          <EmptyState
            title={people.length ? "Không có ai khớp" : "Nhóm chưa có nhân sự"}
            desc={people.length ? "Thử bỏ bộ lọc, hoặc tìm bằng tên đầy đủ của nhân viên." : "Liên hệ quản trị công ty để cấp tài khoản và phân công nhóm."}
          />
        ) : (
          <TableWrap tour="people-table">
            <thead>
              <tr>
                <Th>Nhân sự</Th>
                <Th className="text-right">Điểm</Th>
                <Th>Trục yếu nhất</Th>
                <Th className="text-right">Phiên/tuần</Th>
                <Th className="text-right">Lỗi tin</Th>
                <Th>Chứng nhận</Th>
                <Th>Trạng thái</Th>
                <Th className="text-right">Thao tác</Th>
              </tr>
            </thead>
            <tbody>
              {paged.map((m) => {
                const total = m.score ?? 0;
                const weak = m.axes ? weakestAxis(m.axes) : null;
                const st = MEMBER_STATUS[m.status];
                return (
                  <tr key={m.id} className="transition-colors hover:bg-mist">
                    <Td>
                      <span className="flex items-center gap-2.5">
                        <Avatar name={m.full_name} />
                        <span className="min-w-0">
                          <span className="block text-[14px] font-semibold whitespace-nowrap text-ink">
                            {m.full_name}
                          </span>
                          <span className="block font-mono text-[14px] text-muted">
                            {m.months} tháng · {m.total_sessions} phiên
                          </span>
                        </span>
                      </span>
                    </Td>
                    <Td className="text-right">
                      <span className={`font-mono text-[14px] font-bold tabular-nums ${total >= passMark ? "text-ok" : "text-flag"}`}>
                        {m.score ?? "—"}
                      </span>
                    </Td>
                    <Td>
                      {m.axes && weak ? (
                        <span className="flex items-center gap-2 whitespace-nowrap">
                          <Badge tone={(m.axes[weak] ?? 100) < 50 ? "warn" : "plain"}>
                            {AXIS_SHORT[weak]}
                          </Badge>
                          <span className="font-mono text-[14px] tabular-nums text-muted">
                            {m.axes[weak]}
                          </span>
                        </span>
                      ) : (
                        <span className="font-mono text-[14px] text-muted">—</span>
                      )}
                    </Td>
                    <Td className={`text-right font-mono text-[14px] tabular-nums ${m.sessions_week === 0 ? "text-flag" : "text-ink2"}`}>
                      {m.sessions_week}
                    </Td>
                    <Td className={`text-right font-mono text-[14px] tabular-nums ${m.info_errors >= 2 ? "text-flag" : "text-muted"}`}>
                      {m.info_errors}
                    </Td>
                    <Td>
                      <span className="font-mono text-[14px] whitespace-nowrap text-ink2">
                        {m.certified.length}/{projectCount}
                      </span>
                    </Td>
                    <Td>
                      <span className="flex items-center gap-1.5 text-[14px] whitespace-nowrap text-ink2">
                        <Dot tone={st.tone} />
                        {st.label}
                      </span>
                    </Td>
                    <Td className="text-right">
                      <span className="flex items-center justify-end gap-2">
                        <Link
                          href={`/lead/giao-bai?trainee=${encodeURIComponent(m.id)}`}
                          className="rounded-lg border border-line bg-paper px-3 py-2 text-[14px] font-medium whitespace-nowrap text-ink2 no-underline transition-colors hover:border-blue hover:text-blue"
                        >
                          Giao bài
                        </Link>
                      </span>
                    </Td>
                  </tr>
                );
              })}
            </tbody>
          </TableWrap>
        )}
        <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={10} onPageChange={setPage} />
      </PageShell>

    </>
  );
}
