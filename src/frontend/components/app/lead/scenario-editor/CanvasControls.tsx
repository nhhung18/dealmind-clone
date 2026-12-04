"use client";

import React, { useState } from "react";
import {
  ZoomIn,
  ZoomOut,
  Maximize2,
  Search,
  X,
  Map as MapIcon,
  MessageSquare,
  ChevronLeft,
  ChevronRight,
  BarChart3,
  Home,
  AlertCircle,
  FolderMinus,
  FolderPlus,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";
import type { HealthFilter, NodeKind, RoleFilter, TreeStatistics } from "./types";
import { NODE_KIND_MAP, SCENARIO_ROLES } from "./utils";

interface CanvasControlsProps {
  zoom: number;
  showEdgeLabels: boolean;
  showMinimap: boolean;
  searchQuery: string;
  filterKind?: NodeKind | "all";
  filterRole: RoleFilter;
  filterHealth: HealthFilter;
  matchedCount: number;
  totalNodesCount: number;
  currentMatchIndex: number;
  statistics?: TreeStatistics;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onFitScreen: () => void;
  onToggleEdgeLabels: (show: boolean) => void;
  onToggleMinimap: (show: boolean) => void;
  onSearchChange: (query: string) => void;
  onFilterKindChange?: (kind: NodeKind | "all") => void;
  onFilterRoleChange: (role: RoleFilter) => void;
  onFilterHealthChange: (health: HealthFilter) => void;
  onNextMatch: () => void;
  onPrevMatch: () => void;
  onJumpToRoot?: () => void;
  onJumpToNextIssue?: () => void;
  onCollapseAll?: () => void;
  onExpandAll?: () => void;
  collapsedCount?: number;
}

export function CanvasControls({
  zoom,
  showEdgeLabels,
  showMinimap,
  searchQuery,
  filterKind,
  filterRole,
  filterHealth,
  matchedCount,
  totalNodesCount,
  currentMatchIndex,
  statistics,
  onZoomIn,
  onZoomOut,
  onFitScreen,
  onToggleEdgeLabels,
  onToggleMinimap,
  onSearchChange,
  onFilterKindChange,
  onFilterRoleChange,
  onFilterHealthChange,
  onNextMatch,
  onPrevMatch,
  onJumpToRoot,
  onJumpToNextIssue,
  onCollapseAll,
  onExpandAll,
  collapsedCount = 0,
}: CanvasControlsProps) {
  const [showStatsModal, setShowStatsModal] = useState(false);
  const isFilterActive =
    searchQuery.trim().length > 0 ||
    filterRole !== "all" ||
    filterHealth !== "all" ||
    (filterKind && filterKind !== "all");

  const resetAllFilters = () => {
    onSearchChange("");
    onFilterRoleChange("all");
    onFilterHealthChange("all");
    if (onFilterKindChange) onFilterKindChange("all");
  };

  return (
    <div className="canvas-control absolute left-4 bottom-4 z-20 flex max-w-[calc(100%-2rem)] flex-col gap-2 pointer-events-auto">
      {/* Statistics Modal / Popover */}
      {showStatsModal && statistics && (
        <div
          role="dialog"
          aria-label="Thống kê cây kịch bản"
          className="mb-1 w-80 rounded-2xl border border-line bg-paper/95 p-4 shadow-card backdrop-blur-md animate-in fade-in slide-in-from-bottom-2 duration-150"
        >
          <div className="flex items-center justify-between border-b border-line pb-2">
            <div className="flex items-center gap-1.5 font-bold text-xs text-ink">
              <BarChart3 className="h-4 w-4 text-blue" />
              <span>Thống kê kịch bản ({statistics.totalNodes} bước)</span>
            </div>
            <button
              type="button"
              onClick={() => setShowStatsModal(false)}
              className="rounded p-1 text-muted hover:bg-mist hover:text-ink transition-colors"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* By Status */}
          <div className="mt-3">
            <span className="text-[10px] font-bold uppercase tracking-wider text-muted">
              Theo trạng thái chất lượng
            </span>
            <div className="mt-1.5 grid grid-cols-3 gap-1.5">
              <button
                type="button"
                onClick={() => {
                  onFilterHealthChange(filterHealth === "ok" ? "all" : "ok");
                  setShowStatsModal(false);
                }}
                className={`flex flex-col items-center justify-center rounded-lg border p-2 text-center transition-all ${
                  filterHealth === "ok"
                    ? "border-ok bg-ok-soft ring-2 ring-ok/30"
                    : "border-ok-edge bg-ok-soft/50 hover:bg-ok-soft"
                }`}
              >
                <div className="flex items-center gap-1 text-[11px] font-bold text-ok">
                  <CheckCircle2 className="h-3 w-3" />
                  <span>Ổn</span>
                </div>
                <span className="font-mono text-sm font-extrabold text-ok">
                  {statistics.byStatus.ok}
                </span>
              </button>

              <button
                type="button"
                onClick={() => {
                  onFilterHealthChange(filterHealth === "warning" ? "all" : "warning");
                  setShowStatsModal(false);
                }}
                className={`flex flex-col items-center justify-center rounded-lg border p-2 text-center transition-all ${
                  filterHealth === "warning"
                    ? "border-warn bg-warn-soft ring-2 ring-warn/30"
                    : "border-warn-edge bg-warn-soft/50 hover:bg-warn-soft"
                }`}
              >
                <div className="flex items-center gap-1 text-[11px] font-bold text-warn">
                  <AlertTriangle className="h-3 w-3" />
                  <span>Xem lại</span>
                </div>
                <span className="font-mono text-sm font-extrabold text-warn">
                  {statistics.byStatus.warning}
                </span>
              </button>

              <button
                type="button"
                onClick={() => {
                  onFilterHealthChange(filterHealth === "error" ? "all" : "error");
                  setShowStatsModal(false);
                }}
                className={`flex flex-col items-center justify-center rounded-lg border p-2 text-center transition-all ${
                  filterHealth === "error"
                    ? "border-flag bg-flag-soft ring-2 ring-flag/30"
                    : "border-flag-edge bg-flag-soft/50 hover:bg-flag-soft"
                }`}
              >
                <div className="flex items-center gap-1 text-[11px] font-bold text-flag">
                  <AlertCircle className="h-3 w-3" />
                  <span>Cần sửa</span>
                </div>
                <span className="font-mono text-sm font-extrabold text-flag">
                  {statistics.byStatus.error}
                </span>
              </button>
            </div>
          </div>

          {/* By Role */}
          <div className="mt-3.5">
            <span className="text-[10px] font-bold uppercase tracking-wider text-muted">
              Theo vai trò hội thoại
            </span>
            <div className="mt-1.5 grid grid-cols-2 gap-1.5">
              {(Object.keys(SCENARIO_ROLES) as RoleFilter[])
                .filter((r): r is Exclude<RoleFilter, "all"> => r !== "all")
                .map((role) => {
                  const roleConfig = SCENARIO_ROLES[role];
                  const count = statistics.byRole[role] || 0;
                  const isSelected = filterRole === role;
                  return (
                    <button
                      key={role}
                      type="button"
                      onClick={() => {
                        onFilterRoleChange(isSelected ? "all" : role);
                        setShowStatsModal(false);
                      }}
                      className={`flex items-center justify-between rounded-lg border px-2.5 py-1.5 text-xs transition-all ${
                        isSelected
                          ? "border-blue bg-blue-soft ring-2 ring-blue/30 font-bold"
                          : "border-line bg-canvas hover:bg-mist"
                      }`}
                    >
                      <div className="flex items-center gap-1.5">
                        <span className={`h-2 w-2 rounded-full ${roleConfig.dotClass}`} />
                        <span className="text-ink">{roleConfig.label}</span>
                      </div>
                      <span className="font-mono text-xs font-semibold text-muted">
                        {count}
                      </span>
                    </button>
                  );
                })}
            </div>
          </div>

          {isFilterActive && (
            <div className="mt-3 border-t border-line pt-2 text-center">
              <button
                type="button"
                onClick={resetAllFilters}
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue hover:underline"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Đặt lại tất cả bộ lọc</span>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Main Controls Row */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Zoom & View Controls Pill */}
        <div className="flex items-center gap-1 rounded-xl border border-line bg-paper/90 p-1.5 shadow-card backdrop-blur-md">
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
          <span className="w-11 text-center font-mono text-xs font-semibold text-ink2">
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

          <div className="mx-0.5 h-4 w-px bg-line" />

          {/* Jump to Root Node */}
          {onJumpToRoot && (
            <button
              type="button"
              onClick={onJumpToRoot}
              title="Về bước mở đầu (Root)"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-transparent text-ink2 hover:border-line hover:bg-mist hover:text-ink transition-colors"
            >
              <Home className="h-4 w-4" />
            </button>
          )}

          {/* Jump to Next Problem Node */}
          {onJumpToNextIssue && statistics && (statistics.byStatus.error > 0 || statistics.byStatus.warning > 0) && (
            <button
              type="button"
              onClick={onJumpToNextIssue}
              title="Tới bước có cảnh báo hoặc lỗi"
              className={`flex items-center gap-1 rounded-lg border px-2 py-1 text-xs font-semibold transition-colors ${
                statistics.byStatus.error > 0
                  ? "border-flag-edge bg-flag-soft text-flag hover:bg-flag-soft/80"
                  : "border-warn-edge bg-warn-soft text-warn hover:bg-warn-soft/80"
              }`}
            >
              <AlertCircle className="h-3.5 w-3.5" />
              <span>{statistics.byStatus.error || statistics.byStatus.warning}</span>
            </button>
          )}

          <div className="mx-0.5 h-4 w-px bg-line" />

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

          {/* Collapse/Expand All branches */}
          {onCollapseAll && onExpandAll && (
            <>
              <div className="mx-0.5 h-4 w-px bg-line" />
              {collapsedCount > 0 ? (
                <button
                  type="button"
                  onClick={onExpandAll}
                  title="Mở rộng tất cả các nhánh"
                  className="flex items-center gap-1 rounded-lg border border-warn-edge bg-warn-soft px-2 py-1 text-xs font-semibold text-warn hover:bg-warn-soft/80 transition-colors"
                >
                  <FolderPlus className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Mở ({collapsedCount})</span>
                </button>
              ) : (
                <button
                  type="button"
                  onClick={onCollapseAll}
                  title="Thu gọn các nhánh để quan sát tổng quan"
                  className="flex items-center gap-1 rounded-lg border border-transparent px-2 py-1 text-xs font-medium text-muted hover:border-line hover:bg-mist hover:text-ink transition-colors"
                >
                  <FolderMinus className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Thu gọn</span>
                </button>
              )}
            </>
          )}

          {/* Toggle Statistics */}
          {statistics && (
            <button
              type="button"
              onClick={() => setShowStatsModal(!showStatsModal)}
              title="Xem thống kê số lượng bước theo vai trò và trạng thái"
              className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                showStatsModal
                  ? "border-blue bg-blue-soft text-blue font-bold"
                  : "border-transparent text-muted hover:bg-mist hover:text-ink"
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Thống kê</span>
            </button>
          )}
        </div>

        {/* Search & Multi-Filter Pill */}
        <div className="flex items-center gap-1.5 rounded-xl border border-line bg-paper/90 p-1.5 shadow-card backdrop-blur-md">
          {/* Search Input */}
          <div className="relative flex items-center">
            <Search className="absolute left-2.5 h-3.5 w-3.5 text-muted pointer-events-none" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Tìm tên bước, lời thoại, dữ kiện..."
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

          {/* Filter by Business Role (Mở đầu, Tư vấn, Khách hỏi, Phản bác, Câu chốt, Từ chối khéo) */}
          <select
            value={filterRole}
            onChange={(e) => onFilterRoleChange(e.target.value as RoleFilter)}
            className={`h-8 rounded-lg border px-2 text-xs transition-colors focus:border-blue focus:outline-none ${
              filterRole !== "all"
                ? "border-blue bg-blue-soft text-blue font-semibold"
                : "border-line bg-canvas text-ink"
            }`}
            title="Lọc bước theo vai trò hội thoại"
          >
            <option value="all">Tất cả vai trò</option>
            <option value="mo_dau">Mở đầu</option>
            <option value="tu_van">Tư vấn</option>
            <option value="khach_hoi">Khách hỏi</option>
            <option value="phan_bac">Phản bác</option>
            <option value="cau_chot">Câu chốt</option>
            <option value="tu_choi">Từ chối khéo</option>
          </select>

          {/* Filter by Health / Quality Status (Ổn, Xem lại, Cần sửa) */}
          <select
            value={filterHealth}
            onChange={(e) => onFilterHealthChange(e.target.value as HealthFilter)}
            className={`h-8 rounded-lg border px-2 text-xs transition-colors focus:border-blue focus:outline-none ${
              filterHealth === "error"
                ? "border-flag-edge bg-flag-soft text-flag font-semibold"
                : filterHealth === "warning"
                ? "border-warn-edge bg-warn-soft text-warn font-semibold"
                : filterHealth === "ok"
                ? "border-ok-edge bg-ok-soft text-ok font-semibold"
                : "border-line bg-canvas text-ink"
            }`}
            title="Lọc bước theo trạng thái chất lượng"
          >
            <option value="all">Tất cả trạng thái</option>
            <option value="ok">Ổn (Đạt chuẩn)</option>
            <option value="warning">Xem lại (Cảnh báo)</option>
            <option value="error">Cần sửa (Có lỗi)</option>
          </select>

          {/* Reset Filters button if active */}
          {isFilterActive && (
            <button
              type="button"
              onClick={resetAllFilters}
              title="Xóa toàn bộ bộ lọc và tìm kiếm"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-canvas text-muted hover:bg-mist hover:text-ink transition-colors"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>
          )}

          {/* Matches counter badge */}
          {isFilterActive && (
            <span className="font-mono text-[11px] font-semibold text-muted px-1.5 hidden md:inline">
              {matchedCount}/{totalNodesCount} bước
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
