import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import { Badge, Dot, EmptyState } from "@/components/app/kit";
import { LoadError } from "@/components/app/admin/form";
import DocText from "@/components/app/trainee/DocText";
import MarkReadButton from "@/components/app/trainee/MarkReadButton";
import { docKindLabel, formatDate, formatDateTime } from "@/lib/admin";
import { pageGet } from "@/lib/page-data.server";
import type { StudyDocumentDetail } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Đọc tài liệu",
  robots: { index: false, follow: false },
};

const BACK =
  "rounded-lg border border-line px-3 py-2 text-[16px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue";

export default async function Page({ params }: { params: Promise<{ project: string; doc: string }> }) {
  const { project, doc } = await params;
  const { data: d, error } = await pageGet<StudyDocumentDetail>(
    `/api/v1/trainee/documents/${encodeURIComponent(decodeURIComponent(project))}/${encodeURIComponent(decodeURIComponent(doc))}`,
    "tài liệu này",
  );

  if (!d) {
    return (
      <PageShell title="Tài liệu sản phẩm" desc="Nguồn sự thật để hệ thống đối chiếu câu trả lời của bạn." breadcrumb={[{ label: "Tài liệu", href: "/trainee/tai-lieu" }, { label: "Chi tiết" }]} aside={<Link href="/trainee/tai-lieu" className={BACK}>← Kho tài liệu</Link>}>
        <LoadError message={error} />
        <EmptyState title="Không mở được tài liệu" desc="Tài liệu có thể đã hết hiệu lực hoặc bị gỡ khỏi kho." />
      </PageShell>
    );
  }

  return (
    <PageShell
      title={d.title}
      desc={d.summary ?? `${docKindLabel(d.kind, d.product_type)} · ${d.project_name}`}
      breadcrumb={[{ label: "Tài liệu", href: "/trainee/tai-lieu" }, { label: d.title }]}
      aside={<Link href="/trainee/tai-lieu" className={BACK}>← Kho tài liệu</Link>}
    >
      <div className="card mb-4 flex flex-wrap items-center gap-x-6 gap-y-3 px-4.5 py-3.5">
        {[
          ["Dự án", d.project_name],
          ["Loại", docKindLabel(d.kind, d.product_type)],
          ["Phiên bản", d.version],
          ["Hiệu lực", `${formatDate(d.effective_from)} – ${formatDate(d.effective_to)}`],
          ["Thời gian đọc", d.read_minutes ? `${d.read_minutes} phút` : "—"],
        ].map(([k, v]) => (
          <span key={k}>
            <span className="block font-mono text-[11.5px] tracking-[0.12em] uppercase text-muted">{k}</span>
            <span className="block text-[16px] font-medium text-ink">{v}</span>
          </span>
        ))}
        <span className="ml-auto flex items-center gap-3">
          {d.must_read && <Badge tone={d.read_at ? "muted" : "warn"}>Bắt buộc</Badge>}
          <span className="flex items-center gap-1.5 text-[16px] text-muted">
            <Dot tone={d.read_at ? "good" : "warn"} />
            {d.read_at ? `Đã đọc ${formatDateTime(d.read_at)}` : "Chưa đọc"}
          </span>
        </span>
      </div>

      <article className="card px-5 py-4.5">
        {d.content ? <DocText text={d.content} /> : <p className="text-[16px] text-muted">Tài liệu chưa có nội dung đã lập chỉ mục.</p>}
      </article>

      <div className="mt-4 flex flex-wrap items-start justify-between gap-3">
        <p className="max-w-[60ch] text-[16px] leading-[1.55] text-muted">
          Đọc xong thì đánh dấu — tài liệu bắt buộc đã đọc là một trong bốn điều kiện chứng nhận dự án.
        </p>
        <MarkReadButton projectId={d.project_id} documentId={d.id} read={!!d.read_at} />
      </div>
    </PageShell>
  );
}
