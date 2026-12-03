import type { Metadata } from "next";
import PageShell from "@/components/app/PageShell";
import { EmptyState, TableWrap, Th } from "@/components/app/kit";
import { StatTile } from "@/components/app/ui";
import { LoadError } from "@/components/app/admin/form";
import { labelsFor, averageAxes, weakestAxis, type Axes } from "@/lib/axes";
import type { LeadTeam } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Bản đồ năng lực",
  robots: { index: false, follow: false },
};

/** Bốn bậc màu. Số luôn hiện kèm, màu chỉ là lớp đọc nhanh thứ hai. */
function bands(passMark: number) {
  return [
    { min: 80, cls: "bg-ok-soft text-ok", label: "80 trở lên" },
    { min: passMark, cls: "bg-blue-soft text-blue", label: `${passMark}–79` },
    { min: 50, cls: "bg-mist2 text-ink2", label: `50–${passMark - 1}` },
    { min: 0, cls: "bg-flag-soft text-flag", label: "dưới 50" },
  ];
}

export default async function Page() {
  const { data, error } = await pageGet<LeadTeam>("/api/v1/lead/team", "điểm của nhóm");
  const PASS_MARK = data?.pass_mark ?? 65;
  const AXIS_LABEL = labelsFor(data?.axis_labels);
  const AXIS_SHORT = AXIS_LABEL;
  const AXIS_KEYS = Object.keys(data?.axis_labels ?? {});
  const BANDS = bands(PASS_MARK);
  const bandOf = (v: number) => BANDS.find((b) => v >= b.min) ?? BANDS[BANDS.length - 1];
  // Chỉ người đã có phiên được chấm; điểm = trung bình 5 phiên gần nhất (xem màn Nhân sự).
  const people = (data?.members ?? [])
    .filter((m) => m.axes && m.score !== null)
    .map((m) => ({ id: m.id, name: m.full_name, months: m.months, axes: m.axes as Axes, total: m.score as number }));
  const n = people.length || 1;
  const teamAxes = averageAxes(people.map((m) => m.axes));
  const teamAvg = Math.round(people.reduce((sum, m) => sum + m.total, 0) / n);
  const sorted = [...people].sort((a, b) => b.total - a.total);
  const weak = weakestAxis(teamAxes);
  const belowOnWeakest = weak ? people.filter((m) => m.axes[weak] !== null && m.axes[weak]! < PASS_MARK).length : 0;

  if (people.length === 0) {
    return (
      <PageShell title="Bản đồ năng lực" desc="Điểm tiêu chí theo rubric đang dùng; chỉ gộp phiên cùng phiên bản, quy đổi /100.">
        <LoadError message={error} />
        <EmptyState title="Chưa có điểm để vẽ bản đồ" desc="Nhóm của bạn chưa có phiên luyện nào được chấm." />
      </PageShell>
    );
  }

  return (
    <PageShell
      title="Bản đồ năng lực"
      desc={`Tiêu chí theo rubric v${data?.rubric_version ?? "—"} đang dùng. Chỉ gộp phiên cùng phiên bản; điểm quy đổi /100.`}
    >
      <LoadError message={error} />

      <div className="mb-5 grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        {AXIS_KEYS.map((k) => (
          <StatTile
            key={k}
            label={AXIS_LABEL[k]}
            value={teamAxes[k] === null ? "—" : String(teamAxes[k])}
            unit="/100"
            hint={`Trung bình ${people.length} người`}
            tone={
              teamAxes[k] === null ? undefined : teamAxes[k]! >= 75 ? "good" : teamAxes[k]! >= PASS_MARK ? "blue" : "warn"
            }
          />
        ))}
      </div>

      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2">
        <span className="font-mono text-[16px] tracking-[0.12em] uppercase text-muted">
          Thang màu
        </span>
        {BANDS.map((b) => (
          <span key={b.label} className="flex items-center gap-1.5">
            <span
              aria-hidden="true"
              className={`h-3 w-5 rounded-[3px] border border-line ${b.cls.split(" ")[0]}`}
            />
            <span className="font-mono text-[16px] text-muted">{b.label}</span>
          </span>
        ))}
      </div>

      <TableWrap>
        <thead>
          <tr>
            <Th>Nhân sự</Th>
            {AXIS_KEYS.map((k) => (
              <Th key={k} className="text-center">
                {AXIS_SHORT[k]}
              </Th>
            ))}
            <Th className="text-right">Tổng</Th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((m) => {
            const total = m.total;
            return (
              <tr key={m.id} className="transition-colors hover:bg-mist">
                <td className="border-b border-line-soft px-4 py-2.5">
                  <span className="block text-[16px] font-semibold whitespace-nowrap text-ink">
                    {m.name}
                  </span>
                  <span className="block font-mono text-[16px] text-muted">
                    {m.months} tháng
                  </span>
                </td>
                {AXIS_KEYS.map((k) => {
                  const v = m.axes[k];
                  const b = v === null ? { cls: "bg-mist text-muted" } : bandOf(v);
                  return (
                    <td
                      key={k}
                      className="border-b border-line-soft px-2 py-2.5 text-center"
                    >
                      <span
                        className={`inline-block w-full max-w-16 rounded-md border border-line/60 py-1.5 font-mono text-[16px] font-bold tabular-nums ${b.cls}`}
                      >
                        {v ?? "—"}
                      </span>
                    </td>
                  );
                })}
                <td className="border-b border-line-soft px-4 py-2.5 text-right">
                  <span
                    className={`font-mono text-[16px] font-bold tabular-nums ${total >= PASS_MARK ? "text-ok" : "text-flag"}`}
                  >
                    {total}
                  </span>
                </td>
              </tr>
            );
          })}

          <tr className="bg-mist">
            <td className="px-4 py-3">
              <span className="text-[16px] font-bold text-ink">Trung bình nhóm</span>
            </td>
            {AXIS_KEYS.map((k) => (
              <td key={k} className="px-2 py-3 text-center">
                <span
                  className={`font-mono text-[16px] font-bold tabular-nums ${teamAxes[k] === null ? "text-muted" : teamAxes[k]! >= PASS_MARK ? "text-ink" : "text-flag"}`}
                >
                  {teamAxes[k] ?? "—"}
                </span>
              </td>
            ))}
            <td className="px-4 py-3 text-right">
              <span className="font-mono text-[16px] font-bold tabular-nums text-ink">
                {teamAvg}
              </span>
            </td>
          </tr>
        </tbody>
      </TableWrap>

      {weak && <div className="mt-4 rounded-xl border border-brand-dark/20 bg-mist p-4.5">
        <h2 className="mb-1.5 text-[16px] font-bold text-ink">Đọc cột, đừng chỉ đọc hàng</h2>
        <p className="max-w-[80ch] text-[16px] leading-[1.6] text-ink2">
          Cột <b className="font-semibold">{AXIS_LABEL[weak].toLowerCase()}</b> thấp
          nhất nhóm, trung bình {teamAxes[weak]} điểm, với{" "}
          <b className="font-semibold">{belowOnWeakest}/{people.length} người</b> dưới
          ngưỡng đạt. Khi gần như cả nhóm cùng tụt ở một trục, nguyên nhân hiếm khi là
          từng cá nhân — thường là lập luận sản phẩm chưa đủ mạnh ở chỗ đó, hoặc chưa ai
          dạy họ cách xử lý. Dùng kết quả này để giao bài luyện tập phù hợp cho nhóm.
        </p>
      </div>}
    </PageShell>
  );
}
