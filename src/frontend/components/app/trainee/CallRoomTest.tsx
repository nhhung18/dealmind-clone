"use client";

import { useState } from "react";
import { Mic, PhoneOff } from "lucide-react";
import { Badge } from "../kit";
import GoalsPopover from "./GoalsPopover";

function mmss(sec: number) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

const MOCK = {
  project: "Vinhomes Grand Park",
  customer: "Nguyễn Minh Tuấn",
  role: "Nhà đầu tư",
  difficulty: "Trung bình",
  elapsed: 127,
  turnCount: 3,
  lines: [
    { at: 0, who: "customer" as const, text: "Xin chào, tôi muốn tìm hiểu về dự án ạ." },
    { at: 15, who: "you" as const, text: "Chào anh Tuấn, em là sale tư vấn. Anh quan tâm loại hình nào ạ?" },
    { at: 32, who: "customer" as const, text: "Tôi đang tìm căn hộ 2 phòng ngủ, tầm 3 tỷ." },
  ],
  goals: [
    "Khơi gợi nhu cầu thực sự của khách trước khi giới thiệu sản phẩm",
    "Giải đáp ít nhất 1 phản biện về giá hoặc vị trí dự án",
    "Đặt lịch hẹn xem nhà trước khi kết thúc cuộc gọi",
  ],
};

export default function CallRoomTest() {
  const [mic, setMic] = useState(false);

  return (
    <div className="mx-auto w-full max-w-[1600px] px-5 py-6 sm:px-7">
      {/* Thanh trạng thái */}
      <div className="card mb-4 flex flex-wrap items-center gap-x-5 gap-y-3 px-4.5 py-3.5">
        <span className="flex items-center gap-2">
          <span aria-hidden="true" className="h-2 w-2 animate-pulse rounded-full bg-flag" />
          <span className="font-mono text-[14px] tracking-[0.08em] uppercase text-flag">Đang ghi phiên</span>
        </span>
        <span className="flex flex-wrap items-center gap-2">
          <Badge tone="blue">{MOCK.project} · RAG</Badge>
          <Badge>{MOCK.customer}</Badge>
          <Badge tone="warn">{MOCK.difficulty}</Badge>
          <Badge tone="good">Gọi thoại</Badge>
          <Badge tone="muted">Ngày: 12/10/2026</Badge>
        </span>
        <span className="ml-auto flex items-center gap-4">
          <span className="text-right">
            <span className="block font-mono text-[11.5px] tracking-[0.1em] uppercase text-muted">Thời lượng</span>
            <span className="block font-mono text-[14px] font-semibold tabular-nums text-ink">{mmss(MOCK.elapsed)}</span>
          </span>
          <span className="text-right">
            <span className="block font-mono text-[11.5px] tracking-[0.1em] uppercase text-muted">Lượt của bạn</span>
            <span className="block font-mono text-[14px] font-semibold tabular-nums text-ink">{MOCK.turnCount}</span>
          </span>
          <button
            type="button"
            className="rounded-lg bg-flag px-3.5 py-2 text-[14px] font-semibold text-white transition-colors hover:brightness-95"
          >
            Kết thúc phiên
          </button>
        </span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:items-start">
        {/* Cột trái: Sân khấu + Transcript */}
        <section className="card flex flex-col overflow-hidden">
          {/* Avatar khách */}
          <div className="flex flex-col items-center gap-3 border-b border-line-soft bg-mist/30 px-5 py-8 sm:py-10">
            <div className="grid h-20 w-20 place-items-center rounded-full border-2 border-line bg-mist text-[33px]">
              🧑
            </div>
            <p className="text-center">
              <span className="block font-display text-[18px] font-bold text-ink">{MOCK.customer}</span>
              <span className="block font-mono text-[14px] text-muted">{MOCK.role} · Đang chờ…</span>
            </p>
            {/* Waveform bars placeholder */}
            <div className="flex items-end gap-0.5 h-6">
              {Array.from({ length: 12 }).map((_, i) => (
                <div
                  key={i}
                  className="w-1 rounded-full bg-muted"
                  style={{ height: `${8 + Math.sin(i * 0.8) * 8 + 8}px` }}
                />
              ))}
            </div>
            <p className="flex flex-wrap justify-center gap-x-4 gap-y-1 font-mono text-[14px] text-muted">
              <span>Khách đã nói {MOCK.turnCount} lượt</span>
              <span aria-hidden="true">·</span>
              <span>Bạn đã nói 00:47</span>
              <span aria-hidden="true">·</span>
              <span>Khách nói 01:20</span>
            </p>
          </div>

          {/* Transcript */}
          <div
            className="flex max-h-[16rem] flex-col gap-3 overflow-y-auto bg-mist/20 p-4.5"
            aria-label="Bản ghi cuộc gọi"
          >
            {MOCK.lines.map((l, i) => (
              <div key={i} className="flex gap-3">
                <span className="mt-0.5 shrink-0 font-mono text-[14px] tabular-nums text-muted">
                  {mmss(l.at)}
                </span>
                <p className="min-w-0 text-[14px] leading-[1.55] text-ink">
                  <span className="mr-1.5 font-mono text-[14px] text-ink">
                    {l.who === "customer" ? "KHÁCH" : "BẠN"}
                  </span>
                  {l.text}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Cột phải: Điều khiển */}
        <div className="flex flex-col gap-4">
          <section className="card p-4.5">
            <button
              type="button"
              onClick={() => setMic((v) => !v)}
              className={`flex w-full items-center justify-center gap-2.5 rounded-xl px-5 py-4 text-[14px] font-bold text-white transition-colors ${
                mic ? "bg-flag hover:brightness-95" : "bg-ink hover:bg-ink2"
              }`}
            >
              {mic ? <PhoneOff className="h-4.5 w-4.5" /> : <Mic className="h-4.5 w-4.5" />}
              {mic ? "Thả để nghe khách" : "Giữ để nói"}
            </button>

          </section>

          <div className="flex justify-center">
            <GoalsPopover goals={MOCK.goals} />
          </div>

          <section className="card p-4.5">
            <p className="mb-1.5 font-mono text-[14px] font-bold tracking-[0.1em] uppercase text-muted">
              Điểm tạm thời
            </p>
            <div className="flex items-end gap-1.5">
              <span className="text-[33px] font-bold tabular-nums text-ink">—</span>
              <span className="mb-1 text-[14px] text-muted">/100</span>
            </div>
            <p className="mt-1 text-[14px] text-muted">Điểm sẽ hiện sau khi kết thúc phiên.</p>
          </section>

          <div className="card flex items-start gap-2.5 px-4 py-3 text-[14px] text-muted">
            <span className="mt-px text-base">ℹ️</span>
            <span>
              <b className="font-semibold text-ink">Trang test UI.</b>{" "}
              Dữ liệu mock, chưa kết nối API calling AI.
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
