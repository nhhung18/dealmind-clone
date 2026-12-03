"use client";

import Link from "next/link";
import { useId, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { BTN_PRIMARY, CheckField, Feedback, Flash, HINT, INPUT, LoadError, SelectField } from "./form";
import { updateSettings } from "@/app/actions/admin";
import { formatDateTime, type AdminSettings, type Sensitivity } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";

type NumberKey =
  | "max_session_minutes"
  | "max_sessions_per_day"
  | "max_turns_per_session"
  | "review_margin"
  | "review_sample_pct"
  | "review_due_days"
  | "min_citations_per_comment";

/** Giới hạn khớp `SettingsUpdate` ở backend. */
const NUMBER_FIELDS: Record<NumberKey, { label: string; desc: string; unit: string; min: number; max: number }> = {
  max_session_minutes: { label: "Thời lượng tối đa mỗi phiên", desc: "Hết giờ thì phiên tự kết thúc và vẫn được chấm.", unit: "phút", min: 1, max: 240 },
  max_sessions_per_day: { label: "Số phiên tối đa mỗi ngày", desc: "Tính trên mỗi sale, gồm cả phiên bỏ dở.", unit: "phiên", min: 1, max: 100 },
  max_turns_per_session: { label: "Số lượt tối đa trong phiên", desc: "Mỗi lượt là một lần sale nói và khách AI đáp.", unit: "lượt", min: 1, max: 500 },
  review_margin: { label: "Biên độ cần người duyệt", desc: "Phiên rơi trong khoảng ± này quanh ngưỡng đạt sẽ vào hàng đợi.", unit: "điểm", min: 0, max: 50 },
  review_sample_pct: { label: "Tỷ lệ lấy mẫu ngẫu nhiên", desc: "Phiên rõ ràng vẫn được lấy mẫu để đối chiếu định kỳ.", unit: "%", min: 0, max: 100 },
  review_due_days: { label: "Hạn duyệt", desc: "Quá hạn thì điểm tạm tự chuyển thành chính thức và ghi vào nhật ký.", unit: "ngày", min: 1, max: 90 },
  min_citations_per_comment: { label: "Số trích dẫn tối thiểu mỗi nhận xét", desc: "Nhận xét không dẫn được câu nào sẽ bị bỏ.", unit: "câu", min: 0, max: 10 },
};

const SENSITIVITY: { value: Sensitivity; label: string }[] = [
  { value: "low", label: "Thấp — chỉ báo lỗi rất rõ" },
  { value: "medium", label: "Trung bình — ít cảnh báo nhầm" },
  { value: "high", label: "Cao — bắt nhiều, dễ báo nhầm" },
];

/** Các thiết lập đã thiết kế nhưng chưa có cột lưu — hiện để admin biết, không giả vờ sửa được. */
const NOT_STORED = [
  { title: "Chống gian lận", items: ["Chặn can thiệp máy chấm", "Phát hiện nhồi từ khoá"] },
  { title: "Chi phí & vận hành", items: ["Trần chi phí mỗi tháng", "Cảnh báo khi gần chạm trần"] },
];

function NumberRow({
  field,
  value,
  onChange,
}: {
  field: NumberKey;
  value: string;
  onChange: (v: string) => void;
}) {
  const id = useId();
  const f = NUMBER_FIELDS[field];
  return (
    <div className="flex flex-col gap-2 border-b border-line-soft px-4.5 py-3.5 last:border-b-0 sm:flex-row sm:items-center sm:gap-6">
      <label htmlFor={id} className="min-w-0 flex-1">
        <span className="block text-[14px] font-semibold text-ink">{f.label}</span>
        <span className={`block ${HINT}`}>{f.desc}</span>
      </label>
      <span className="flex shrink-0 items-center gap-2">
        <input
          id={id}
          type="number"
          required
          min={f.min}
          max={f.max}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className={`${INPUT} w-24 text-right font-mono tabular-nums`}
        />
        <span className="w-10 text-[14px] text-muted">{f.unit}</span>
      </span>
    </div>
  );
}

function Group({ title, note, children }: { title: string; note: string; children: React.ReactNode }) {
  return (
    <section className="company-settings-group card overflow-hidden">
      <div className="border-b border-line-soft bg-mist px-4.5 py-3.5">
        <h2 className="mb-1 text-[14px] font-bold">{title}</h2>
        <p className="max-w-[70ch] text-[14px] leading-[1.5] text-muted">{note}</p>
      </div>
      {children}
    </section>
  );
}

export default function SettingsView({
  settings,
  passMark,
  loadError,
}: {
  settings: AdminSettings | null;
  passMark: number | null;
  loadError?: string;
}) {
  const initialNumbers = Object.fromEntries(
    (Object.keys(NUMBER_FIELDS) as NumberKey[]).map((k) => [k, settings ? String(settings[k]) : ""]),
  ) as Record<NumberKey, string>;
  const [numbers, setNumbers] = useState(initialNumbers);
  const [sensitivity, setSensitivity] = useState<Sensitivity>(settings?.factcheck_sensitivity ?? "medium");
  const [blockDocs, setBlockDocs] = useState(settings?.block_without_required_docs ?? false);
  const [hideRubric, setHideRubric] = useState(settings?.hide_rubric_from_trainee ?? false);
  const [result, setResult] = useState<ActionResult | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const num = (k: NumberKey) => <NumberRow field={k} value={numbers[k]} onChange={(v) => setNumbers((p) => ({ ...p, [k]: v }))} />;

  return (
    <PageShell
      title="Cấu hình chung"
      desc="Các thiết lập vận hành áp dụng cho toàn doanh nghiệp. Thay đổi ở đây ảnh hưởng ngay tới phiên luyện và khối lượng duyệt của trưởng nhóm."
    >
      <LoadError message={loadError} />
      <Flash message={flash} />

      {settings && (
        <form
          className="company-settings-form flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            // Chỉ gửi field đã đổi để nhật ký ghi đúng thứ admin chạm vào.
            const patch: Parameters<typeof updateSettings>[0] = {};
            for (const k of Object.keys(NUMBER_FIELDS) as NumberKey[]) {
              if (Number(numbers[k]) !== settings[k]) patch[k] = Number(numbers[k]);
            }
            if (sensitivity !== settings.factcheck_sensitivity) patch.factcheck_sensitivity = sensitivity;
            if (blockDocs !== settings.block_without_required_docs) patch.block_without_required_docs = blockDocs;
            if (hideRubric !== settings.hide_rubric_from_trainee) patch.hide_rubric_from_trainee = hideRubric;
            if (Object.keys(patch).length === 0) {
              setResult({ ok: false, error: "Chưa có thay đổi nào để lưu." });
              return;
            }
            start(async () => {
              const r = await updateSettings(patch);
              setResult(r);
              if (r.ok) setFlash(`Đã lưu ${Object.keys(patch).length} thay đổi cấu hình. Thay đổi được ghi vào nhật ký hệ thống.`);
            });
          }}
        >
          <Group title="Phiên luyện tập" note="Giới hạn để chi phí không trôi và để sale không cày phiên lấy số lượng.">
            {num("max_session_minutes")}
            {num("max_sessions_per_day")}
            {num("max_turns_per_session")}
          </Group>

          <Group
            title="Ngưỡng chấm & duyệt"
            note="Quyết định phiên nào tự ghi nhận, phiên nào phải có người xem. Đây là nút điều chỉnh khối lượng việc của trưởng nhóm."
          >
            <div className="flex flex-col gap-1 border-b border-line-soft px-4.5 py-3.5 sm:flex-row sm:items-center sm:gap-6">
              <span className="min-w-0 flex-1">
                <span className="block text-[14px] font-semibold text-ink">Ngưỡng đạt</span>
                <span className={`block ${HINT}`}>Thuộc khung đánh giá đang dùng — sửa ở màn Khung đánh giá.</span>
              </span>
              <Link href="/cong-ty/khung-danh-gia" className="shrink-0 font-mono text-[14px] font-semibold text-blue">
                {passMark === null ? "Chưa có khung" : `${passMark}/100`}
              </Link>
            </div>
            {num("review_margin")}
            {num("review_sample_pct")}
            {num("review_due_days")}
            <div className="border-b border-line-soft px-4.5 py-3.5">
              <CheckField
                label="Ẩn chi tiết khung đánh giá với sale"
                checked={hideRubric}
                onChange={setHideRubric}
                hint="Sale chỉ thấy tên trục và điểm, không thấy trọng số hay mô tả tiêu chí. Nhận xét từng câu vẫn hiện."
              />
            </div>
          </Group>

          <Group title="Kiểm chứng thông tin" note="Càng nhạy thì bắt được nhiều lỗi hơn nhưng cũng cảnh báo nhầm nhiều hơn.">
            <div className="grid gap-4 border-b border-line-soft px-4.5 py-3.5 sm:grid-cols-2">
              <SelectField label="Độ nhạy phát hiện nói sai" value={sensitivity} options={SENSITIVITY} onChange={setSensitivity} />
              <CheckField
                label="Chặn phiên khi thiếu tài liệu"
                checked={blockDocs}
                onChange={setBlockDocs}
                hint="Không cho luyện dự án chưa đủ bốn loại tài liệu bắt buộc."
              />
            </div>
            {num("min_citations_per_comment")}
          </Group>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className={HINT}>
              {settings.updated_at
                ? `Sửa lần cuối ${formatDateTime(settings.updated_at)}${settings.updated_by_name ? ` bởi ${settings.updated_by_name}` : ""}.`
                : "Đang dùng giá trị mặc định — chưa ai lưu cấu hình."}
            </p>
            <button type="submit" disabled={pending} className={BTN_PRIMARY}>
              {pending ? "Đang lưu…" : "Lưu cấu hình"}
            </button>
          </div>
          <Feedback result={result} />
        </form>
      )}

      {settings && (
        <div className="mt-5">
          <Group
            title="Lưu trữ dữ liệu"
            note="Do quản trị nền tảng đặt theo hợp đồng của công ty; liên hệ quản trị nền tảng để thay đổi. Dữ liệu quá hạn bị xóa khi nền tảng chạy bảo trì."
          >
            {[
              ["Ghi âm cuộc gọi", settings.audio_retention_days],
              ["Phiên luyện và bản ghi hội thoại", settings.data_retention_days],
            ].map(([label, days]) => (
              <div key={label as string} className="flex items-center justify-between gap-4 border-b border-line-soft px-4.5 py-3 last:border-b-0">
                <span className="text-[13.5px] font-semibold text-ink">{label}</span>
                <span className="shrink-0 font-mono text-[13px] text-ink2">
                  {days === null ? "Không tự xóa" : `Giữ ${days} ngày`}
                </span>
              </div>
            ))}
          </Group>
        </div>
      )}

      <section className="mt-5 rounded-lg border border-dashed border-line px-4 py-3">
        <h2 className="mb-1.5 text-[14px] font-bold text-ink2">Chưa cấu hình được ở đây</h2>
        <p className={`mb-2 ${HINT}`}>Đã thiết kế nhưng hệ thống chưa có chỗ lưu, nên chưa bật tắt được.</p>
        <ul className="grid list-none gap-x-6 gap-y-1 sm:grid-cols-2">
          {NOT_STORED.flatMap((g) => g.items.map((item) => (
            <li key={item} className="text-[14px] text-muted">
              {g.title}: {item}
            </li>
          )))}
        </ul>
      </section>
    </PageShell>
  );
}
