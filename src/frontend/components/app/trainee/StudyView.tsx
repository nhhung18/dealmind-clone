"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import PageShell from "../PageShell";
import { PaginationBar } from "../PaginationBar";
import { FilterChips, SearchBox } from "../Filters";
import { Badge, Dot, EmptyState, Meter, Toolbar } from "../kit";
import { StatTile } from "../ui";
import { LoadError } from "../admin/form";
import { docKindLabel } from "@/lib/admin";
import type { StudyDocument, StudyDocuments } from "@/lib/trainee";
import { usePagination } from "@/lib/use-pagination";

const docHref = (projectId: string, id: string) => `/trainee/tai-lieu/${encodeURIComponent(projectId)}/${encodeURIComponent(id)}`;

const PROMOTION_KEYWORDS = [
  "khuyến mãi",
  "khuyen mai",
  "ưu đãi",
  "uu dai",
  "chiết khấu",
  "chiet khau",
  "voucher",
  "quà tặng",
  "qua tang",
];

function isPromotionDoc(doc: StudyDocument): boolean {
  const text = `${doc.title} ${doc.summary ?? ""}`.toLowerCase();
  return PROMOTION_KEYWORDS.some((kw) => text.includes(kw));
}

type DocCategory = "all" | "legal" | "sales_policy" | "promotion" | "price_list" | "loan_policy" | "other";

const CATEGORY_ITEMS: { key: DocCategory; label: string; icon?: string }[] = [
  { key: "all", label: "Tất cả thể loại" },
  { key: "legal", label: "Pháp lý", icon: "⚖️" },
  { key: "sales_policy", label: "Chính sách bán hàng", icon: "📋" },
  { key: "promotion", label: "Chính sách khuyến mãi", icon: "🎁" },
  { key: "price_list", label: "Bảng hàng", icon: "🏷️" },
  { key: "loan_policy", label: "Chính sách vay", icon: "🏦" },
  { key: "other", label: "Quy trình & Khác", icon: "📄" },
];

