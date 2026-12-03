import type { ReactNode } from "react";

/** Khung chung cho mọi trang trong khu vực app: tiêu đề + vùng nội dung. */
export default function PageShell({
  title,
  desc,
  breadcrumb,
  aside,
  children,
}: {
  title: string;
  desc: string;
  breadcrumb?: { label: string; href?: string }[];
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <>
      <div className="mx-auto w-full max-w-[1600px] px-5 pt-6 pb-3 sm:px-8">
        <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-3">
          <div className="min-w-0" data-tour="page-title">
            <h1 className="font-display text-[clamp(20px,2.2vw,24px)] font-bold tracking-[-0.025em] text-ink">
              {title}
            </h1>
            <p className="mt-1 max-w-[80ch] text-[13.5px] leading-[1.55] text-muted">{desc}</p>
          </div>
          {aside && <div className="shrink-0" data-tour="page-actions">{aside}</div>}
        </div>
      </div>

      <div className="mx-auto w-full max-w-[1600px] px-5 pb-8 sm:px-8" data-tour="page-content">{children}</div>
    </>
  );
}

/** Nhãn cảnh báo số liệu chỉ để minh hoạ bố cục, không phải dữ liệu thật. */
export function SampleDataNotice() {
  return (
    <p className="mb-6 flex items-start gap-2.5 rounded-xl border border-dashed border-line bg-mist px-4 py-2.5 text-[13px] leading-[1.5] text-ink2">
      <svg
        viewBox="0 0 24 24"
        className="mt-px h-4 w-4 shrink-0 text-muted"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.9"
        aria-hidden="true"
      >
        <circle cx="12" cy="12" r="9" />
        <path d="M12 8h.01M11 12h1v4h1" strokeLinecap="round" />
      </svg>
      <span>
        <b className="font-semibold text-ink">Số liệu minh hoạ.</b> Dùng để xem bố cục
        màn hình, chưa nối vào dữ liệu thật.
      </span>
    </p>
  );
}
