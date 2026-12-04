"use client";

import React, { memo } from "react";
import {
  GripVertical,
  Plus,
  Flag,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Wrench,
  FolderMinus,
  FolderPlus,
  ArrowUpRight,
  ArrowDownRight,
} from "lucide-react";
import type { Claim, GateReport, ScenarioNode, ScenarioTree } from "./types";
import { NODE_KIND_MAP, fillUtteranceTemplate, getNodeHealth } from "./utils";

interface ScenarioNodeCardProps {
  node: ScenarioNode;
  claims: Claim[];
  isSelected: boolean;
  isOrphan: boolean;
  hasIssues: boolean;
  incomingCount: number;
  outgoingCount: number;
  expanded: boolean;
  coords: { x: number; y: number; width: number; height: number };
  onSelect: (id: string) => void;
  onAddBranch: (id: string) => void;
  onExpand: (id: string) => void;
  onDragStart: (event: React.PointerEvent<HTMLButtonElement>, id: string) => void;
  onNudge: (id: string, dx: number, dy: number) => void;
  tree?: ScenarioTree | null;
  gateReport?: GateReport | null;
  isAncestor?: boolean;
  isDescendant?: boolean;
  isDimmed?: boolean;
  isMatchedByFilter?: boolean;
  isCollapsed?: boolean;
  collapsedChildCount?: number;
  onToggleCollapse?: (id: string) => void;
}