export default function StudyView({ data, loadError }: { data: StudyDocuments | null; loadError?: string }) {
  const [q, setQ] = useState("");
  const [selectedProject, setSelectedProject] = useState("all");
  const [selectedCategory, setSelectedCategory] = useState<DocCategory>("all");
  const [selectedStatus, setSelectedStatus] = useState<"all" | "unread" | "must">("all");

  const docs = useMemo(() => data?.documents ?? [], [data]);

  // Danh sách dự án duy nhất từ dữ liệu backend
  const projects = useMemo(() => {
    const map = new Map<string, string>();
    for (const d of docs) {
      if (d.project_id && d.project_name) {
        map.set(d.project_id, d.project_name);
      }
    }
    return Array.from(map.entries()).map(([id, name]) => ({ id, name }));
  }, [docs]);

  // Tài liệu sau khi lọc theo dự án (dùng để đếm số lượng từng thể loại)
  const projectDocs = useMemo(() => {
    if (selectedProject === "all") return docs;
    return docs.filter((d) => d.project_id === selectedProject);
  }, [docs, selectedProject]);

  // Đếm số lượng tài liệu cho từng thể loại
  const categoryCounts = useMemo(() => {
    const counts: Record<DocCategory, number> = {
      all: projectDocs.length,
      legal: 0,
      sales_policy: 0,
      promotion: 0,
      price_list: 0,
      loan_policy: 0,
      other: 0,
    };
    for (const d of projectDocs) {
      if (isPromotionDoc(d)) {
        counts.promotion++;
      } else if (d.kind === "legal") {
        counts.legal++;
      } else if (d.kind === "sales_policy") {
        counts.sales_policy++;
      } else if (d.kind === "price_list") {
        counts.price_list++;
      } else if (d.kind === "loan_policy") {
        counts.loan_policy++;
      } else {
        counts.other++;
      }
    }
    return counts;
  }, [projectDocs]);

  // Bộ lọc tổng hợp cho bảng danh sách
  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return docs.filter((d) => {
      // 1. Lọc theo Dự án
      if (selectedProject !== "all" && d.project_id !== selectedProject) return false;

      // 2. Lọc theo Trạng thái đọc
      if (selectedStatus === "unread" && d.read_at) return false;
      if (selectedStatus === "must" && !d.must_read) return false;

      // 3. Lọc theo Thể loại tài liệu
      if (selectedCategory !== "all") {
        const isPromo = isPromotionDoc(d);
        if (selectedCategory === "promotion" && !isPromo) return false;
        if (selectedCategory === "legal" && (d.kind !== "legal" || isPromo)) return false;
        if (selectedCategory === "sales_policy" && (d.kind !== "sales_policy" || isPromo)) return false;
        if (selectedCategory === "price_list" && (d.kind !== "price_list" || isPromo)) return false;
        if (selectedCategory === "loan_policy" && (d.kind !== "loan_policy" || isPromo)) return false;
        if (selectedCategory === "other" && ((d.kind !== "other" && d.kind !== "process" && d.kind !== "reference") || isPromo)) {
          return false;
        }
      }

      // 4. Lọc theo từ khóa tìm kiếm
      if (!needle) return true;
      return (
        d.title.toLowerCase().includes(needle) ||
        (d.summary ?? "").toLowerCase().includes(needle) ||
        docKindLabel(d.kind, d.product_type).toLowerCase().includes(needle)
      );
    });
  }, [docs, q, selectedProject, selectedCategory, selectedStatus]);

  const { page, totalPages, paged, setPage, reset } = usePagination(rows, 12);
  useEffect(() => { reset(); }, [rows, reset]);

  const must = docs.filter((d) => d.must_read);
  const mustDone = must.filter((d) => d.read_at).length;
  const minutesLeft = docs.filter((d) => !d.read_at).reduce((n, d) => n + (d.read_minutes ?? 0), 0);
  const errors = data?.info_errors_30d ?? 0;

  const statusOptions = [
    { value: "all", label: "Tất cả trạng thái" },
    { value: "unread", label: "Chưa đọc" },
    { value: "must", label: "Bắt buộc" },
  ];

  return (
    <PageShell
      title="Tài liệu sản phẩm"
      desc="Đây là nguồn sự thật mà hệ thống dùng để đối chiếu câu trả lời của bạn. Nói khác tài liệu là bị gắn cờ, nên đọc trước khi luyện sẽ đỡ mất điểm oan."
    >
      <LoadError message={loadError} />

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile label="Tài liệu bắt buộc" value={`${mustDone}/${must.length}`} hint="Điều kiện để đạt chứng nhận" tone={mustDone === must.length ? "good" : "warn"} />
        <StatTile label="Đã đọc" value={`${docs.filter((d) => d.read_at).length}/${docs.length}`} hint="Trên tài liệu còn hiệu lực" tone="blue" />
        <StatTile label="Còn lại" value={String(minutesLeft)} unit="phút" hint="Ước tính thời gian đọc" />
        <StatTile label="Lỗi thông tin" value={String(errors)} hint="30 ngày qua, trong các phiên luyện" tone={errors ? "warn" : "good"} />
      </div>

      {/* {mustDone < must.length && (
        <div className="mb-5 rounded-xl border border-flag-edge bg-flag-soft p-4">
          <h2 className="mb-1.5 text-[14px] font-bold text-flag">Còn {must.length - mustDone} tài liệu bắt buộc chưa đọc</h2>
          <p className="mb-3 max-w-[76ch] text-[14px] leading-[1.55] text-ink2">
            Chứng nhận dự án yêu cầu đọc hết nhóm bắt buộc của dự án đó.
            {errors > 0 && ` Bạn đã nói sai thông tin ${errors} lần trong 30 ngày qua — phần lớn nằm đúng trong các tài liệu này.`}
          </p>
          <div className="mb-1.5 flex items-baseline justify-between gap-3">
            <span className="font-mono text-[14px] text-muted">Tiến độ bắt buộc</span>
            <span className="font-mono text-[14px] font-semibold tabular-nums text-ink">
              {mustDone}/{must.length}
            </span>
          </div>
          <Meter value={mustDone} max={Math.max(1, must.length)} tone="warn" />
        </div>
      )} */}

      {/* VÙNG BỘ LỌC ĐA CHIỀU */}
      <div className="mb-5 space-y-3" data-tour="docs-filters">
        {/* Tầng 1: Tìm kiếm + Dropdown Dự án + Lọc trạng thái */}
        <Toolbar>
          <SearchBox value={q} onChange={setQ} placeholder="Tìm theo tên hoặc nội dung tài liệu" />

          {/* Dropdown danh sách Dự án */}
          <div className="flex items-center gap-2">
            <label htmlFor="select-study-project" className="shrink-0 text-[14px] font-semibold text-ink2">
              Dự án:
            </label>
            <select
              id="select-study-project"
              value={selectedProject}
              onChange={(e) => setSelectedProject(e.target.value)}
              className="h-10 rounded-xl border border-line bg-paper px-3 text-[14px] font-semibold text-ink transition-colors hover:border-blue focus:border-blue focus:outline-none"
            >
              <option value="all">Tất cả dự án ({projects.length})</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          {/* Lọc trạng thái đọc */}
          <FilterChips
            label="Trạng thái đọc"
            options={statusOptions}
            value={selectedStatus}
            onChange={(val) => setSelectedStatus(val as "all" | "unread" | "must")}
          />

          <span className="ml-auto font-mono text-[14px] font-medium text-muted">
            {rows.length}/{docs.length} tài liệu
          </span>
        </Toolbar>

        {/* Tầng 2: Cụm Button chia theo Thể loại tài liệu */}
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-mist/60 p-2 sm:p-2.5">
          <span className="px-1 text-[13.5px] font-bold tracking-wide uppercase text-muted">
            Thể loại:
          </span>
          {CATEGORY_ITEMS.map((cat) => {
            const count = categoryCounts[cat.key];
            const active = selectedCategory === cat.key;
            return (
              <button
                key={cat.key}
                type="button"
                onClick={() => setSelectedCategory(cat.key)}
                aria-pressed={active}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-[14px] font-medium transition-all ${
                  active
                    ? "border-blue bg-blue font-semibold text-white shadow-xs"
                    : "border-line bg-paper text-ink hover:border-blue/40 hover:bg-paper"
                }`}
              >
                {cat.icon && <span aria-hidden="true">{cat.icon}</span>}
                <span>{cat.label}</span>
                <span
                  className={`rounded-full px-1.5 py-0.2 text-[11.5px] font-bold ${
                    active ? "bg-white/20 text-white" : "bg-mist text-muted"
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {rows.length === 0 ? (
        <EmptyState
          title={docs.length === 0 ? "Chưa có tài liệu nào" : "Không có tài liệu nào khớp"}
          desc={docs.length === 0 ? "Kho chưa có tài liệu còn hiệu lực cho dự án đang mở." : "Thử bỏ bộ lọc, hoặc tìm theo loại như “bảng hàng”, “pháp lý”."}
        />
      ) : (
        <div className="grid gap-3 md:grid-cols-2" data-tour="docs-list">
          {paged.map((d) => (
            <article key={`${d.project_id}/${d.id}`} className={`card flex flex-col p-4.5 ${!d.read_at && d.must_read ? "border-flag-edge" : ""}`}>
              <div className="mb-2 flex items-start justify-between gap-3">
                <h2 className="font-display text-[14px] leading-snug font-bold">{d.title}</h2>
                {d.must_read && <Badge tone={d.read_at ? "muted" : "warn"}>Bắt buộc</Badge>}
              </div>
              <p className="mb-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 font-mono text-[14px] text-muted">
                <span>{d.project_name}</span>
                <span aria-hidden="true">·</span>
                <span>{docKindLabel(d.kind, d.product_type)}</span>
                {d.read_minutes && (
                  <>
                    <span aria-hidden="true">·</span>
                    <span>{d.read_minutes} phút đọc</span>
                  </>
                )}
              </p>
              {d.summary && <p className="mb-4 text-[14px] leading-[1.55] text-ink2">{d.summary}</p>}
              <div className="mt-auto flex items-center justify-between gap-3 border-t border-line-soft pt-3">
                <span className="flex items-center gap-1.5 text-[14px] text-muted">
                  <Dot tone={d.read_at ? "good" : "warn"} />
                  {d.read_at ? "Đã đọc" : "Chưa đọc"}
                </span>
                <Link
                  href={docHref(d.project_id, d.id)}
                  className="rounded-lg border border-line bg-paper px-3 py-1.5 text-[14px] font-medium text-ink2 no-underline transition-colors hover:border-blue-edge hover:text-blue"
                >
                  {d.read_at ? "Đọc lại" : "Đọc ngay"}
                </Link>
              </div>
            </article>
          ))}
        </div>
      )}
      <PaginationBar page={page} totalPages={totalPages} total={rows.length} pageSize={12} onPageChange={setPage} />
    </PageShell>
  );
}
