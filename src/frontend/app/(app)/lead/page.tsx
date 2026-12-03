import type { Metadata } from "next";
import PageShell from "@/components/app/PageShell";
import ColumnChart from "@/components/app/ColumnChart";
import { ConnectedStatGrid, Panel, Row, StatCell, StatTile } from "@/components/app/ui";
import { LoadError } from "@/components/app/admin/form";
import { labelsFor, averageAxes, weakestAxis, type Axes } from "@/lib/axes";
import { reasonMeta, type LeadMember, type LeadQueue, type LeadTeam } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";

export const metadata: Metadata = {
  title: "Bảng điều khiển đội",
  robots: { index: false, follow: false },
};

function needsHelp(m: LeadMember, passMark: number): boolean {
  return m.status !== "active" || m.score === null || m.score < passMark || m.info_errors >= 2;
}

export default async function LeadDashboard() {
  const [team, queue] = await Promise.all([
    pageGet<LeadTeam>("/api/v1/lead/team", "dữ liệu nhóm"),
    pageGet<LeadQueue>("/api/v1/lead/queue", "hàng đợi duyệt"),
  ]);
  const members = team.data?.members ?? [];
  const passMark = team.data?.pass_mark ?? 65;
  const AXIS_LABEL = labelsFor(team.data?.axis_labels);
  const AXIS_KEYS = Object.keys(team.data?.axis_labels ?? {});
  const items = queue.data?.items ?? [];
  const meta = reasonMeta(passMark, queue.data?.margin ?? 7);
  const firstProject = team.data?.selling_projects[0];

  const scored = members.filter((m) => m.axes && m.score !== null);
  const n = scored.length || 1;
  const teamAxes = averageAxes(scored.map((m) => m.axes as Axes));
  const teamAvg = scored.length ? Number((scored.reduce((sum, m) => sum + (m.score ?? 0), 0) / n).toFixed(10)) : null;
  const teamWeakest = weakestAxis(teamAxes);
  const certified = firstProject ? members.filter((m) => m.certified.includes(firstProject.id)).length : 0;
  const queueTop = items.slice(0, 4);
  const help = members
    .filter((m) => needsHelp(m, passMark))
    .sort((a, b) => (a.score ?? -1) - (b.score ?? -1))
    .slice(0, 3);

  return (
    <PageShell title="Đội của bạn tuần này" desc="Việc đang chờ bạn duyệt, năng lực chung của nhóm và những người cần kèm thêm.">
      <LoadError message={team.error ?? queue.error} />
      <p className="mb-4 text-[16px] text-muted">Năng lực theo rubric v{team.data?.rubric_version ?? "—"} đang dùng · điểm quy đổi /100 · chỉ gộp phiên cùng phiên bản.</p>

      <div className="mb-5" data-tour="lead-stats">
        <ConnectedStatGrid cols={4}>
          <StatCell
            label="Chờ bạn duyệt"
            value={String(items.length)}
            unit="phiên"
            hint={`Trên ${queue.data?.sessions_week ?? 0} phiên đội luyện 7 ngày qua`}
            tone={items.length ? "warn" : "plain"}
          />
          <StatCell
            label="Nhân sự quản lý"
            value={String(members.length)}
            hint={`${members.filter((m) => m.months < 3).length} người mới dưới 3 tháng`}
          />
          <StatCell
            label="Đạt chứng nhận"
            value={`${certified}/${members.length}`}
            hint={firstProject ? `Dự án ${firstProject.name}` : "Chưa có dự án mở bán"}
            tone="blue"
          />
          <StatCell
            label="Điểm trung bình đội"
            value={teamAvg === null ? "—" : String(teamAvg)}
            unit="/100"
            hint={`Ngưỡng đạt ${passMark}`}
            tone={teamAvg !== null && teamAvg >= passMark ? "good" : "warn"}
          />
        </ConnectedStatGrid>
      </div>

      <div className="grid grid-cols-1 gap-3.5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]" data-tour="lead-work">
        <div className="flex flex-col gap-3.5">
          <Panel title="Hàng đợi duyệt" action={{ href: "/lead/hang-doi", label: "Mở hàng đợi" }}>
            {queueTop.length === 0 ? (
              <p className="px-4 py-3 text-[13.5px] text-muted">Không còn phiên nào chờ bạn duyệt.</p>
            ) : (
              queueTop.map((q) => (
                <Row
                  key={q.id}
                  primary={q.trainee_name}
                  secondary={`${q.scenario_name} · ${q.project_name}`}
                  meta={String(q.total)}
                  badge={{ text: meta[q.reason].label, tone: meta[q.reason].tone === "plain" ? "plain" : "warn" }}
                />
              ))
            )}
            {items.length > queueTop.length && (
              <p className="border-t border-line-soft bg-mist px-4 py-2.5 text-[13.5px] text-muted">
                Còn {items.length - queueTop.length} phiên nữa trong hàng đợi. Chỉ phiên sát ngưỡng, bị khiếu nại, gắn cờ và mẫu ngẫu nhiên mới cần bạn xem.
              </p>
            )}
          </Panel>

          <Panel title="Điểm từng thành viên" action={{ href: "/lead/nhan-su", label: "Xem nhân sự" }}>
            {members.length === 0 ? (
              <p className="px-4 py-3 text-[13.5px] text-muted">Nhóm chưa có thành viên.</p>
            ) : (
              <div className="p-4">
                <ColumnChart
                  label="Điểm trung bình gần đây của từng thành viên"
                  reference={{ value: passMark, label: `Ngưỡng đạt ${passMark}` }}
                  columns={members.map((m) => ({
                    key: m.id,
                    label: m.full_name.trim().split(/\s+/).slice(-2).join(" "),
                    value: m.score,
                    hint: m.full_name,
                  }))}
                />
              </div>
            )}
          </Panel>

          <Panel title="Cần hỗ trợ thêm" action={{ href: "/lead/nhan-su", label: "Xem nhân sự" }}>
            {help.length === 0 ? (
              <p className="px-4 py-3 text-[13.5px] text-muted">Không ai dưới ngưỡng hay ngưng luyện.</p>
            ) : (
              help.map((m) => {
                const weak = m.axes ? weakestAxis(m.axes) : null;
                return (
                  <Row
                    key={m.id}
                    primary={m.full_name}
                    secondary={
                      m.status === "idle" || !weak || !m.axes
                        ? m.last_session_at
                          ? "Ngưng luyện hơn 7 ngày"
                          : "Chưa luyện phiên nào"
                        : `${AXIS_LABEL[weak]} ${m.axes[weak]} · ${m.info_errors} lỗi thông tin 30 ngày`
                    }
                    meta={m.score === null ? "—" : String(m.score)}
                    badge={{ text: m.status === "idle" ? "Ngưng luyện" : "Ưu tiên", tone: "warn" }}
                  />
                );
              })
            )}
          </Panel>
        </div>

        <Panel title="Năng lực chung của đội" action={{ href: "/lead/nang-luc", label: "Bản đồ năng lực" }}>
          <div className="flex flex-col gap-4 p-4">
            {scored.length === 0 ? (
              <p className="text-[13.5px] text-muted">Chưa có phiên nào được chấm.</p>
            ) : (
              <>
                <ColumnChart
                  label="Điểm trung bình của đội theo từng trục năng lực"
                  columns={AXIS_KEYS.map((k) => ({ key: k, label: AXIS_LABEL[k], value: teamAxes[k] }))}
                />
                <p className="border-t border-line-soft pt-3 text-[13.5px] leading-[1.5] text-muted">
                  {teamWeakest ? <>Trục thấp nhất đã đánh giá: <b className="font-semibold text-ink">{AXIS_LABEL[teamWeakest].toLowerCase()}</b>. Dùng kết quả để chọn nội dung luyện thêm cho đội.</> : "Chưa đủ cơ sở đánh giá năng lực từng trục."}
                </p>
              </>
            )}
          </div>
        </Panel>
      </div>
    </PageShell>
  );
}
