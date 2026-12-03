"use client";

import type { BriefingSupport, TraineeCatalog } from "@/lib/trainee";
import { practiceTarget } from "@/lib/practice-target";

export default function TrainingChoice({ catalog, projectId, value, onChange, disabled }: { catalog: TraineeCatalog | null; projectId: string; value: string; onChange: (v: string) => void; disabled?: boolean }) {
  const assignments = catalog?.assignments.filter(a => a.project_id === projectId) ?? [];
  const scenarios = catalog?.projects?.find(p => p.id === projectId)?.scenarios ?? [];
  if (!assignments.length && !scenarios.length) return null;
  const target = practiceTarget(catalog, projectId, value);
  const selected = "assignment_id" in target ? `assignment:${target.assignment_id}` : "scenario_id" in target ? `scenario:${target.scenario_id}` : "";
  const support = "assignment_id" in target ? assignments.find(a => a.id === target.assignment_id)?.support
    : "scenario_id" in target ? scenarios.find(s => s.id === target.scenario_id)?.support : undefined;
  return (
  <label className="mb-3 block text-[13px] font-semibold uppercase tracking-wide text-muted">
    BÀI LUYỆN
    <select
      className="mt-1 block w-full rounded-lg border border-line bg-paper px-3 py-2 text-[14px] font-medium text-slate-600 focus:outline-none"
      value={selected}
      onChange={e => onChange(e.target.value)}
      disabled={disabled}
    >
      {assignments.length > 0 && (
        <optgroup label="Lead giao cho bạn" className="text-ink font-normal">
          {assignments.map(a => (
            <option key={a.id} value={`assignment:${a.id}`} className="text-ink">
              {a.scenario_name} · {a.done_sessions}/{a.target_sessions} phiên · hạn {a.due_on}
            </option>
          ))}
        </optgroup>
      )}
      {scenarios.length > 0 && (
        <optgroup label="Luyện tự do" className="text-ink font-normal">
          {scenarios.map(s => (
            <option key={s.id} value={`scenario:${s.id}`} className="text-ink">
              {s.name}
            </option>
          ))}
        </optgroup>
      )}
    </select>
    {support && <span role="status" className={`mt-1.5 block text-[13px] font-normal normal-case ${SUPPORT[support].tone}`}>{SUPPORT[support].text}</span>}
  </label>
);
}

// Cùng quy tắc với backend (tenancy.briefing_switch): lead tắt theo dự án hoặc theo kịch bản
const SUPPORT: Record<BriefingSupport, { text: string; tone: string }> = {
  on: { text: "Có tài liệu hỗ trợ (tờ phao số liệu và vùng cấm) trước khi gọi thoại.", tone: "text-ok" },
  off: { text: "Không có tài liệu hỗ trợ: trưởng nhóm đã tắt cho bài này.", tone: "text-muted" },
  no_data: { text: "Chưa có tài liệu hỗ trợ: kịch bản chưa kèm dữ kiện từ tài liệu.", tone: "text-warn" },
};
