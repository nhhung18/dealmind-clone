"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Badge, EmptyState, Meter, Toolbar } from "../kit";
import { LoadError } from "../admin/form";
import { DIFFICULTY } from "@/lib/admin";
import { labelsFor, weakestAxis, type Axes } from "@/lib/axes";
import type { TraineeCatalog } from "@/lib/trainee";
import { usePagination } from "@/lib/use-pagination";

export default function ScenarioPicker({
  catalog,
  lastAxes,
  loadError,
}: {
  catalog: TraineeCatalog | null;
  lastAxes: Axes | null;
  loadError?: string;
}) {
  const [q, setQ] = useState("");
  const AXIS_LABEL = labelsFor(Object.fromEntries((catalog?.rubric?.axes ?? []).map((a) => [a.axis_key, a.label])));
  const [f, setF] = useState("all");
  const cards = useMemo(() => catalog?.personas ?? [], [catalog]);
  const assignments = catalog?.assignments ?? [];

  const filters = useMemo(() => {
    const projects = [...new Map(cards.filter((c) => c.project_id).map((c) => [c.project_id as string, c.project_name ?? ""])).entries()];
    return [
      { value: "all", label: "Tất cả" },
      { value: "rec", label: "Đề xuất cho bạn" },
      { value: "new", label: "Chưa thử" },
      ...projects.map(([value, label]) => ({ value, label })),
    ];
  }, [cards]);

  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return cards.filter((c) => {
      if (f === "rec" && !c.recommended) return false;
      if (f === "new" && c.attempts > 0) return false;
      if (f !== "all" && f !== "rec" && f !== "new" && c.project_id !== f) return false;
      if (!needle) return true;
      return [c.name, c.description, c.primary_objection ?? ""].some((s) => s.toLowerCase().includes(needle));
    });
  }, [cards, q, f]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows, 12);
  useEffect(() => { reset(); }, [rows, reset]);

  const weak = lastAxes ? weakestAxis(lastAxes) : null;

  return (
    <PageShell
      title="Kho kịch bản"
      desc="Chọn kiểu khách bạn muốn đối mặt. Ưu tiên kịch bản trưởng nhóm giao và kiểu khách ép đúng vào trục bạn đang yếu, thay vì chọn cái dễ."
    >
      <LoadError message={loadError} />

      {(weak || assignments.length > 0) && (
        <section className="mb-5 rounded-xl border border-blue-edge bg-blue-soft p-4.5">
          <h2 className="mb-1.5 text-[14px] font-bold text-ink">Nên luyện gì hôm nay</h2>
          {weak && lastAxes && (
            <p className="max-w-[78ch] text-[14px] leading-[1.6] text-ink2">
              Ở phiên gần nhất, trục thấp nhất của bạn là{" "}
              <b className="font-semibold">
                {AXIS_LABEL[weak].toLowerCase()}, {lastAxes[weak]} điểm
              </b>
              . Luyện cái dễ thì điểm trung bình đẹp lên nhưng trục yếu vẫn nằm im.
            </p>
          )}
          {assignments.length > 0 && (
            <ul className="mt-2 flex list-none flex-col gap-1.5">
              {assignments.map((a) => (
                <li key={a.id} className="text-[14px] leading-[1.5] text-ink2">
                  <b className="font-semibold text-ink">{a.assigned_by_name}</b> giao «{a.scenario_name}» ({a.project_name}):{" "}
                  {a.done_sessions}/{a.target_sessions} phiên{a.overdue ? " · quá hạn" : ""} — {a.reason}
                  <Link className="ml-2 text-blue hover:underline" href={{ pathname: "/trainee/phong-luyen", query: { project: a.project_id, assignment: a.id } }}>Luyện bài này</Link>
                  <Link className="ml-2 text-blue hover:underline" href={{ pathname: "/trainee/phong-goi", query: { project: a.project_id, assignment: a.id } }}>Gọi theo bài này</Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <Toolbar>
        <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tên khách hoặc phản đối" />
        <FilterChips label="Lọc kịch bản" options={filters} value={f} onChange={setF} />
        <span className="ml-auto font-mono text-[14px] text-muted">
          {rows.length}/{cards.length} kịch bản
        </span>
      </Toolbar>

      {rows.length === 0 ? (
        <EmptyState
          title={cards.length === 0 ? "Chưa có kiểu khách nào" : "Không có kịch bản nào khớp"}
          desc={cards.length === 0 ? "Quản trị chưa bật chân dung khách nào." : `Thử tìm theo phản đối, ví dụ "giá", "pháp lý" hoặc "đối thủ".`}
        />
      ) : (
        <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-3">
          {paged.map((c) => {
            const d = DIFFICULTY[c.difficulty];
            return (
              <article key={c.id} className={`card flex flex-col p-4.5 ${c.recommended ? "border-blue-edge" : ""}`}>
                {c.recommended && (
                  <p className="mb-2.5 flex items-center gap-1.5 font-mono text-[11.5px] font-bold tracking-[0.1em] uppercase text-blue">
                    <span aria-hidden="true">★</span> Đề xuất
                  </p>
                )}
                <div className="mb-2.5 flex items-start justify-between gap-3">
                  <h3 className="font-display text-[16.5px] leading-snug font-bold">{c.name}</h3>
                  <Badge tone={d.tone}>{d.label}</Badge>
                </div>
                <p className="mb-3 font-mono text-[14px] text-muted">{c.project_name ?? "Mọi dự án"}</p>
                <p className="mb-3 line-clamp-3 text-[14px] leading-[1.5] text-ink2">{c.description}</p>
                {c.primary_objection && (
                  <p className="mb-3 text-[14px] leading-[1.45] text-muted">
                    Phản đối chính: <span className="text-ink2">{c.primary_objection}</span>
                  </p>
                )}
                {c.recommended && <p className="mb-3 text-[14px] leading-[1.45] text-blue">{c.recommended}</p>}

                <div className="mt-auto border-t border-line-soft pt-3">
                  {c.best !== null ? (
                    <>
                      <div className="mb-1.5 flex items-baseline justify-between gap-3">
                        <span className="font-mono text-[14px] text-muted">Điểm cao nhất của bạn · {c.attempts} lần thử</span>
                        <span className="font-mono text-[14px] font-semibold tabular-nums text-ink">{c.best}</span>
                      </div>
                      <Meter value={c.best} tone={c.best >= 75 ? "good" : c.best >= 65 ? "blue" : "warn"} />
                    </>
                  ) : (
                    <p className="font-mono text-[14px] text-muted">
                      {c.attempts > 0 ? `${c.attempts} lần thử, chưa có điểm` : "Bạn chưa thử lần nào"}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <Link
                      href="/trainee/phong-goi"
                      className="flex flex-1 items-center justify-center rounded-lg bg-blue px-3 py-2 text-[14px] font-semibold text-white no-underline transition-colors hover:bg-blue-hi"
                    >
                      Gọi thử
                    </Link>
                    <Link
                      href={{
                        pathname: "/trainee/phong-luyen",
                        query: {
                          persona: c.id,
                          ...(c.project_id ? { project: c.project_id } : {}),
                        },
                      }}
                      className="flex flex-1 items-center justify-center rounded-lg border border-line bg-paper px-3 py-2 text-[14px] font-semibold text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
                    >
                      Nhắn thử
                    </Link>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={12} onPageChange={setPage} />
    </PageShell>
  );
}
