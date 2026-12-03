"use client";
import { useState, type ReactNode } from "react";
import type { Operations, UsageEvent } from "@/lib/platform";
import { TableWrap, Th, Td, Badge } from "../kit";
import { BTN_PRIMARY, BTN_SECONDARY, Dialog, TextField } from "./form";

const states: Record<string, string> = {
  queued: "Đang chờ",
  running: "Đang chạy",
  succeeded: "Hoàn thành",
  failed: "Thất bại",
  issued: "Khởi tạo",
  connected: "Đã kết nối",
  ended: "Đã ngắt",
  authenticated: "Đã xác thực API",
  healthy: "Kết nối tốt",
  error: "Lỗi",
  not_configured: "Chưa cấu hình",
};
const time = (s: string | null | undefined) => (s ? new Date(s).toLocaleString("vi-VN") : "—");

export default function OperationsDetails({
  data,
  canWrite,
  onRetry,
}: {
  data: Operations;
  canWrite: boolean;
  onRetry: (value: { path: string; label: string }) => void;
}) {
  return (
    <section className="overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
      <div className="border-b border-line-soft bg-mist/40 p-5">
        <h2 className="text-base font-bold text-ink">Lịch sử tác vụ nền</h2>
        <p className="mt-0.5 text-xs text-muted">
          100 tác vụ gần nhất trong bộ lọc công ty. Giám sát tiến độ và thử lại các tác vụ lỗi.
        </p>
      </div>
      <TableWrap>
        <thead>
          <tr className="border-b border-line bg-mist/60 text-[11px] font-mono uppercase tracking-[0.1em] text-muted">
            <Th>Công ty / Tác vụ</Th>
            <Th>Trạng thái</Th>
            <Th>Lần chạy</Th>
            <Th>Thời gian / lỗi</Th>
            <Th className="text-right">Thao tác</Th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line-soft">
          {(data.jobs ?? []).map((j) => (
            <tr key={j.id} className="hover:bg-mist/40 transition-colors text-xs">
              <Td>
                <p className="font-semibold text-ink">{j.tenant_id} / {j.kind}</p>
                <p className="max-w-64 break-all font-mono text-[11px] text-muted">{j.id}</p>
              </Td>
              <Td>
                <Badge tone={j.status === "failed" ? "warn" : "plain"}>
                  {states[j.status] || j.status}
                </Badge>
              </Td>
              <Td className="font-mono">{j.attempt}</Td>
              <Td>
                <p>{time(j.created_at)}</p>
                <p className="text-xs text-muted">
                  {j.error_code || (j.finished_at ? `Xong: ${time(j.finished_at)}` : "")}
                </p>
              </Td>
              <Td className="text-right">
                {j.kind === "scenario" && j.status === "failed" && (
                  <button
                    className={BTN_SECONDARY}
                    disabled={!canWrite}
                    onClick={() =>
                      onRetry({
                        path: `/api/v1/platform/jobs/${j.id}/retry`,
                        label: "Thử lại tạo kịch bản",
                      })
                    }
                  >
                    Thử lại
                  </button>
                )}
              </Td>
            </tr>
          ))}
          {!data.jobs?.length && (
            <tr>
              <td colSpan={5} className="py-6 text-center text-xs text-muted">
                Chưa có tác vụ được ghi nhận.
              </td>
            </tr>
          )}
        </tbody>
      </TableWrap>
    </section>
  );
}


export function UsageEvents({ events, canReconcile, pending, onReconcile, feedback }: {
  events: UsageEvent[];
  canReconcile: boolean;
  pending: boolean;
  feedback?: ReactNode;
  onReconcile: (id: string, body: { cost_usd: string; reason: string }, done: () => void) => void;
}) {
  const [selected, setSelected] = useState<UsageEvent | null>(null);
  return <section className="mt-6 overflow-hidden rounded-2xl border border-line bg-paper shadow-bento">
    <div className="border-b border-line-soft bg-mist/40 p-5">
      <h2 className="text-base font-bold text-ink">Lượt AI lỗi, quá hạn hoặc chưa định giá</h2>
      <p className="mt-1 text-xs text-muted">Tối đa 100 lượt gần nhất theo bộ lọc. Owner/billing đối soát bằng chi phí thực có căn cứ; không tự tính lại theo bảng giá mới.</p>
    </div>
    <TableWrap>
      <thead><tr><Th>Công ty / mã lượt</Th><Th>Dịch vụ / model</Th><Th>Trạng thái / lỗi</Th><Th>Chi phí USD</Th><Th>Thao tác</Th></tr></thead>
      <tbody>{events.map((event) => <tr key={event.id}>
        <Td>{event.tenant_id}<p className="max-w-64 break-all font-mono text-xs text-muted">{event.id}</p></Td>
        <Td>{event.service}<p className="text-xs text-muted">{event.provider} / {event.model}</p></Td>
        <Td>{event.status}<p className="text-xs text-muted">{event.error_code ?? "—"}</p></Td>
        <Td>{event.cost_usd ?? "Chưa định giá"}</Td>
        <Td><button className={BTN_SECONDARY} disabled={!canReconcile || pending || (event.status === "running" && new Date(event.expires_at) > new Date())} onClick={() => setSelected(event)}>Đối soát</button></Td>
      </tr>)}{!events.length && <tr><td colSpan={5} className="p-5 text-center text-xs text-muted">Không có lượt cần kiểm tra trong bộ lọc.</td></tr>}</tbody>
    </TableWrap>
    {selected && <Dialog title={`Đối soát chi phí · ${selected.id}`} onClose={() => setSelected(null)}>
      <form className="space-y-4 p-6" onSubmit={(e) => {
        e.preventDefault();
        const form = new FormData(e.currentTarget);
        onReconcile(selected.id, { cost_usd: String(form.get("cost_usd") ?? "").trim(), reason: String(form.get("reason") ?? "").trim() }, () => setSelected(null));
      }}>
        <p className="text-xs text-muted">Lưu sẽ cập nhật chi phí và nhật ký kiểm toán. Lượt quá hạn đang chạy được kết thúc với trạng thái lỗi.</p>
        <TextField name="cost_usd" label="Chi phí thực (USD)" type="number" min={0} max={1000000} step="0.00000001" defaultValue={selected.cost_usd ?? ""} />
        <TextField name="reason" label="Căn cứ đối soát" minLength={3} maxLength={1000} />
        {feedback}
        <div className="flex justify-end gap-2"><button type="button" className={BTN_SECONDARY} onClick={() => setSelected(null)}>Hủy</button><button disabled={pending || !canReconcile} className={BTN_PRIMARY}>Lưu đối soát</button></div>
      </form>
    </Dialog>}
  </section>;
}
