"use client";

import React from "react";
import { X, Trash2, ArrowRight, GitBranch } from "lucide-react";
import type { ScenarioEdge, ScenarioNode } from "./types";
import { IntentSelect } from "./IntentSelect";

interface EdgeInspectorDrawerProps {
  edge: ScenarioEdge | null;
  isOpen: boolean;
  allNodes: ScenarioNode[];
  edges: ScenarioEdge[];
  onClose: () => void;
  onUpdateEdge: (edge: ScenarioEdge) => void;
  onDeleteEdge: (edgeId: string) => void;
  onJumpToNode: (nodeId: string) => void;
}

export function EdgeInspectorDrawer({
  edge,
  isOpen,
  allNodes,
  edges,
  onClose,
  onUpdateEdge,
  onDeleteEdge,
  onJumpToNode,
}: EdgeInspectorDrawerProps) {
  if (!edge) return null;

  const sourceNode = allNodes.find((n) => n.id === edge.source);
  const targetNode = allNodes.find((n) => n.id === edge.target);

  return (
    <>
      {/* Backdrop overlay */}

      {/* Floating edge inspector panel */}
      <aside
        aria-label="Chi tiết nhánh rẽ"
        className={`absolute right-0 top-0 bottom-0 z-40 flex min-w-0 w-full max-w-md flex-col overflow-hidden border-l border-line bg-paper shadow-luxury transition-transform duration-300 ease-out ${
          isOpen ? "translate-x-0" : "translate-x-full"
        }`}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-line px-5 py-4 bg-canvas/50">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-warn-edge bg-warn-soft text-warn">
              <GitBranch className="h-4 w-4" />
            </span>
            <div>
              <h2 className="font-display text-sm font-bold text-ink">
                Nhánh rẽ {edge.id}
              </h2>
              <p className="text-xs text-muted">Điều kiện phản hồi của khách hàng</p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng chi tiết nhánh"
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-paper text-ink2 hover:bg-mist hover:text-ink"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>

        {/* Content */}
        <div className="min-h-0 min-w-0 flex-1 overflow-x-hidden overflow-y-auto p-5 space-y-4 text-xs">
          {/* Source and Target summary */}
          <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-3 rounded-xl border border-line bg-canvas p-3">
            <div className="min-w-0">
              <span className="text-[10px] uppercase font-bold text-muted block">
                Từ bước
              </span>
              <button
                type="button"
                onClick={() => onJumpToNode(edge.source)}
                className="block w-full whitespace-normal text-left font-bold leading-relaxed text-ink [overflow-wrap:anywhere] hover:text-blue"
              >
                {sourceNode ? `${sourceNode.id} - ${sourceNode.title}` : edge.source}
              </button>
            </div>

            <ArrowRight className="h-4 w-4 shrink-0 text-muted" />

            <div className="min-w-0 text-right">
              <span className="text-[10px] uppercase font-bold text-muted block">
                Đến bước
              </span>
              <button
                type="button"
                onClick={() => onJumpToNode(edge.target)}
                className="block w-full whitespace-normal text-right font-bold leading-relaxed text-ink [overflow-wrap:anywhere] hover:text-blue"
              >
                {targetNode ? `${targetNode.id} - ${targetNode.title}` : edge.target}
              </button>
            </div>
          </div>

          <label className="block text-xs font-semibold text-ink2">Bước nguồn của nhánh
            <select aria-label="Bước nguồn của nhánh" value={edge.source} onChange={e => onUpdateEdge({ ...edge, source: e.target.value })}
              className="mt-1 min-w-0 w-full max-w-full rounded-lg border border-line bg-paper p-2 text-xs text-ink">
              {allNodes.map(n => <option key={n.id} value={n.id}>{n.id} - {n.title}</option>)}
            </select>
          </label>
          {/* Intent */}
          <IntentSelect value={edge.intent} edges={edges} onChange={intent => onUpdateEdge({ ...edge, intent })} />

          {/* Condition description */}
          <div>
            <label className="block text-xs font-bold text-ink2 uppercase tracking-wider mb-1.5">
              Mô tả điều kiện (Condition)
            </label>
            <input
              type="text"
              value={edge.condition}
              aria-label="Điều kiện chuyển nhánh"
              onChange={(e) => onUpdateEdge({ ...edge, condition: e.target.value })}
              placeholder="VD: Khách hàng hỏi sâu về giá và lịch thanh toán đợt 1"
              className="w-full rounded-lg border border-line bg-paper px-3 py-2 text-xs text-ink focus:border-blue focus:outline-none"
            />
          </div>

          {/* Customer examples */}
          <div>
            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
              <label className="text-xs font-bold text-ink2 uppercase tracking-wider">
                Câu nói mẫu của AI khách hàng
              </label>
              <span className="text-[11px] text-muted">Mỗi dòng một câu</span>
            </div>
            <textarea
              rows={4}
              aria-label="Câu nói mẫu của AI khách hàng"
              value={edge.examples.join("\n")}
              onChange={(e) =>
                onUpdateEdge({
                  ...edge,
                  examples: e.target.value.split("\n"),
                })
              }
              placeholder="«Giá căn này hiện tại là bao nhiêu em?»&#10;«Có bớt thêm nếu anh thanh toán sớm không?»"
              className="w-full rounded-lg border border-line bg-paper p-3 font-mono text-xs text-ink focus:border-blue focus:outline-none"
            />
          </div>

          {/* Priority & Target selector */}
          <div className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-3 pt-2 border-t border-line">
            <div className="min-w-0">
              <label className="block text-xs font-bold text-ink2 uppercase tracking-wider mb-1.5">
                Độ ưu tiên
              </label>
              <input
                type="number"
                value={edge.priority}
                onChange={(e) =>
                  onUpdateEdge({ ...edge, priority: Number(e.target.value) || 0 })
                }
                className="w-full rounded-lg border border-line bg-paper px-3 py-1.5 text-xs text-ink focus:border-blue focus:outline-none"
              />
            </div>

            <div className="min-w-0">
              <label className="block text-xs font-bold text-ink2 uppercase tracking-wider mb-1.5">
                Chuyển bước đích
              </label>
              <select
                value={edge.target}
                aria-label="Bước đích của nhánh"
                onChange={(e) => onUpdateEdge({ ...edge, target: e.target.value })}
                className="min-w-0 w-full max-w-full rounded-lg border border-line bg-paper px-2 py-1.5 text-xs text-ink focus:border-blue focus:outline-none"
              >
                {allNodes.map((n) => (
                  <option key={n.id} value={n.id}>
                    {n.id} - {n.title}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Delete edge button */}
          <div className="pt-4 border-t border-line">
            <button
              type="button"
              onClick={() => {
                if (window.confirm("Bạn có chắc muốn xóa nhánh này?")) {
                  onDeleteEdge(edge.id);
                  onClose();
                }
              }}
              className="w-full flex items-center justify-center gap-1.5 rounded-lg border border-flag-edge bg-flag-soft py-2 text-xs font-semibold text-flag hover:bg-flag-soft/80"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Xóa nhánh này
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
