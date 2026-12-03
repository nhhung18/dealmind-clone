"use client";

import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { Avatar, Badge, Dot, EmptyState, Meter } from "../kit";
import { StatTile } from "../ui";
import { BTN_PRIMARY, BTN_SECONDARY, ConfirmDelete, Feedback, Flash, LoadError } from "../admin/form";
import { grantCertification, revokeCertification } from "@/app/actions/lead";
import type { ActionResult } from "@/lib/admin-users";
import type { CertificationStatus, LeadCertifications } from "@/lib/lead";
import { usePagination } from "@/lib/use-pagination";

function missing(c: CertificationStatus, passMark: number, required: number): string[] {
  const out: string[] = [];
  if (!c.score_ok) {
    out.push(
      c.sessions_counted < required
        ? `mới ${c.sessions_counted}/${required} phiên`
        : `điểm TB ${c.avg_score} dưới ngưỡng ${passMark}`,
    );
  }
  if (c.sessions_counted > 0 && !c.no_info_errors) out.push("còn lỗi thông tin");
  if (c.sessions_counted > 0 && !c.reviewed) out.push("chưa phiên nào được duyệt");
  if (!c.docs_ok) out.push(`đọc ${c.docs_read}/${c.docs_required} tài liệu bắt buộc`);
  return out;
}

/** Báo cáo CSV tạo ngay trên trình duyệt từ dữ liệu đang hiển thị. */
function downloadCsv(data: LeadCertifications) {
  const head = ["Nhân sự", ...data.projects.map((p) => p.name)];
  const lines = data.members.map((m) => [
    m.full_name,
    ...m.projects.map((c) => (c.certified ? "Đã cấp" : c.eligible ? "Đủ điều kiện" : "Chưa đạt")),
  ]);
  const csv = [head, ...lines].map((r) => r.map((v) => `"${v.replace(/"/g, '""')}"`).join(",")).join("\r\n");
  const url = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "tien-do-chung-nhan.csv" });
  a.click();
  URL.revokeObjectURL(url);
}

