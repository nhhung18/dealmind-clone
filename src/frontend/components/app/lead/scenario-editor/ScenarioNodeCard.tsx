"use client";

import React, { memo } from "react";
import { GripVertical, Plus, Flag } from "lucide-react";
import type { Claim, ScenarioNode } from "./types";
import { NODE_KIND_MAP, fillUtteranceTemplate } from "./utils";

interface ScenarioNodeCardProps {
  node: ScenarioNode; claims: Claim[]; isSelected: boolean; isOrphan: boolean;
  hasIssues: boolean;
  incomingCount: number; outgoingCount: number; expanded: boolean;
  coords: { x: number; y: number; width: number; height: number };
  onSelect: (id: string) => void;
  onAddBranch: (id: string) => void; onExpand: (id: string) => void;
  onDragStart: (event: React.PointerEvent<HTMLButtonElement>, id: string) => void;
  onNudge: (id: string, dx: number, dy: number) => void;
}

function ScenarioNodeCardComponent({ node, claims, isSelected, isOrphan,
  incomingCount, outgoingCount, coords, expanded, onSelect, onAddBranch, onExpand, onDragStart, onNudge }: ScenarioNodeCardProps) {
  const config = NODE_KIND_MAP[node.kind] || NODE_KIND_MAP.probe;
  const fullText = fillUtteranceTemplate(node.utterance_template, node.allowed_claims, claims);
  return <article data-node-id={node.id} aria-label={`Bước ${node.id}: ${node.title}`}
    style={{ transform: `translate3d(${coords.x}px, ${coords.y}px, 0)`, width: coords.width, height: coords.height }}
    className={`absolute flex select-none flex-col overflow-hidden rounded-xl border bg-paper text-left shadow-card ${isSelected ? "z-30 border-blue ring-2 ring-blue/25" : isOrphan ? "z-10 border-warn" : "z-10 border-line"}`}>
    <div className={`h-1 shrink-0 ${config.headerBarClass}`} />
    <div className="flex items-center justify-between gap-2 px-3 pt-2">
      <span className={`rounded border px-1.5 py-0.5 text-[11px] font-semibold ${config.badgeClass}`}>{config.label}</span>
      <span className="flex items-center gap-1 text-[11px] text-muted">{node.is_terminal && <Flag className="h-3 w-3 text-ok" />}{node.id}
        <button type="button" aria-label={`Di chuyển bước ${node.id}`} title="Kéo để di chuyển · Phím mũi tên để dịch chuyển"
          onPointerDown={e => onDragStart(e, node.id)} onClick={e => e.stopPropagation()}
          onKeyDown={e => { const offsets: Record<string, [number, number]> = { ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20] }; const offset = offsets[e.key]; if (offset) { e.preventDefault(); onNudge(node.id, ...offset); } }}
          className="touch-none cursor-grab rounded p-1 text-muted hover:bg-mist active:cursor-grabbing"><GripVertical className="h-4 w-4" /></button>
      </span>
    </div>
    <button type="button" onClick={() => onSelect(node.id)} title="Chỉnh sửa thông tin bước"
      className="mx-3 mt-1 truncate text-left text-sm font-bold text-ink hover:text-blue">{node.title}</button>
    <div className="mx-3 mt-1 min-h-0 flex-1 overflow-y-auto" data-canvas-scroll={expanded ? "true" : undefined}>
      <button type="button" aria-expanded={expanded} aria-label={`Lời thoại bước ${node.id}: ${expanded ? "Thu gọn" : "Xem đầy đủ"}`} onClick={() => onExpand(node.id)}
        className={`w-full text-left text-xs leading-relaxed text-ink2 hover:text-blue ${expanded ? "whitespace-pre-wrap break-words" : "line-clamp-2"}`}>“{fullText}”</button>
    </div>
    <div className="mx-3 flex shrink-0 items-center justify-between border-t border-line-soft py-2 text-[10px] text-muted">
      <span>{incomingCount} vào · {outgoingCount} ra{isOrphan ? " · Chưa nối" : ""}</span>
      <button type="button" onClick={() => onAddBranch(node.id)} aria-label={`Thêm nhánh từ ${node.id}`} className="rounded border border-line px-1.5 py-1 text-blue hover:bg-blue-soft"><Plus className="inline h-3 w-3" /> Thêm</button>
    </div>
  </article>;
}

export const ScenarioNodeCard = memo(ScenarioNodeCardComponent);