function ScenarioNodeCardComponent({
  node,
  claims,
  isSelected,
  isOrphan,
  incomingCount,
  outgoingCount,
  coords,
  expanded,
  onSelect,
  onAddBranch,
  onExpand,
  onDragStart,
  onNudge,
  tree,
  gateReport,
  isAncestor,
  isDescendant,
  isDimmed,
  isMatchedByFilter,
  isCollapsed,
  collapsedChildCount,
  onToggleCollapse,
}: ScenarioNodeCardProps) {
  const config = NODE_KIND_MAP[node.kind] || NODE_KIND_MAP.probe;
  const fullText = fillUtteranceTemplate(node.utterance_template, node.allowed_claims, claims);

  // Compute node health if tree is available
  const health = tree ? getNodeHealth(node, tree, gateReport) : null;
  const isHealthy = health ? health.status === "ok" : !isOrphan && (outgoingCount > 0 || node.is_terminal);
  const isWarning = health ? health.status === "warning" : false;
  const isError = health ? health.status === "error" : isOrphan || (outgoingCount === 0 && !node.is_terminal);

  return (
    <article
      data-node-id={node.id}
      aria-label={`Bước: ${node.title}`}
      style={{
        transform: `translate3d(${coords.x}px, ${coords.y}px, 0)`,
        width: coords.width,
        height: coords.height,
      }}
      className={`absolute flex select-none flex-col overflow-hidden rounded-xl border bg-paper text-left shadow-card transition-all duration-200 ${
        isDimmed ? "opacity-35 hover:opacity-90" : "opacity-100"
      } ${
        isSelected
          ? "z-30 border-blue ring-2 ring-blue/40 shadow-lg scale-[1.01]"
          : isAncestor
          ? "z-25 border-blue ring-2 ring-blue/25"
          : isDescendant
          ? "z-25 border-accent ring-1 ring-accent/30"
          : isMatchedByFilter
          ? "z-20 border-blue ring-2 ring-blue/20"
          : isError
          ? "z-20 border-flag ring-2 ring-flag/30"
          : isWarning
          ? "z-15 border-warn ring-1 ring-warn/30"
          : "z-10 border-line hover:border-blue/50"
      }`}
    >
      {/* Top kind color bar */}
      <div className={`h-1.5 shrink-0 ${config.headerBarClass}`} />

      {/* Header Row: Kind Badge, Path Badge, Health Badge, Terminal Flag, Drag Handle */}
      <div className="flex items-center justify-between gap-1.5 px-3 pt-2">
        <div className="flex items-center gap-1 min-w-0">
          <span
            className={`rounded-md border px-1.5 py-0.5 text-[11px] font-semibold shrink-0 ${config.badgeClass}`}
          >
            {config.label}
          </span>

          {/* Flow Path indicators */}
          {isAncestor && !isSelected && (
            <span
              className="inline-flex items-center gap-0.5 rounded border border-blue-edge bg-blue-soft px-1.5 py-0.5 text-[10px] font-bold text-blue shrink-0"
              title="Bước tiền đề dẫn tới bước đang chọn"
            >
              <ArrowUpRight className="h-2.5 w-2.5" />
              <span>Bước trước</span>
            </span>
          )}

          {isDescendant && !isSelected && (
            <span
              className="inline-flex items-center gap-0.5 rounded border border-accent/40 bg-accent/15 px-1.5 py-0.5 text-[10px] font-bold text-accent shrink-0"
              title="Bước con tiếp theo từ bước đang chọn"
            >
              <ArrowDownRight className="h-2.5 w-2.5" />
              <span>Bước tiếp</span>
            </span>
          )}
        </div>

        <div className="flex items-center gap-1 shrink-0">
          {/* Node Health Badge with distinct icon + text for color-blind accessibility */}
          {isHealthy && (
            <span
              className="inline-flex items-center gap-1 rounded border border-ok-edge bg-ok-soft px-1.5 py-0.5 text-[10px] font-bold text-ok"
              title="Đạt chuẩn: có câu trả lời và liên kết hợp lệ"
            >
              <CheckCircle2 className="h-3 w-3 text-ok" />
              <span>Ổn</span>
            </span>
          )}

          {isWarning && (
            <span
              className="inline-flex items-center gap-1 rounded border border-warn-edge bg-warn-soft px-1.5 py-0.5 text-[10px] font-bold text-warn"
              title={health?.primaryIssue?.message || "Cần xem lại"}
            >
              <AlertTriangle className="h-3 w-3 text-warn" />
              <span>Xem lại</span>
            </span>
          )}

          {isError && (
            <span
              className="inline-flex items-center gap-1 rounded border border-flag-edge bg-flag-soft px-1.5 py-0.5 text-[10px] font-bold text-flag"
              title={health?.primaryIssue?.message || "Lỗi cần sửa"}
            >
              <AlertCircle className="h-3 w-3 text-flag" />
              <span>Cần sửa</span>
            </span>
          )}

          {/* Terminal node flag */}
          {node.is_terminal && (
            <span
              className="inline-flex items-center gap-0.5 rounded border border-ok-edge bg-ok-soft px-1 py-0.5 text-[10px] font-semibold text-ok"
              title="Bước kết thúc hội thoại"
            >
              <Flag className="h-2.5 w-2.5 text-ok" />
              <span>Kết</span>
            </span>
          )}

          {/* Drag Handle without exposing raw node.id */}
          <button
            type="button"
            aria-label={`Di chuyển bước ${node.title}`}
            title="Kéo để di chuyển bước · Phím mũi tên để dịch chuyển"
            onPointerDown={(e) => onDragStart(e, node.id)}
            onClick={(e) => e.stopPropagation()}
            onKeyDown={(e) => {
              const offsets: Record<string, [number, number]> = {
                ArrowLeft: [-20, 0],
                ArrowRight: [20, 0],
                ArrowUp: [0, -20],
                ArrowDown: [0, 20],
              };
              const offset = offsets[e.key];
              if (offset) {
                e.preventDefault();
                onNudge(node.id, ...offset);
              }
            }}
            className="touch-none cursor-grab rounded p-1 text-muted hover:bg-mist active:cursor-grabbing"
          >
            <GripVertical className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Step Title (Clickable to inspect) */}
      <button
        type="button"
        onClick={() => onSelect(node.id)}
        title="Bấm để chỉnh sửa thông tin bước"
        className="mx-3 mt-1.5 truncate text-left text-sm font-bold text-ink hover:text-blue"
      >
        {node.title || "Bước chưa đặt tên"}
      </button>

      {/* In-place Quick Fix Issue Alert Banner (if error or warning exists) */}
      {health?.primaryIssue && (
        <div
          className={`mx-3 mt-1 flex items-center justify-between gap-1 rounded-md border px-2 py-1 text-[11px] ${
            isError
              ? "border-flag-edge bg-flag-soft text-flag"
              : "border-warn-edge bg-warn-soft text-warn"
          }`}
        >
          <span className="truncate font-medium" title={health.primaryIssue.message}>
            {health.primaryIssue.message}
          </span>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onSelect(node.id);
            }}
            className="shrink-0 font-bold underline hover:opacity-80 inline-flex items-center gap-0.5"
          >
            <Wrench className="h-2.5 w-2.5" />
            <span>Sửa</span>
          </button>
        </div>
      )}

      {/* Standard Utterance Template with placeholder substitution */}
      <div
        className="mx-3 mt-1.5 min-h-0 flex-1 overflow-y-auto"
        data-canvas-scroll={expanded ? "true" : undefined}
      >
        <button
          type="button"
          aria-expanded={expanded}
          aria-label={`Lời thoại: ${expanded ? "Thu gọn" : "Xem đầy đủ"}`}
          onClick={() => onExpand(node.id)}
          className={`w-full text-left text-xs leading-relaxed text-ink2 hover:text-blue ${
            expanded ? "whitespace-pre-wrap break-words" : "line-clamp-2"
          }`}
        >
          {fullText ? `“${fullText}”` : <span className="italic text-muted">Chưa có câu trả lời chuẩn</span>}
        </button>
      </div>

      {/* Footer: Branch counts, Collapse/Expand toggle & Add branch button */}
      <div className="mx-3 flex shrink-0 items-center justify-between border-t border-line-soft py-2 text-[10px] text-muted">
        <span className="truncate">
          {incomingCount} vào · {outgoingCount} rẽ
          {isOrphan ? " · Chưa nối" : ""}
        </span>

        <div className="flex items-center gap-1.5">
          {/* Branch collapse/expand toggle button */}
          {onToggleCollapse && outgoingCount > 0 && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onToggleCollapse(node.id);
              }}
              title={
                isCollapsed
                  ? `Mở rộng ${collapsedChildCount || outgoingCount} bước con`
                  : "Thu gọn các bước con của nhánh này"
              }
              className={`inline-flex items-center gap-1 rounded border px-2 py-1 font-semibold transition-colors ${
                isCollapsed
                  ? "border-warn-edge bg-warn-soft text-warn hover:bg-warn-soft/80"
                  : "border-line bg-canvas text-ink2 hover:bg-mist"
              }`}
            >
              {isCollapsed ? (
                <>
                  <FolderPlus className="h-3 w-3 text-warn" />
                  <span>+{collapsedChildCount || outgoingCount} ẩn</span>
                </>
              ) : (
                <>
                  <FolderMinus className="h-3 w-3 text-muted" />
                  <span>Thu gọn</span>
                </>
              )}
            </button>
          )}

          <button
            type="button"
            onClick={() => onAddBranch(node.id)}
            aria-label="Thêm nhánh mới từ bước này"
            className="inline-flex items-center gap-1 rounded border border-line bg-canvas px-2 py-1 font-semibold text-blue hover:bg-blue-soft"
          >
            <Plus className="h-3 w-3" />
            <span>Thêm nhánh</span>
          </button>
        </div>
      </div>
    </article>
  );
}

export const ScenarioNodeCard = memo(ScenarioNodeCardComponent);