export default function CertificationsView({ data, loadError }: { data: LeadCertifications | null; loadError?: string }) {
  const [flash, setFlash] = useState<string | null>(null);
  const [error, setError] = useState<ActionResult | null>(null);
  const [armed, setArmed] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const projects = data?.projects ?? [];
  const members = data?.members ?? [];
  const passMark = data?.pass_mark ?? 65;
  const required = data?.sessions_required ?? 3;
  const name = (pid: string) => projects.find((p) => p.id === pid)?.name ?? pid;
  const certifiedCount = (m: (typeof members)[number]) => m.projects.filter((c) => c.certified).length;

  const act = (action: () => Promise<ActionResult>, msg: string) =>
    start(async () => {
      const r = await action();
      setError(r.ok ? null : r);
      if (r.ok) setFlash(msg);
      setArmed(null);
    });

  const criteria = [
    { label: `Điểm trung bình từ ${passMark} trở lên`, detail: `Tính trên ${required} phiên gần nhất của dự án đó.` },
    { label: "Không có lỗi thông tin", detail: `Ở cả ${required} phiên được tính.` },
    { label: "Được người duyệt", detail: "Ít nhất một phiên đã qua tay trưởng nhóm." },
    { label: "Đã đọc tài liệu bắt buộc", detail: "Mọi tài liệu đánh dấu «bắt buộc đọc» của dự án." },
  ];

  const sorted = [...members].sort((a, b) => certifiedCount(b) - certifiedCount(a) || a.full_name.localeCompare(b.full_name));
  const { page, totalPages, paged: pagedSorted, setPage } = usePagination(sorted);

  return (
    <PageShell
      title="Tiến độ chứng nhận"
      desc="Ai đã đủ điều kiện nhận lead của từng dự án. Đây là cổng chắn cuối trước khi nhân viên gặp khách thật."
      aside={
        <button type="button" disabled={!data} onClick={() => data && downloadCsv(data)} className={BTN_SECONDARY}>
          Xuất báo cáo CSV
        </button>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      {error && (
        <div className="mb-5">
          <Feedback result={error} />
        </div>
      )}

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {projects.slice(0, 3).map((p) => {
          const done = members.filter((m) => m.projects.some((c) => c.project_id === p.id && c.certified)).length;
          return (
            <StatTile key={p.id} label={p.name} value={`${done}/${members.length}`} hint="Đã đạt chứng nhận" tone={done >= members.length / 2 ? "blue" : "warn"} />
          );
        })}
        <StatTile
          label="Chưa đạt dự án nào"
          value={String(members.filter((m) => certifiedCount(m) === 0).length)}
          hint="Chưa nên cho ra hiện trường"
          tone="warn"
        />
      </div>

      <section className="card mb-5 overflow-hidden" data-tour="lead-cert-conditions">
        <div className="border-b border-line-soft bg-mist px-4.5 py-3">
          <h2 className="mb-1 text-[14px] font-bold">Điều kiện đạt chứng nhận</h2>
          <p className="text-[14px] leading-[1.5] text-muted">Cả bốn điều kiện phải cùng đạt thì mới cấp được.</p>
        </div>
        <ul className="grid list-none gap-x-6 gap-y-3 p-4.5 sm:grid-cols-2">
          {criteria.map((c) => (
            <li key={c.label}>
              <span className="block text-[14px] font-semibold text-ink">{c.label}</span>
              <span className="block text-[14px] leading-[1.5] text-muted">{c.detail}</span>
            </li>
          ))}
        </ul>
      </section>

      <h2 className="mb-3 text-[14px] font-bold">Từng nhân sự</h2>
      {members.length === 0 ? (
        <EmptyState title="Chưa có ai trong nhóm" desc="Bạn chưa phụ trách nhóm nào, hoặc nhóm chưa có sale." />
      ) : (
        <div className="flex flex-col gap-2.5">
          {pagedSorted.map((m) => {
            const count = certifiedCount(m);
            return (
              <article key={m.id} className="card p-4">
                <div className="flex flex-wrap items-center gap-3">
                  <Avatar name={m.full_name} />
                  <span className="min-w-0">
                    <span className="block text-[14px] font-semibold text-ink">{m.full_name}</span>
                    <span className="block font-mono text-[14px] text-muted">{m.months} tháng</span>
                  </span>
                  <span className="ml-auto w-40">
                    <span className="mb-1 block text-right font-mono text-[14px] tabular-nums text-ink2">
                      {count}/{projects.length} dự án
                    </span>
                    <Meter value={count} max={Math.max(1, projects.length)} tone={count === projects.length ? "good" : "warn"} />
                  </span>
                </div>

                <ul className="mt-3 flex list-none flex-col gap-2 border-t border-line-soft pt-3">
                  {m.projects.map((c) => {
                    const key = `${m.id}/${c.project_id}`;
                    const gaps = missing(c, passMark, required);
                    return (
                      <li key={c.project_id} className="flex flex-wrap items-center gap-2 text-[14px] leading-[1.5]">
                        <span className="flex items-center gap-1.5">
                          <Dot tone={c.certified ? "good" : c.eligible ? "blue" : "muted"} />
                          <Badge tone={c.certified ? "good" : "plain"}>{name(c.project_id)}</Badge>
                        </span>
                        <span className="min-w-0 flex-1 text-muted">
                          {c.certified
                            ? `Đã cấp${c.certified_by_name ? ` bởi ${c.certified_by_name}` : " tự động"}`
                            : c.eligible
                              ? `Đủ điều kiện · điểm TB ${c.avg_score}`
                              : gaps.join(" · ")}
                        </span>
                        {c.certified ? (
                          <ConfirmDelete
                            label="Thu hồi"
                            confirmLabel="Xác nhận thu hồi"
                            pending={pending}
                            armed={armed === key}
                            onArm={() => setArmed(key)}
                            onConfirm={() => act(() => revokeCertification(m.id, c.project_id), `Đã thu hồi chứng nhận ${name(c.project_id)} của ${m.full_name}.`)}
                          />
                        ) : (
                          c.eligible &&
                          m.is_active && (
                            <button
                              type="button"
                              disabled={pending}
                              onClick={() => act(() => grantCertification(m.id, c.project_id), `Đã cấp chứng nhận ${name(c.project_id)} cho ${m.full_name}.`)}
                              className={BTN_PRIMARY}
                            >
                              Cấp chứng nhận
                            </button>
                          )
                        )}
                      </li>
                    );
                  })}
                </ul>
              </article>
            );
          })}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={sorted.length} pageSize={10} onPageChange={setPage} />
    </PageShell>
  );
}
