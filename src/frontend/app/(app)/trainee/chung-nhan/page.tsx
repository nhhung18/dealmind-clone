import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import { Badge, EmptyState, Meter } from "@/components/app/kit";
import { ConnectedStatGrid, StatCell, StatTile } from "@/components/app/ui";
import { LoadError } from "@/components/app/admin/form";
import { formatDate } from "@/lib/admin";
import { pageGet } from "@/lib/page-data.server";
import type { MyCertification, MyCertifications } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Chứng nhận dự án",
  robots: { index: false, follow: false },
};

type Criterion = {
  label: string;
  detail: string;
  ok: boolean;
  now: string;
  fix?: { label: string; href: string };
};

function criteriaFor(c: MyCertification, passMark: number, required: number): Criterion[] {
  return [
    {
      label: `Điểm trung bình từ ${passMark} trở lên`,
      detail: `Tính trên ${required} phiên gần nhất của dự án này.`,
      ok: c.score_ok,
      now:
        c.sessions_counted < required
          ? `Mới có ${c.sessions_counted}/${required} phiên được chấm`
          : `Trung bình ${required} phiên: ${c.avg_score}`,
      fix: { label: "Luyện thêm", href: "/trainee/kich-ban" },
    },
    {
      label: "Không còn lỗi thông tin",
      detail: `Ở cả ${required} phiên được tính.`,
      ok: c.no_info_errors,
      now: c.sessions_counted === 0 ? "Chưa có phiên nào" : c.no_info_errors ? "Không có lỗi" : "Còn lỗi thông tin trong các phiên được tính",
      fix: { label: "Xem báo cáo", href: "/trainee/bao-cao" },
    },
    {
      label: "Có phiên được trưởng nhóm duyệt",
      detail: "Ít nhất một phiên được tính phải qua tay người.",
      ok: c.reviewed,
      now: c.reviewed ? "Đã có phiên được duyệt" : "Chưa có phiên nào được duyệt",
    },
    {
      label: "Đọc hết tài liệu bắt buộc",
      detail: `${c.docs_required} tài liệu của dự án này.`,
      ok: c.docs_ok,
      now: `Đã đọc ${c.docs_read}/${c.docs_required}`,
      fix: c.docs_ok ? undefined : { label: "Đọc tiếp", href: "/trainee/tai-lieu" },
    },
  ];
}

export default async function Page() {
  const { data, error } = await pageGet<MyCertifications>("/api/v1/trainee/certifications", "tiến độ chứng nhận");
  const passMark = data?.pass_mark ?? 65;
  const required = data?.sessions_required ?? 3;
  const boards = (data?.projects ?? []).map((c) => {
    const cs = criteriaFor(c, passMark, required);
    return { project: c.project_name, cert: c, criteria: cs, done: cs.filter((x) => x.ok).length };
  });
  const totalDone = boards.filter((b) => b.cert.certified).length;
  const closest = boards.filter((b) => !b.cert.certified).sort((a, b) => b.done - a.done)[0];

  return (
    <PageShell
      title="Chứng nhận dự án"
      desc="Đạt chứng nhận là điều kiện để được nhận lead của dự án đó. Bốn điều kiện phải cùng đạt, không bù trừ cho nhau."
    >
      <LoadError message={error} />
      {boards.length === 0 && <EmptyState title="Chưa có dự án đang mở bán" desc="Chứng nhận áp dụng cho từng dự án đang mở bán." />}

      <div className="mb-5" data-tour="cert-summary">
        <ConnectedStatGrid cols={4}>
          <StatCell
            label="Dự án đã đạt"
            value={`${totalDone}/${boards.length}`}
            hint={totalDone ? "Được nhận lead các dự án đã đạt" : "Chưa được nhận lead dự án nào"}
            tone={totalDone ? "good" : "warn"}
          />
          {boards.slice(0, 2).map((b) => (
            <StatCell
              key={b.project}
              label={b.project}
              value={`${b.done}/${b.criteria.length}`}
              hint={b.cert.certified ? "Đã được cấp" : "Điều kiện đã đạt"}
              tone={b.cert.certified ? "good" : "blue"}
            />
          ))}
          <StatCell
            label="Gần nhất"
            value={closest ? closest.project.split(" ")[0] : "—"}
            hint={closest ? `Còn ${closest.criteria.length - closest.done} điều kiện nữa` : "Đã đạt mọi dự án"}
          />
        </ConnectedStatGrid>
      </div>

      <div className="flex flex-col gap-4" data-tour="cert-projects">
        {boards.map((b) => {
          const full = b.cert.certified;
          return (
            <section key={b.project} className="card overflow-hidden">
              <div className="flex flex-wrap items-center gap-3 border-b border-line-soft bg-mist px-4.5 py-3.5">
                <h2 className="font-display text-[17px] font-bold">{b.project}</h2>
                <Badge tone={full ? "good" : "warn"}>
                  {full
                    ? `Đã cấp${b.cert.certified_at ? ` ${formatDate(b.cert.certified_at)}` : ""}`
                    : b.cert.eligible
                      ? "Đủ điều kiện — chờ trưởng nhóm cấp"
                      : "Chưa đạt"}
                </Badge>
                <span className="ml-auto w-40">
                  <span className="mb-1 flex items-baseline justify-between gap-2">
                    <span className="font-mono text-[16px] text-muted">Tiến độ</span>
                    <span className="font-mono text-[16px] font-semibold tabular-nums text-ink">
                      {b.done}/{b.criteria.length}
                    </span>
                  </span>
                  <Meter
                    value={b.done}
                    max={b.criteria.length}
                    tone={full ? "good" : "warn"}
                  />
                </span>
              </div>

              <ul className="list-none">
                {b.criteria.map((c) => (
                  <li
                    key={c.label}
                    className="flex flex-wrap items-start gap-3 border-b border-line-soft px-4.5 py-3.5 last:border-b-0"
                  >
                    <span
                      aria-hidden="true"
                      className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border-2 ${
                        c.ok
                          ? "border-ok bg-ok text-white"
                          : "border-line bg-paper text-muted"
                      }`}
                    >
                      {c.ok ? (
                        <svg viewBox="0 0 16 16" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="3">
                          <path d="M3 8.5l3.5 3.5L13 4.5" strokeLinecap="round" strokeLinejoin="round" />
                        </svg>
                      ) : (
                        <span className="h-1.5 w-1.5 rounded-full bg-muted" />
                      )}
                    </span>

                    <span className="min-w-0 flex-1">
                      <span className="block text-[16px] font-semibold text-ink">
                        {c.label}
                      </span>
                      <span className="block text-[16px] leading-[1.5] text-muted">
                        {c.detail}
                      </span>
                      <span
                        className={`mt-1 block font-mono text-[16px] ${c.ok ? "text-ok" : "text-flag"}`}
                      >
                        {c.now}
                      </span>
                    </span>

                    {c.fix && !c.ok && (
                      <Link
                        href={c.fix.href}
                        className="shrink-0 rounded-lg border border-line bg-paper px-3 py-1.5 text-[16px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
                      >
                        {c.fix.label}
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>

      <p className="mt-5 rounded-lg border border-dashed border-line px-4 py-3 text-[16px] leading-[1.55] text-muted">
        Chứng nhận không phải để xếp hạng bạn với đồng nghiệp. Nó tồn tại để bạn không
        phải học nghề bằng cách nói sai với khách thật — sai ở đây thì làm lại, sai ngoài
        kia thì mất khách và có khi mất cả uy tín công ty.
      </p>
    </PageShell>
  );
}
