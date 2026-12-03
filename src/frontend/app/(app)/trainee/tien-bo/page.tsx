import type { Metadata } from "next";
import Link from "next/link";
import PageShell from "@/components/app/PageShell";
import { Badge, EmptyState, TableWrap, Td, Th } from "@/components/app/kit";
import { LoadError } from "@/components/app/admin/form";
import { formatDateTime, formatDurationShort } from "@/lib/admin";
import { toneFor } from "@/lib/axes";
import { CHANNEL_LABEL } from "@/lib/lead";
import { pageGet } from "@/lib/page-data.server";
import { getSession } from "@/lib/session.server";
import type { MySessionRow } from "@/lib/trainee";

export const metadata: Metadata = {
  title: "Lịch sử phiên",
  robots: { index: false, follow: false },
};

export default async function Page() {
  const session = await getSession();
  const list = await pageGet<MySessionRow[]>("/api/v1/trainee/sessions", "lịch sử phiên");
  const rows = list.data ?? [];

  return (
    <PageShell
      title="Lịch sử phiên"
      desc="Lịch sử phiên luyện, mới nhất trước. Điểm ở danh sách quy đổi /100; mở chi tiết để xem tiêu chí, thang điểm và rubric của từng phiên."
    >
      <LoadError message={list.error} />

      {rows.length === 0 ? (
        <EmptyState title="Chưa có phiên nào" desc="Luyện một phiên ở Phòng luyện tập, phiên sẽ hiện ở đây sau khi kết thúc." />
      ) : (
        <TableWrap>
          <thead>
            <tr>
              <Th>Thời gian bắt đầu</Th>
              <Th>Khoảng thời gian</Th>
              <Th>Bên bán</Th>
              <Th>Bên mua</Th>
              <Th>Kiểu khách hàng</Th>
              <Th className="text-right">Điểm / 100</Th>
              <Th className="text-right">Thao tác</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id} className="transition-colors hover:bg-mist">
                <Td className="font-mono text-[16px] whitespace-nowrap text-ink2">
                  {formatDateTime(r.started_at)}
                </Td>
                <Td className="font-mono text-[16px] tabular-nums text-ink2">
                  {formatDurationShort(r.started_at, r.ended_at)}
                </Td>
                <Td className="text-[16px] text-ink">{session?.name ?? "—"}</Td>
                <Td className="text-[16px] text-ink">
                  {r.persona_name ?? "—"}
                  <Badge tone="blue" className="ml-1.5 align-middle">AI</Badge>
                </Td>
                <Td className="max-w-[26ch] text-[16px] text-ink2">
                  <span className="block truncate" title={r.persona_context ?? r.scenario_name}>
                    {r.persona_context ?? r.scenario_name}
                  </span>
                  <span className="mt-1 inline-block font-mono text-[16px] text-muted">
                    {CHANNEL_LABEL[r.channel]}
                  </span>
                </Td>
                <Td className="text-right">
                  {r.total === null ? (
                    <span className="font-mono text-[16px] text-muted">
                      {r.scoring_status === "error" ? "lỗi chấm" : "đang chấm"}
                    </span>
                  ) : (
                    <>
                      <Badge tone={r.pass_mark == null ? "muted" : toneFor(r.total, r.pass_mark)}>{r.total}/100</Badge>
                      <span className="mt-1 block text-[14px] text-muted">v{r.rubric_version ?? "—"} · đạt {r.pass_mark ?? "—"}/100</span>
                    </>
                  )}
                </Td>
                <Td className="text-right">
                  <Link
                    href={`/trainee/bao-cao?session=${r.id}`}
                    className="font-mono text-[16px] font-semibold text-blue no-underline hover:underline"
                  >
                    Xem chi tiết →
                  </Link>
                </Td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      )}
    </PageShell>
  );
}
