"use client";

import { useEffect, useId, useRef } from "react";
import type { ActionResult } from "@/lib/admin-users";
import { reportQuotaError } from "@/lib/quota";

/* Mảnh form và hộp thoại dùng chung cho các màn quản trị có thao tác ghi thật. */

export const INPUT =
  "w-full rounded-lg border border-line bg-paper px-3 py-2 text-[14px] text-ink placeholder:text-muted/70 focus:border-blue focus:ring-1 focus:ring-blue focus:outline-none disabled:bg-mist disabled:text-muted";
export const LABEL = "mb-1.5 block text-[13.5px] font-semibold text-ink";
export const BTN_PRIMARY =
  "app-btn-primary rounded-lg bg-blue px-4 py-2 text-[14px] font-semibold text-white transition-colors hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50";
export const BTN_SECONDARY =
  "app-btn-secondary rounded-lg border border-line bg-paper px-3.5 py-2 text-[13.5px] font-medium text-ink transition-colors hover:border-blue hover:text-ink disabled:cursor-not-allowed disabled:opacity-50";
export const BTN_DANGER =
  "rounded-lg border border-flag-edge bg-flag-soft px-3.5 py-2 text-[13.5px] font-semibold text-flag transition-colors hover:border-flag disabled:cursor-not-allowed disabled:opacity-50";
export const BTN_WARN =
  "rounded-lg border border-warn-edge bg-warn-soft px-3.5 py-2 text-[13.5px] font-semibold text-warn transition-colors hover:border-warn hover:text-warn-hi disabled:cursor-not-allowed disabled:opacity-50";
export const HINT = "text-[12.5px] leading-[1.5] text-muted";

export function Dialog({
  title,
  onClose,
  children,
  wide,
  full,
  actions,
  busy = false,
}: {
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  wide?: boolean;
  /** Gần toàn màn hình, nội dung tự giãn hết chiều cao (trình xem file). */
  full?: boolean;
  /** Nút thêm ở thanh tiêu đề, đứng trước nút «Đóng». */
  actions?: React.ReactNode;
  busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const el = ref.current;
    if (el && !el.open) el.showModal();
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onCancel={event => { if (busy) event.preventDefault(); }}
      className={`m-auto ${full ? "h-[min(90dvh,64rem)] w-[min(78rem,calc(100vw-2rem))] overflow-hidden open:flex open:flex-col" : wide ? "w-[min(46rem,calc(100vw-2rem))]" : "w-[min(32rem,calc(100vw-2rem))]"} rounded-2xl border border-line bg-paper p-0 text-ink shadow-card backdrop:bg-slab/50`}
    >
      <div className="sticky top-0 z-10 flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-line-soft bg-mist px-5 py-3.5">
        <h2 id={titleId} className="min-w-0 truncate text-[14px] font-bold text-ink">
          {title}
        </h2>
        <div className="flex items-center gap-2">
          {actions}
          <button type="button" disabled={busy} onClick={() => ref.current?.close()} className={BTN_SECONDARY}>
            Đóng
          </button>
        </div>
      </div>
      {children}
    </dialog>
  );
}

export function Feedback({ result }: { result: ActionResult | null }) {
  useEffect(() => {
    if (result && !result.ok) reportQuotaError(result.status, result.error);
  }, [result]);
  if (!result || result.ok) return null;
  return (
    <p role="alert" className="rounded-lg border border-flag-edge bg-flag-soft px-3 py-2 text-[12.5px] text-flag">
      {result.error}
    </p>
  );
}

export function TextField({
  label,
  hint,
  ...input
}: { label: string; hint?: string } & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        {label}
      </label>
      <input id={id} required className={INPUT} {...input} />
      {hint && <p className={`mt-1.5 ${HINT}`}>{hint}</p>}
    </div>
  );
}

export function TextAreaField({
  label,
  hint,
  ...input
}: { label: string; hint?: string } & React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        {label}
      </label>
      <textarea id={id} rows={3} className={`${INPUT} resize-y leading-[1.5]`} {...input} />
      {hint && <p className={`mt-1.5 ${HINT}`}>{hint}</p>}
    </div>
  );
}

export function SelectField<T extends string>({
  label,
  value,
  options,
  onChange,
  disabled,
  hint,
}: {
  label: string;
  value: T;
  options: { value: T; label: string }[];
  onChange: (v: T) => void;
  disabled?: boolean;
  hint?: string;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className={LABEL}>
        {label}
      </label>
      <select id={id} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value as T)} className={INPUT}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {hint && <p className={`mt-1.5 ${HINT}`}>{hint}</p>}
    </div>
  );
}

export function CheckField({
  label,
  checked,
  onChange,
  hint,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  hint?: string;
}) {
  const id = useId();
  return (
    <div className="flex items-start gap-2.5">
      <input
        id={id}
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 h-4 w-4 accent-blue"
      />
      <label htmlFor={id} className="text-[13px] leading-[1.45] text-ink">
        {label}
        {hint && <span className={`block ${HINT}`}>{hint}</span>}
      </label>
    </div>
  );
}

/** Lỗi tải dữ liệu từ backend (đầu trang). */
export function LoadError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p role="alert" className="mb-5 rounded-lg border border-flag-edge bg-flag-soft px-4 py-3 text-[13px] text-flag">
      {message}
    </p>
  );
}

/** Báo thao tác ghi đã thành công — chỉ hiện sau khi backend trả OK. */
export function Flash({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="status" className="mb-5 rounded-lg border border-ok-edge bg-ok-soft px-4 py-3 text-[13px] text-ink2">
      <b className="font-semibold text-ok">Xong.</b> {message}
    </p>
  );
}

/** Nút xoá hai bước: bấm lần đầu chỉ hỏi lại, tránh xoá nhầm. */
export function ConfirmDelete({
  label,
  confirmLabel,
  pending,
  armed,
  onArm,
  onConfirm,
}: {
  label: string;
  confirmLabel: string;
  pending: boolean;
  armed: boolean;
  onArm: () => void;
  onConfirm: () => void;
}) {
  return armed ? (
    <button type="button" disabled={pending} onClick={onConfirm} className={BTN_DANGER}>
      {pending ? "Đang xoá…" : confirmLabel}
    </button>
  ) : (
    <button type="button" disabled={pending} onClick={onArm} className={BTN_SECONDARY}>
      {label}
    </button>
  );
}
