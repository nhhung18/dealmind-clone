"use client";

import React from "react";
import {
  X,
  CheckCircle2,
  AlertTriangle,
  AlertOctagon,
  Info,
  RefreshCw,
  ArrowRight,
  Share2,
  Check,
} from "lucide-react";
import type { GateReport, MetricResult, ScenarioTree } from "./types";
import { METRIC_FRIENDLY_NAMES } from "./utils";

interface GateReportModalProps {
  isOpen: boolean;
  gateReport: GateReport | null;
  isValidating: boolean;
  tree?: ScenarioTree | null;
  onClose: () => void;
  onReevaluate: () => void;
  onJumpToNode: (nodeId: string) => void;
  onOpenPublish: () => void;
}

const GROUP_NAMES: Record<MetricResult["group"], string> = {
  A_cau_truc: "A · Cấu trúc & Đường đi hội thoại",
  B_can_cu: "B · Căn cứ & Dữ liệu thực tế",
  C_an_toan: "C · An toàn nội dung & Vùng cấm",
};

export function GateReportModal({
  isOpen,
  gateReport,
  isValidating,
  tree,
  onClose,
  onReevaluate,
  onJumpToNode,
  onOpenPublish,
}: GateReportModalProps) {
  if (!isOpen) return null;

  const passed = gateReport?.passed ?? false;
  const counts = gateReport?.counts ?? { blocker: 0, warning: 0, info: 0 };
  const allFindings = (gateReport?.metrics || []).flatMap((m) => m.findings);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        role="presentation"
        onClick={onClose}
        className="fixed inset-0 bg-ink/30 backdrop-blur-sm transition-opacity"
      />

      {/* Modal Dialog */}
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="gate-modal-title"
        className="relative z-10 flex max-h-[90vh] w-full max-w-3xl flex-col rounded-2xl border border-line bg-paper shadow-luxury"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-line px-6 py-4 bg-canvas/40">
          <div className="flex items-center gap-3">
            <span
              className={`flex h-9 w-9 items-center justify-center rounded-xl border ${
                passed
                  ? "border-ok-edge bg-ok-soft text-ok"
                  : counts.blocker > 0
                  ? "border-flag-edge bg-flag-soft text-flag"
                  : "border-warn-edge bg-warn-soft text-warn"
              }`}
            >
              {passed ? (
                <CheckCircle2 className="h-5 w-5" />
              ) : counts.blocker > 0 ? (
                <AlertOctagon className="h-5 w-5" />
              ) : (
                <AlertTriangle className="h-5 w-5" />
              )}
            </span>
            <div>
              <h2 id="gate-modal-title" className="font-display text-base font-bold text-ink">
                Bảng kiểm tra 16 tiêu chuẩn kịch bản
              </h2>
              <p className="text-xs text-muted">
                Tự động đánh giá cấu trúc phân nhánh, dữ kiện kiểm chứng và an toàn nội dung
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-paper text-ink2 hover:bg-mist hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Verdict Banner */}
        <div
          className={`flex items-center justify-between border-b px-6 py-3.5 text-xs font-semibold ${
            passed
              ? "border-ok-edge bg-ok-soft text-ok"
              : counts.blocker > 0
              ? "border-flag-edge bg-flag-soft text-flag"
              : "border-warn-edge bg-warn-soft text-warn"
          }`}
        >
          <div>
            <span className="font-bold">
              {passed
                ? "✓ ĐẠT 100% TIÊU CHUẨN ĐƯA VÀO LUYỆN TẬP"
                : `${counts.blocker} LỖI CẦN SỬA · ${counts.warning} ĐIỂM LƯU Ý`}
            </span>
            <p className="mt-0.5 font-normal text-ink2">
              {gateReport?.verdict || "Chưa có báo cáo kiểm tra."}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={isValidating}
              onClick={onReevaluate}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-3 py-1.5 text-xs font-semibold text-ink shadow-sm hover:bg-mist disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 text-blue ${
                  isValidating ? "animate-spin" : ""
                }`}
              />
              {isValidating ? "Đang kiểm tra…" : "Kiểm tra lại"}
            </button>
            <button
              type="button"
              onClick={() => {
                onClose();
                onOpenPublish();
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold text-paper ${
                passed ? "bg-ok hover:opacity-90" : "bg-warn hover:opacity-90"
              }`}
            >
              <Share2 className="h-3.5 w-3.5" />
              {passed ? "Công bố kịch bản" : "Lead duyệt có ghi chú"}
            </button>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Findings List if any */}
          {allFindings.length > 0 && (
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-ink2 mb-2.5">
                Các điểm cần hoàn thiện ({allFindings.length} mục)
              </h3>
              <div className="space-y-2">
                {allFindings.map((f, i) => {
                  const targetNode = tree?.nodes.find((n) => n.id === f.where);
                  const locationName = targetNode
                    ? `Bước: ${targetNode.title}`
                    : f.where === "tree" || !f.where
                    ? "Toàn bộ kịch bản"
                    : `Vị trí: ${f.where}`;

                  return (
                    <div
                      key={i}
                      className={`flex items-start justify-between gap-3 rounded-xl border p-3 text-xs ${
                        f.severity === "blocker"
                          ? "border-flag-edge bg-flag-soft/40 text-flag"
                          : f.severity === "warning"
                          ? "border-warn-edge bg-warn-soft/40 text-warn"
                          : "border-line bg-canvas text-ink2"
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                              f.severity === "blocker"
                                ? "bg-flag text-paper"
                                : f.severity === "warning"
                                ? "bg-warn text-paper"
                                : "bg-mist text-muted"
                            }`}
                          >
                            {f.severity === "blocker"
                              ? "Cần sửa"
                              : f.severity === "warning"
                              ? "Lưu ý"
                              : "Ghi chú"}
                          </span>
                          <span className="font-semibold text-ink">
                            {locationName}
                          </span>
                        </div>
                        <p className="mt-1 text-ink">{f.detail}</p>
                      </div>

                      {targetNode && (
                        <button
                          type="button"
                          onClick={() => {
                            onClose();
                            onJumpToNode(targetNode.id);
                          }}
                          className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2.5 py-1 text-xs font-semibold text-blue hover:bg-mist shrink-0 shadow-xs"
                        >
                          Sửa bước này
                          <ArrowRight className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Metrics Groups Checklist */}
          {gateReport?.metrics && (
            <div className="space-y-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-ink2">
                Danh sách kiểm tra tiêu chuẩn chi tiết
              </h3>

              {(["A_cau_truc", "B_can_cu", "C_an_toan"] as const).map((groupKey) => {
                const groupMetrics = gateReport.metrics.filter(
                  (m) => m.group === groupKey
                );
                if (groupMetrics.length === 0) return null;

                return (
                  <div
                    key={groupKey}
                    className="overflow-hidden rounded-xl border border-line bg-paper shadow-xs"
                  >
                    <div className="bg-canvas px-4 py-2.5 border-b border-line text-xs font-bold text-ink flex items-center justify-between">
                      <span>{GROUP_NAMES[groupKey]}</span>
                      <span className="text-[11px] font-normal text-muted">
                        {groupMetrics.filter((m) => m.passed).length}/{groupMetrics.length} tiêu chuẩn đạt
                      </span>
                    </div>
                    <div className="divide-y divide-line-soft">
                      {groupMetrics.map((m, idx) => {
                        const code = m.name.match(/^([A-C]\d+)/)?.[1] || "";
                        const friendly = (code && METRIC_FRIENDLY_NAMES[code])
                          ? METRIC_FRIENDLY_NAMES[code]
                          : { title: m.name, hint: "" };

                        return (
                          <div
                            key={idx}
                            className={`flex items-center justify-between gap-4 px-4 py-2.5 text-xs transition-colors ${
                              !m.passed ? "bg-flag-soft/20" : "hover:bg-mist/30"
                            }`}
                          >
                            <div className="flex items-start gap-2.5 min-w-0">
                              <span
                                className={`mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full ${
                                  m.passed
                                    ? "bg-ok-soft text-ok border border-ok-edge"
                                    : "bg-flag-soft text-flag border border-flag-edge"
                                }`}
                              >
                                {m.passed ? (
                                  <Check className="h-2.5 w-2.5 stroke-[3]" />
                                ) : (
                                  <X className="h-2.5 w-2.5 stroke-[3]" />
                                )}
                              </span>
                              <div className="min-w-0">
                                <p className="font-semibold text-ink leading-tight">
                                  {friendly.title}
                                </p>
                                {friendly.hint && (
                                  <p className="mt-0.5 text-[11px] text-muted">
                                    {friendly.hint}
                                  </p>
                                )}
                              </div>
                            </div>

                            <div className="text-right shrink-0">
                              <span
                                className={`font-semibold ${
                                  m.passed ? "text-ink" : "text-flag"
                                }`}
                              >
                                {m.value} {m.unit}
                              </span>
                              <span className="block text-[10px] text-muted">
                                Chuẩn: {m.threshold}
                              </span>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
