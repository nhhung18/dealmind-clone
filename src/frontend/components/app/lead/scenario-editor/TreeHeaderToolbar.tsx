"use client";

import React from "react";
import Link from "next/link";
import {
  Plus,
  Play,
  Save,
  CheckCircle2,
  AlertTriangle,
  Download,
  Upload,
  FileText,
  Share2,
  RefreshCw,
  FolderOpen,
  SlidersHorizontal,
} from "lucide-react";
import type { GateReport, ScenarioTree } from "./types";
import type { DocumentCatalog } from "../ProjectDocuments";

interface TreeHeaderToolbarProps {
  tree: ScenarioTree | null;
  gateReport: GateReport | null;
  isDirty: boolean;
  isSaving: boolean;
  selectedProjectId: string;
  catalog: DocumentCatalog | null;
  onSelectProject: (projectId: string) => void;
  onSaveDraft: () => void;
  onAddNode: () => void;
  onOpenGateReport: () => void;
  onOpenTestRun: () => void;
  onOpenPublish: () => void;
  onOpenDocModal: () => void;
  onExportJson: () => void;
  onImportJson: () => void;
  onCreateNew: () => void;
  onOpenLibrary: () => void;
  onRename: (title: string) => void;
}

export function TreeHeaderToolbar({
  tree,
  gateReport,
  isDirty,
  isSaving,
  selectedProjectId,
  catalog,
  onSelectProject,
  onSaveDraft,
  onAddNode,
  onOpenGateReport,
  onOpenTestRun,
  onOpenPublish,
  onOpenDocModal,
  onExportJson,
  onImportJson,
  onCreateNew,
  onOpenLibrary,
  onRename,
}: TreeHeaderToolbarProps) {
  const isApproved =
    !isDirty && (tree?.status === "approved" || Boolean(tree?.approval));

  const gatePassed = gateReport?.passed ?? false;
  const blockerCount = gateReport?.counts.blocker ?? 0;
  const warningCount = gateReport?.counts.warning ?? 0;

  return (
    <header className="border-b border-line bg-paper px-5 py-3 shadow-sm sm:px-7">
      <div className="flex flex-wrap items-center justify-between gap-4">
        {/* Left Side: Project & Scenario Title & Badges */}
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          {/* Project selector dropdown */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-muted uppercase tracking-wider">
              Dự án:
            </span>
            <select
              aria-label="Dự án kịch bản"
              value={selectedProjectId}
              onChange={(e) => onSelectProject(e.target.value)}
              className="rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs font-bold text-ink hover:border-blue focus:border-blue focus:outline-none"
            >
              {!catalog?.projects.length && <option value="">Chưa có dự án</option>}
              {catalog?.projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <div className="h-4 w-px bg-line hidden sm:block" />

          {/* Scenario Version & Status */}
          <div className="flex items-center gap-2">
            {tree ? <input aria-label="Tên cây kịch bản" value={tree.title} maxLength={160}
              onChange={e => onRename(e.target.value)}
              className="min-w-0 max-w-64 rounded border border-transparent bg-transparent px-1 py-1 font-display text-sm font-bold text-ink hover:border-line focus:border-blue focus:outline-none" />
              : <h1 className="font-display text-sm font-bold text-ink">Xưởng kịch bản</h1>}

            {tree?.version && (
              <span className="font-mono text-xs text-muted">
                {tree.version}
              </span>
            )}

            {isApproved ? (
              <span className="inline-flex items-center gap-1 rounded-md border border-ok-edge bg-ok-soft px-2 py-0.5 text-xs font-semibold text-ok">
                <CheckCircle2 className="h-3 w-3" />
                Đã duyệt &amp; công bố
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-md border border-warn-edge bg-warn-soft px-2 py-0.5 text-xs font-semibold text-warn">
                Bản nháp
              </span>
            )}
          </div>

          {/* Unsaved Changes Indicator */}
          {isDirty && (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-warn-edge bg-warn-soft px-2.5 py-0.5 text-xs font-semibold text-warn animate-pulse">
              <span className="h-1.5 w-1.5 rounded-full bg-warn" />
              Chưa lưu thay đổi
            </span>
          )}
        </div>

        {/* Right Side: Quick Stats & Main Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={onCreateNew} disabled={!selectedProjectId}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue px-3 py-2 text-xs font-bold text-white hover:bg-blue-hi disabled:opacity-50">
            <Plus className="h-4 w-4" />Tạo kịch bản mới
          </button>
          <button type="button" onClick={onOpenLibrary} disabled={!selectedProjectId}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-2 text-xs font-semibold text-ink hover:bg-mist disabled:opacity-50">
            <FolderOpen className="h-4 w-4" />Kho cây kịch bản
          </button>
          {/* Quick Stats Pills */}
          {tree && (
            <div className="hidden lg:flex items-center gap-2 mr-2 font-mono text-xs text-muted">
              <span className="rounded bg-canvas border border-line px-2 py-1">
                <b className="text-ink font-semibold">{tree.nodes.length}</b> bước
              </span>
              <span className="rounded bg-canvas border border-line px-2 py-1">
                <b className="text-ink font-semibold">{tree.edges.length}</b> nhánh
              </span>
              <span className="rounded bg-canvas border border-line px-2 py-1">
                <b className="text-ink font-semibold">{tree.claims.length}</b> claim
              </span>
            </div>
          )}

          {/* Gate status button */}
          <button
            type="button"
            onClick={onOpenGateReport}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
              gatePassed
                ? "border-ok-edge bg-ok-soft text-ok hover:bg-ok-soft/80"
                : blockerCount > 0
                ? "border-flag-edge bg-flag-soft text-flag hover:bg-flag-soft/80"
                : "border-line bg-paper text-ink2 hover:bg-mist"
            }`}
          >
            {gatePassed ? (
              <CheckCircle2 className="h-3.5 w-3.5 text-ok" />
            ) : (
              <AlertTriangle className="h-3.5 w-3.5" />
            )}
            <span>
              {gatePassed
                ? "Cổng đo: Đạt"
                : blockerCount > 0
                ? `${blockerCount} lỗi chặn`
                : warningCount > 0
                ? `${warningCount} cảnh báo`
                : "Kiểm tra cổng đo"}
            </span>
          </button>

          {/* Test Run button */}
          <button
            type="button"
            onClick={onOpenTestRun}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-2.5 py-1.5 text-xs font-semibold text-ink2 hover:border-blue hover:text-blue hover:bg-blue-soft transition-colors"
          >
            <Play className="h-3.5 w-3.5 text-blue" />
            <span>Xem trước</span>
          </button>

          {/* Add Step button */}
          <button
            type="button"
            onClick={onAddNode}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-2.5 py-1.5 text-xs font-semibold text-ink hover:bg-mist transition-colors"
          >
            <Plus className="h-3.5 w-3.5 text-blue" />
            <span>Thêm bước</span>
          </button>

          {/* Document & Auto-build AI Modal button */}
          <button
            type="button"
            onClick={onOpenDocModal}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-2.5 py-1.5 text-xs font-semibold text-ink2 hover:bg-mist transition-colors"
            title="Quản lý tài liệu dự án, trích xuất Claim và sinh cây bằng AI"
          >
            <FileText className="h-3.5 w-3.5 text-muted" />
            <span className="hidden sm:inline">Tài liệu &amp; Claim</span>
          </button>

          {/* Export / Import */}
          <div className="flex items-center rounded-lg border border-line bg-paper">
            <button
              type="button"
              onClick={onExportJson}
              title="Xuất file JSON kịch bản"
              className="p-1.5 text-muted hover:text-ink transition-colors"
            >
              <Download className="h-3.5 w-3.5" />
            </button>
            <div className="h-3 w-px bg-line" />
            <button
              type="button"
              onClick={onImportJson}
              title="Nhập kịch bản từ file JSON"
              className="p-1.5 text-muted hover:text-ink transition-colors"
            >
              <Upload className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Save Draft Button */}
          <button
            type="button"
            onClick={onSaveDraft}
            disabled={isSaving || !tree || !isDirty}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
              isDirty
                ? "border-blue bg-blue text-paper hover:bg-blue-hi"
                : "border-line bg-paper text-muted hover:bg-mist"
            }`}
          >
            <Save className="h-3.5 w-3.5" />
            <span>{isSaving ? "Đang lưu…" : "Lưu nháp"}</span>
          </button>

          {/* Publish / Approve button */}
          <button
            type="button"
            onClick={onOpenPublish}
            disabled={!tree || isDirty}
            className={`inline-flex items-center gap-1.5 rounded-lg border px-3.5 py-1.5 text-xs font-bold transition-colors ${
              isApproved
                ? "border-ok-edge bg-ok-soft text-ok cursor-default"
                : gatePassed
                ? "border-ok bg-ok text-paper hover:opacity-90"
                : "border-warn bg-warn text-paper hover:opacity-90"
            }`}
          >
            <Share2 className="h-3.5 w-3.5" />
            <span>{isApproved ? "Đã công bố" : "Duyệt & Công bố"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
