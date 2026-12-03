"use client";

import { paginate } from "@/lib/use-pagination";

interface PaginationBarProps {
  page: number;
  totalPages: number;
  total: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

function pageRange(page: number, totalPages: number): (number | "...")[] {
  if (totalPages <= 5) return Array.from({ length: totalPages }, (_, i) => i + 1);
  const pages: (number | "...")[] = [];
  if (page <= 3) {
    pages.push(1, 2, 3, 4, "...", totalPages);
  } else if (page >= totalPages - 2) {
    pages.push(1, "...", totalPages - 3, totalPages - 2, totalPages - 1, totalPages);
  } else {
    pages.push(1, "...", page - 1, page, page + 1, "...", totalPages);
  }
  return pages;
}

export function PaginationBar({ page, totalPages, total, pageSize, onPageChange }: PaginationBarProps) {
  if (totalPages <= 1) return null;

  const { start, end } = paginate(total, pageSize, page);
  const displayStart = total === 0 ? 0 : start + 1;

  return (
    <nav
      aria-label="Phân trang"
      className="mt-4 flex flex-wrap items-center justify-between gap-3"
    >
      <span className="font-mono text-[13px] text-muted">
        Hiển thị {displayStart}–{end} / {total}
      </span>

      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={() => onPageChange(page - 1)}
          disabled={page === 1}
          aria-label="Trang trước"
          className="rounded-lg border border-line bg-paper px-3 py-1.5 text-[13px] font-medium text-ink2 transition-colors hover:border-blue hover:text-blue disabled:cursor-not-allowed disabled:opacity-40"
        >
          ‹
        </button>

        {pageRange(page, totalPages).map((p, i) =>
          p === "..." ? (
            <span key={`ellipsis-${i}`} className="px-1.5 text-[13px] text-muted select-none">
              …
            </span>
          ) : (
            <button
              key={p}
              type="button"
              onClick={() => onPageChange(p)}
              aria-label={`Trang ${p}`}
              aria-current={p === page ? "page" : undefined}
              className={`min-w-[32px] rounded-lg border px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
                p === page
                  ? "border-blue bg-blue text-white"
                  : "border-line bg-paper text-ink2 hover:border-blue hover:text-blue"
              }`}
            >
              {p}
            </button>
          )
        )}

        <button
          type="button"
          onClick={() => onPageChange(page + 1)}
          disabled={page === totalPages}
          aria-label="Trang sau"
          className="rounded-lg border border-line bg-paper px-3 py-1.5 text-[13px] font-medium text-ink2 transition-colors hover:border-blue hover:text-blue disabled:cursor-not-allowed disabled:opacity-40"
        >
          ›
        </button>
      </div>
    </nav>
  );
}
