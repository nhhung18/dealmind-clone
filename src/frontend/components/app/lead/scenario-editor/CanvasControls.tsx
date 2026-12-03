"use client";

import React from "react";
import {
  ZoomIn,
  ZoomOut,
  Maximize2,
  Search,
  X,
  Filter,
  Map as MapIcon,
  MessageSquare,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import type { NodeKind } from "./types";
import { NODE_KIND_MAP } from "./utils";

interface CanvasControlsProps {
  zoom: number;
  showEdgeLabels: boolean;
  showMinimap: boolean;
  searchQuery: string;
  filterKind: NodeKind | "all";
  matchedCount: number;
  currentMatchIndex: number;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitScreen: () => void;
  onToggleEdgeLabels: (show: boolean) => void;
  onToggleMinimap: (show: boolean) => void;
  onSearchChange: (query: string) => void;
  onFilterKindChange: (kind: NodeKind | "all") => void;
  onNextMatch: () => void;
  onPrevMatch: () => void;
}

export function CanvasControls({
  zoom,
  showEdgeLabels,
  showMinimap,
  searchQuery,
  filterKind,
  matchedCount,
  currentMatchIndex,
  onZoomIn,
  onZoomOut,
  onFitScreen,
  onToggleEdgeLabels,
  onToggleMinimap,
  onSearchChange,
  onFilterKindChange,
  onNextMatch,
  onPrevMatch,
}: CanvasControlsProps) {
  return (
    <div className="canvas-control absolute left-4 bottom-4 z-20 flex max-w-[calc(100%-2rem)] flex-wrap items-center gap-2">
      {/* Floating Toolbar Pill */}
      <div className="flex items-center gap-1.5 rounded-xl border border-line bg-paper/90 p-1.5 shadow-card backdrop-blur-md">
        {/* Zoom Out */}
        <button
          type="button"
          onClick={onZoomOut}
          title="Thu nhỏ (−)"
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-ink2 hover:border-line hover:bg-mist hover:text-ink transition-colors"
        >
          <ZoomOut className="h-4 w-4" />
        </button>

        {/* Zoom Percentage */}
        <span className="w-12 text-center font-mono text-xs font-semibold text-ink2">
          {Math.round(zoom * 100)}%
        </span>

        {/* Zoom In */}
        <button
          type="button"
          onClick={onZoomIn}
          title="Phóng to (+)"
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-ink2 hover:border-line hover:bg-mist hover:text-ink transition-colors"
        >
          <ZoomIn className="h-4 w-4" />
        </button>

        {/* Fit to screen */}
        <button
          type="button"
          onClick={onFitScreen}
          title="Vừa toàn màn hình"
          className="flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-ink2 hover:border-line hover:bg-mist hover:text-ink transition-colors"
        >
          <Maximize2 className="h-4 w-4" />
        </button>

        <div className="mx-1 h-4 w-px bg-line" />

        {/* Toggle Edge Customer Labels */}
        <button
          type="button"
          onClick={() => onToggleEdgeLabels(!showEdgeLabels)}
          title={
            showEdgeLabels
              ? "Ẩn câu nói của khách trên nhánh"
              : "Hiện câu nói của khách trên nhánh"
          }
          className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
            showEdgeLabels
              ? "border-warn/40 bg-warn-soft text-warn font-semibold"
              : "border-transparent text-muted hover:bg-mist hover:text-ink"
          }`}
        >
          <MessageSquare className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Lời khách</span>
        </button>

        {/* Toggle Minimap */}
        <button
          type="button"
          onClick={() => onToggleMinimap(!showMinimap)}
          title={showMinimap ? "Ẩn bản đồ thu nhỏ" : "Hiện bản đồ thu nhỏ"}
          className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
            showMinimap
              ? "border-blue-edge bg-blue-soft text-blue font-semibold"
              : "border-transparent text-muted hover:bg-mist hover:text-ink"
          }`}
        >
          <MapIcon className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Bản đồ</span>
        </button>
      </div>

      {/* Search & Filter Pill */}
      <div className="flex items-center gap-1.5 rounded-xl border border-line bg-paper/90 p-1.5 shadow-card backdrop-blur-md">
        {/* Search Input */}
        <div className="relative flex items-center">
          <Search className="absolute left-2.5 h-3.5 w-3.5 text-muted pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Tìm bước hoặc dữ kiện..."
            className="h-8 w-44 rounded-lg border border-line bg-canvas pl-8 pr-16 text-xs text-ink placeholder:text-muted focus:border-blue focus:bg-paper focus:outline-none focus:ring-1 focus:ring-blue transition-all sm:w-56"
          />

          {searchQuery && (
            <div className="absolute right-1 flex items-center gap-0.5">
              {matchedCount > 0 ? (
                <span className="font-mono text-[10px] font-semibold text-blue px-1">
                  {currentMatchIndex + 1}/{matchedCount}
                </span>
              ) : (
                <span className="font-mono text-[10px] text-muted px-1">0/0</span>
              )}

              {matchedCount > 1 && (
                <>
                  <button
                    type="button"
                    onClick={onPrevMatch}
                    title="Khớp trước đó"
                    className="flex h-5 w-5 items-center justify-center rounded text-muted hover:text-ink"
                  >
                    <ChevronLeft className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    onClick={onNextMatch}
                    title="Khớp tiếp theo"
                    className="flex h-5 w-5 items-center justify-center rounded text-muted hover:text-ink"
                  >
                    <ChevronRight className="h-3 w-3" />
                  </button>
                </>
              )}

              <button
                type="button"
                onClick={() => onSearchChange("")}
                className="flex h-5 w-5 items-center justify-center rounded text-muted hover:text-ink"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          )}
        </div>

        {/* Filter by Kind */}
        <div className="flex items-center">
          <select
            value={filterKind}
            onChange={(e) =>
              onFilterKindChange(e.target.value as NodeKind | "all")
            }
            className="h-8 rounded-lg border border-line bg-canvas px-2 text-xs text-ink focus:border-blue focus:outline-none"
          >
            <option value="all">Tất cả loại bước</option>
            {(Object.keys(NODE_KIND_MAP) as NodeKind[]).map((k) => (
              <option key={k} value={k}>
                {NODE_KIND_MAP[k].label}
              </option>
            ))}
          </select>
        </div>
      </div>
    </div>
  );
}
