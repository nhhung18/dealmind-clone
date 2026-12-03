"use client";

import { useEffect, useState } from "react";
import DocText from "./trainee/DocText";
import { BTN_SECONDARY, Dialog } from "./admin/form";

type Loaded =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "pdf"; url: string; filename: string; size: number }
  | { status: "text"; text: string; filename: string; size: number; markdown: boolean };

/** Tên file từ `Content-Disposition` (ưu tiên `filename*` UTF-8 để giữ dấu tiếng Việt). */
function filenameOf(disposition: string | null): string {
  const star = disposition?.match(/filename\*=UTF-8''([^;]+)/i);
  if (star) {
    try {
      return decodeURIComponent(star[1]);
    } catch {
      /* rơi xuống tên ASCII */
    }
  }
  return disposition?.match(/filename="([^"]+)"/i)?.[1] ?? "";
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

const TAB = "rounded-md px-3 py-1 text-[14px] font-semibold transition-colors";

/**
 * Xem file gốc ngay trong portal, không phải tải về: PDF dùng trình xem PDF của trình duyệt
 * (zoom, chuyển trang, tìm kiếm), Markdown/TXT hiển thị thành văn bản có định dạng.
 * `src` là route proxy trả file `inline`; thêm `?download=1` để tải về.
 */
export default function FileViewer({ src, title, onClose }: { src: string; title: string; onClose: () => void }) {
  const [file, setFile] = useState<Loaded>({ status: "loading" });
  const [raw, setRaw] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | null = null;
    (async () => {
      try {
        const res = await fetch(src, { cache: "no-store", signal: controller.signal });
        if (!res.ok) {
          const detail = (await res.json().catch(() => null))?.detail;
          throw new Error(typeof detail === "string" ? detail : "Không mở được file gốc. Thử lại sau.");
        }
        const filename = filenameOf(res.headers.get("content-disposition"));
        const blob = await res.blob();
        if ((res.headers.get("content-type") ?? "").includes("pdf")) {
          // Blob URL: không tải file lần hai, trình xem PDF của trình duyệt đọc thẳng từ bộ nhớ.
          objectUrl = URL.createObjectURL(blob);
          setFile({ status: "pdf", url: objectUrl, filename, size: blob.size });
        } else {
          setFile({ status: "text", text: await blob.text(), filename, size: blob.size, markdown: /\.(md|markdown)$/i.test(filename) });
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          setFile({ status: "error", message: e instanceof Error ? e.message : "Không mở được file gốc." });
        }
      }
    })();
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [src]);

  const kind = file.status === "pdf" ? "PDF" : file.status === "text" ? (file.markdown ? "Markdown" : "Văn bản") : null;
  const download = `${src}${src.includes("?") ? "&" : "?"}download=1`;

  return (
    <Dialog
      title={title}
      onClose={onClose}
      full
      actions={
        <>
          <a href={src} target="_blank" rel="noopener" className={`${BTN_SECONDARY} hidden no-underline sm:inline-block`}>
            Mở tab mới
          </a>
          <a href={download} className={`${BTN_SECONDARY} no-underline`}>
            Tải về
          </a>
        </>
      }
    >
      {(file.status === "pdf" || file.status === "text") && (
        <div className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-2 border-b border-line-soft px-5 py-2.5 text-[14px] text-muted">
          <span className="rounded-full border border-line bg-paper px-2 py-0.5 font-mono text-[14px] font-semibold text-ink2">{kind}</span>
          {file.filename && <span className="min-w-0 truncate font-mono text-ink2">{file.filename}</span>}
          <span className="tabular-nums">{formatSize(file.size)}</span>
          {file.status === "text" && file.markdown && (
            <div role="tablist" aria-label="Cách hiển thị" className="ml-auto flex rounded-lg border border-line bg-paper p-0.5">
              <button type="button" role="tab" aria-selected={!raw} onClick={() => setRaw(false)}
                className={`${TAB} ${raw ? "text-muted hover:text-ink" : "bg-blue text-white"}`}>
                Định dạng
              </button>
              <button type="button" role="tab" aria-selected={raw} onClick={() => setRaw(true)}
                className={`${TAB} ${raw ? "bg-blue text-white" : "text-muted hover:text-ink"}`}>
                Văn bản gốc
              </button>
            </div>
          )}
        </div>
      )}

      <div className="relative min-h-0 flex-1 bg-mist">
        {file.status === "loading" && (
          <div role="status" className="absolute inset-0 overflow-hidden px-6 py-8"><div className="mx-auto max-w-[78ch]">
            <span className="sr-only">Đang mở file…</span>
            <div className="animate-pulse space-y-3 rounded-xl border border-line bg-paper p-8">
              <div className="h-6 w-1/2 rounded bg-mist" />
              {[92, 100, 84, 96, 70, 88, 60].map((w, i) => (
                <div key={i} className="h-3.5 rounded bg-mist" style={{ width: `${w}%` }} />
              ))}
            </div>
          </div></div>
        )}

        {file.status === "error" && (
          <div role="alert" className="absolute inset-0 grid place-items-center px-6 text-center">
            <div className="max-w-sm">
              <p className="mb-1.5 text-[14px] font-semibold text-ink">Không mở được file</p>
              <p className="mb-4 text-[14px] text-muted">{file.message}</p>
              <a href={download} className={`${BTN_SECONDARY} inline-block no-underline`}>Thử tải về</a>
            </div>
          </div>
        )}

        {file.status === "pdf" && (
          <iframe src={file.url} title={`Nội dung ${title}`} className="absolute inset-0 h-full w-full border-0 bg-paper" />
        )}

        {file.status === "text" && (
          <div className="absolute inset-0 overflow-y-auto px-4 py-6 sm:px-6">
            <article className="mx-auto max-w-[78ch] rounded-xl border border-line bg-paper px-6 py-7 shadow-sm sm:px-10 sm:py-9">
              {!file.text.trim() ? (
                <p className="text-[14px] text-muted">File không có nội dung.</p>
              ) : file.markdown && !raw ? (
                <DocText text={file.text} />
              ) : file.markdown ? (
                <pre className="font-mono text-[14px] leading-[1.7] whitespace-pre-wrap break-words text-ink2">{file.text}</pre>
              ) : (
                <div className="text-[14px] leading-[1.75] whitespace-pre-wrap break-words text-ink2">{file.text}</div>
              )}
            </article>
          </div>
        )}
      </div>
    </Dialog>
  );
}
