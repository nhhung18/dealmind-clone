"use client";

import React, { useState } from "react";
import { IntentSelect } from "./IntentSelect";
import {
  X,
  FileText,
  GitBranch,
  ShieldAlert,
  Trash2,
  Copy,
  Plus,
  Play,
  ArrowRight,
  ExternalLink,
  Check,
  AlertCircle,
  HelpCircle,
  Flag,
} from "lucide-react";
import type {
  Claim,
  NodeKind,
  ScenarioEdge,
  ScenarioNode,
  Tone,
  Topic,
} from "./types";
import {
  NODE_KIND_MAP,
  TONE_LABELS,
  TOPIC_LABELS,
  fillUtteranceTemplate,
} from "./utils";

interface NodeInspectorDrawerProps {
  node: ScenarioNode | null;
  isOpen: boolean;
  claims: Claim[];
  allNodes: ScenarioNode[];
  edges: ScenarioEdge[];
  isRoot: boolean;
  onClose: () => void;
  onUpdateNode: (updated: ScenarioNode) => void;
  onDeleteNode: (nodeId: string) => void;
  onDuplicateNode: (nodeId: string) => void;
  onSetRoot: (nodeId: string) => void;
  onAddEdge: (sourceId: string, targetId: string) => void;
  onUpdateEdge: (updatedEdge: ScenarioEdge) => void;
  onDeleteEdge: (edgeId: string) => void;
  onJumpToNode: (nodeId: string) => void;
}

type TabType = "properties" | "dialogue" | "branches" | "actions";

export function NodeInspectorDrawer({
  node,
  isOpen,
  claims,
  allNodes,
  edges,
  isRoot,
  onClose,
  onUpdateNode,
  onDeleteNode,
  onDuplicateNode,
  onSetRoot,
  onAddEdge,
  onUpdateEdge,
  onDeleteEdge,
  onJumpToNode,
}: NodeInspectorDrawerProps) {
  const [activeTab, setActiveTab] = useState<TabType>("properties");
  const [newGuardrail, setNewGuardrail] = useState("");
  const [showClaimPicker, setShowClaimPicker] = useState(false);

  if (!node) return null;

  const outgoingEdges = edges.filter((e) => e.source === node.id);
  const incomingEdges = edges.filter((e) => e.target === node.id);
  const kindConfig = NODE_KIND_MAP[node.kind] || NODE_KIND_MAP.probe;

  const filledText = fillUtteranceTemplate(
    node.utterance_template,
    node.allowed_claims,
    claims
  );

  const handleFieldChange = <K extends keyof ScenarioNode>(
    key: K,
    value: ScenarioNode[K]
  ) => {
    onUpdateNode({
      ...node,
      [key]: value,
    });
  };

  const handleToneChange = (toneLabel: Tone) => {
    onUpdateNode({
      ...node,
      tone: {
        ...node.tone,
        label: toneLabel,
      },
    });
  };

  const handleIntensityChange = (intensity: 1 | 2 | 3) => {
    onUpdateNode({
      ...node,
      tone: {
        ...node.tone,
        intensity,
      },
    });
  };

  const handleAddGuardrail = () => {
    if (!newGuardrail.trim()) return;
    handleFieldChange("guardrails", [...node.guardrails, newGuardrail.trim()]);
    setNewGuardrail("");
  };

  const handleRemoveGuardrail = (index: number) => {
    const updated = [...node.guardrails];
    updated.splice(index, 1);
    handleFieldChange("guardrails", updated);
  };

  const handleToggleClaim = (claimId: string) => {
    const current = new Set(node.allowed_claims);
    if (current.has(claimId)) {
      current.delete(claimId);
    } else {
      current.add(claimId);
    }
    handleFieldChange("allowed_claims", Array.from(current));
  };

  return (
    <>
      {/* Backdrop overlay */}

      {/* Slide-over Drawer Panel */}
      <aside
        aria-label="Chi tiết bước kịch bản"
        className={`absolute right-0 top-0 bottom-0 z-40 flex w-full max-w-lg flex-col border-l border-line bg-paper shadow-luxury transition-transform duration-300 ease-out sm:max-w-xl ${
          isOpen ? "translate-x-0" : "translate-x-full"
        }`}
      >
        {/* Drawer Header */}
        <div className="flex items-center justify-between border-b border-line px-5 py-4 bg-canvas/50">
          <div className="flex items-center gap-2.5 min-w-0">
            <span
              className={`rounded-lg border px-2 py-1 text-xs font-bold ${kindConfig.badgeClass}`}
            >
              {kindConfig.label}
            </span>
            <div className="min-w-0">
              <h2 className="truncate font-display text-base font-bold text-ink">
                {node.title || "Chưa đặt tên bước"}
              </h2>
              <p className="text-xs text-muted">
                {isRoot ? "Bước mở đầu kịch bản" : "Bước trong luồng hội thoại"}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng bảng chi tiết"
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-paper text-ink2 hover:bg-mist hover:text-ink transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* In-place Quick Fix Alert Strip for Node Issues */}
        {(outgoingEdges.length === 0 && !node.is_terminal) && (
          <div className="flex items-center justify-between gap-2 border-b border-flag-edge bg-flag-soft px-5 py-2.5 text-xs text-flag">
            <div className="flex items-center gap-2 min-w-0">
              <AlertCircle className="h-4 w-4 shrink-0 text-flag" />
              <span className="font-semibold truncate">
                Bước này là nút cụt (chưa có nhánh đi tiếp).
              </span>
            </div>
            <button
              type="button"
              onClick={() => handleFieldChange("is_terminal", true)}
              className="shrink-0 rounded-md bg-flag px-2.5 py-1 text-[11px] font-bold text-paper hover:opacity-90"
            >
              Đặt làm nút kết
            </button>
          </div>
        )}

        {(!node.utterance_template || node.utterance_template.trim().length < 5) && (
          <div className="flex items-center justify-between gap-2 border-b border-flag-edge bg-flag-soft px-5 py-2.5 text-xs text-flag">
            <div className="flex items-center gap-2 min-w-0">
              <AlertCircle className="h-4 w-4 shrink-0 text-flag" />
              <span className="font-semibold truncate">
                Chưa có câu trả lời chuẩn cho Sale.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setActiveTab("dialogue")}
              className="shrink-0 rounded-md bg-flag px-2.5 py-1 text-[11px] font-bold text-paper hover:opacity-90"
            >
              Thêm câu chuẩn
            </button>
          </div>
        )}

        {/* Tab Navigation */}
        <div className="flex border-b border-line bg-paper px-5">
          <button
            type="button"
            onClick={() => setActiveTab("properties")}
            className={`border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === "properties"
                ? "border-blue text-blue"
                : "border-transparent text-muted hover:text-ink"
            }`}
          >
            Thuộc tính
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("dialogue")}
            className={`border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === "dialogue"
                ? "border-blue text-blue"
                : "border-transparent text-muted hover:text-ink"
            }`}
          >
            Lời thoại &amp; Dữ liệu ({node.allowed_claims.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("branches")}
            className={`border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === "branches"
                ? "border-blue text-blue"
                : "border-transparent text-muted hover:text-ink"
            }`}
          >
            Nhánh rẽ ({outgoingEdges.length})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("actions")}
            className={`border-b-2 px-3 py-2.5 text-xs font-semibold transition-colors ${
              activeTab === "actions"
                ? "border-blue text-blue"
                : "border-transparent text-muted hover:text-ink"
            }`}
          >
            Thao tác
          </button>
        </div>

        {/* Tab Contents - Scrollable */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {/* TAB 1: PROPERTIES */}
          {activeTab === "properties" && (
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-ink2 mb-1.5 uppercase tracking-wider">
                  Tiêu đề bước
                </label>
                <input
                  type="text"
                  value={node.title}
                  aria-label="Tiêu đề bước"
                  onChange={(e) => handleFieldChange("title", e.target.value)}
                  placeholder="VD: Chào mở đầu & Định vị Sunrise"
                  className="w-full rounded-lg border border-line bg-paper px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-blue focus:outline-none focus:ring-1 focus:ring-blue"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-bold text-ink2 mb-1.5 uppercase tracking-wider">
                    Loại bước (Kind)
                  </label>
                  <select
                    value={node.kind}
                    aria-label="Loại bước"
                    onChange={(e) =>
                      handleFieldChange("kind", e.target.value as NodeKind)
                    }
                    className="w-full rounded-lg border border-line bg-paper px-3 py-2 text-sm text-ink focus:border-blue focus:outline-none"
                  >
                    {(Object.keys(NODE_KIND_MAP) as NodeKind[]).map((k) => (
                      <option key={k} value={k}>
                        {NODE_KIND_MAP[k].label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-ink2 mb-1.5 uppercase tracking-wider">
                    Chủ đề (Topic)
                  </label>
                  <select
                    value={node.topic || ""}
                    aria-label="Chủ đề bước"
                    onChange={(e) =>
                      handleFieldChange(
                        "topic",
                        (e.target.value || null) as Topic | null
                      )
                    }
                    className="w-full rounded-lg border border-line bg-paper px-3 py-2 text-sm text-ink focus:border-blue focus:outline-none"
                  >
                    <option value="">Tự động suy ra</option>
                    {(Object.keys(TOPIC_LABELS) as Topic[]).map((tp) => (
                      <option key={tp} value={tp}>
                        {TOPIC_LABELS[tp]}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="rounded-xl border border-line bg-canvas p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-ink2 uppercase tracking-wider">
                    Giọng điệu (Tone)
                  </label>
                  <span className="text-xs text-muted">
                    {TONE_LABELS[node.tone.label]} · Mức {node.tone.intensity}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  {(Object.keys(TONE_LABELS) as Tone[]).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => handleToneChange(t)}
                      className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium text-left transition-colors ${
                        node.tone.label === t
                          ? "border-blue bg-blue-soft text-blue font-semibold"
                          : "border-line bg-paper text-ink2 hover:border-blue-edge"
                      }`}
                    >
                      {TONE_LABELS[t]}
                    </button>
                  ))}
                </div>

                <div className="pt-2 border-t border-line">
                  <div className="flex items-center justify-between text-xs text-ink2 mb-1">
                    <span>Cường độ cảm xúc:</span>
                    <span className="font-semibold text-blue">
                      {node.tone.intensity === 1
                        ? "1 · Nhẹ nhàng"
                        : node.tone.intensity === 2
                        ? "2 · Tiêu chuẩn"
                        : "3 · Mạnh / Quyết liệt"}
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    {[1, 2, 3].map((lvl) => (
                      <button
                        key={lvl}
                        type="button"
                        onClick={() => handleIntensityChange(lvl as 1 | 2 | 3)}
                        className={`rounded-lg border py-1.5 text-xs font-semibold ${
                          node.tone.intensity === lvl
                            ? "border-blue bg-blue text-paper"
                            : "border-line bg-paper text-ink2 hover:bg-mist"
                        }`}
                      >
                        Mức {lvl}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Terminal & Review status */}
              <div className="rounded-xl border border-line bg-paper p-4 space-y-3">
                <label className="flex items-center justify-between cursor-pointer">
                  <div>
                    <span className="block text-sm font-semibold text-ink">
                      Đánh dấu là nút kết thúc
                    </span>
                    <span className="block text-xs text-muted">
                      Phiên hội thoại sẽ dừng tại đây (Chốt, Handoff hoặc Kết thúc).
                    </span>
                  </div>
                  <input
                    type="checkbox"
                    checked={node.is_terminal}
                    onChange={(e) =>
                      handleFieldChange("is_terminal", e.target.checked)
                    }
                    className="h-4 w-4 rounded border-line text-blue focus:ring-blue"
                  />
                </label>

                <div className="pt-3 border-t border-line">
                  <label className="block text-xs font-bold text-ink2 mb-1.5 uppercase tracking-wider">
                    Trạng thái duyệt
                  </label>
                  <select
                    value={node.review_status}
                    onChange={(e) =>
                      handleFieldChange(
                        "review_status",
                        e.target.value as ScenarioNode["review_status"]
                      )
                    }
                    className="w-full rounded-lg border border-line bg-paper px-3 py-1.5 text-xs text-ink focus:border-blue focus:outline-none"
                  >
                    <option value="draft">Nháp (Draft)</option>
                    <option value="approved">Đã duyệt (Approved)</option>
                    <option value="needs_edit">Cần chỉnh sửa (Needs edit)</option>
                    <option value="rejected">Từ chối (Rejected)</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-ink2 mb-1.5 uppercase tracking-wider">
                    Ghi chú duyệt của Lead
                  </label>
                  <textarea
                    rows={2}
                    value={node.review_note || ""}
                    onChange={(e) =>
                      handleFieldChange("review_note", e.target.value)
                    }
                    placeholder="Ghi chú nội bộ cho người dựng kịch bản..."
                    className="w-full rounded-lg border border-line bg-paper p-2.5 text-xs text-ink placeholder:text-muted focus:border-blue focus:outline-none"
                  />
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: DIALOGUE & CLAIMS */}
          {activeTab === "dialogue" && (
            <div className="space-y-4">
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-ink2 uppercase tracking-wider">
                    Câu mẫu chuẩn của Sale (Utterance Template)
                  </label>
                  <span className="text-[11px] text-muted">
                    Dùng cú pháp slot {"{{C001}}"} để gắn claim
                  </span>
                </div>
                <textarea
                  rows={4}
                  value={node.utterance_template}
                  aria-label="Lời thoại mẫu của sale"
                  onChange={(e) =>
                    handleFieldChange("utterance_template", e.target.value)
                  }
                  placeholder="Nhập câu chuẩn cho sale nói, chèn dữ kiện số bằng cú pháp {{C001}}..."
                  className="w-full rounded-lg border border-line bg-paper p-3 font-mono text-xs text-ink placeholder:text-muted focus:border-blue focus:outline-none focus:ring-1 focus:ring-blue leading-relaxed"
                />
              </div>

              {/* Live Preview Box */}
              <div className="rounded-xl border border-blue-edge bg-blue-soft/40 p-3.5">
                <span className="block text-[11px] font-bold uppercase tracking-wider text-blue mb-1">
                  Xem trước câu nói sau khi điền dữ kiện:
                </span>
                <p className="text-sm italic text-ink leading-relaxed">
                  “{filledText}”
                </p>
              </div>

              {/* Claims Section */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-xs font-bold text-ink2 uppercase tracking-wider">
                    Dữ kiện cho phép sử dụng ({node.allowed_claims.length})
                  </label>
                  <button
                    type="button"
                    onClick={() => setShowClaimPicker(!showClaimPicker)}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-blue hover:underline"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {showClaimPicker ? "Đóng danh sách" : "Thêm / Chọn dữ kiện"}
                  </button>
                </div>

                {/* Selected Claims List */}
                {node.allowed_claims.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-line bg-canvas p-3 text-center text-xs text-muted">
                    Chưa gắn dữ kiện nào (Bước thuần cảm xúc / không dẫn số liệu).
                  </p>
                ) : (
                  <div className="space-y-1.5">
                    {node.allowed_claims.map((cid) => {
                      const c = claims.find((cl) => cl.id === cid);
                      return (
                        <div
                          key={cid}
                          className="flex items-start justify-between gap-2 rounded-lg border border-line bg-paper p-2.5 text-xs"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5">
                              <span className="rounded bg-blue-soft border border-blue-edge px-1.5 py-0.5 text-[10px] font-bold text-blue">
                                {c?.category || "Dữ kiện"}
                              </span>
                              <span className="font-mono text-[10px] text-muted">
                                {`{{${cid}}}`}
                              </span>
                              {c?.is_forbidden_to_promise && (
                                <span className="rounded bg-flag-soft px-1.5 py-0.5 text-[10px] font-bold text-flag">
                                  Cấm hứa
                                </span>
                              )}
                            </div>
                            <p className="mt-1 text-ink">{c ? c.text : "Dữ kiện không tồn tại"}</p>
                            {c?.source_span && (
                              <p className="mt-0.5 italic text-muted line-clamp-1">
                                “{c.source_span}” — {c.source_doc}
                              </p>
                            )}
                          </div>
                          <button
                            type="button"
                            onClick={() => handleToggleClaim(cid)}
                            className="text-muted hover:text-flag p-1"
                            title="Gỡ dữ kiện này"
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      );
                    })}
                  </div>
                )}

                {/* Claim Picker Drawer list */}
                {showClaimPicker && (
                  <div className="rounded-xl border border-line bg-canvas p-3 max-h-60 overflow-y-auto space-y-2 mt-2">
                    <p className="text-xs font-semibold text-ink2">
                      Chọn dữ kiện từ dự án để gắn vào bước này:
                    </p>
                    {claims.map((c) => {
                      const isChecked = node.allowed_claims.includes(c.id);
                      return (
                        <label
                          key={c.id}
                          className={`flex items-start gap-2 rounded-lg border p-2 text-xs cursor-pointer transition-colors ${
                            isChecked
                              ? "border-blue bg-blue-soft/30"
                              : "border-line bg-paper hover:bg-mist"
                          }`}
                        >
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onChange={() => handleToggleClaim(c.id)}
                            className="mt-0.5 h-3.5 w-3.5 rounded border-line text-blue focus:ring-blue"
                          />
                          <div className="min-w-0">
                            <span className="font-mono font-bold text-blue mr-1.5">
                              {c.id}
                            </span>
                            <span className="text-ink">{c.text}</span>
                          </div>
                        </label>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Guardrails Section */}
              <div className="space-y-2 pt-2 border-t border-line">
                <label className="text-xs font-bold text-ink2 uppercase tracking-wider flex items-center gap-1.5">
                  <ShieldAlert className="h-3.5 w-3.5 text-flag" />
                  Vùng cấm nói (Guardrails)
                </label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newGuardrail}
                    onChange={(e) => setNewGuardrail(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        handleAddGuardrail();
                      }
                    }}
                    placeholder="VD: Không cam kết lợi nhuận trên 12%/năm..."
                    className="flex-1 rounded-lg border border-line bg-paper px-3 py-1.5 text-xs text-ink focus:border-blue focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={handleAddGuardrail}
                    className="rounded-lg border border-line bg-paper px-3 py-1.5 text-xs font-semibold text-ink hover:bg-mist"
                  >
                    Thêm
                  </button>
                </div>

                {node.guardrails.length > 0 && (
                  <ul className="space-y-1">
                    {node.guardrails.map((g, idx) => (
                      <li
                        key={idx}
                        className="flex items-center justify-between gap-2 rounded border border-flag-edge bg-flag-soft px-2.5 py-1 text-xs text-flag"
                      >
                        <span className="truncate">{g}</span>
                        <button
                          type="button"
                          onClick={() => handleRemoveGuardrail(idx)}
                          className="text-flag hover:opacity-75"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}

          {/* TAB 3: BRANCHES & EDGES */}
          {activeTab === "branches" && (
            <div className="space-y-5">
              {/* Outgoing Branches */}
              <div>
                <div className="flex items-center justify-between mb-2">
                  <label className="text-xs font-bold text-ink2 uppercase tracking-wider">
                    Nhánh rẽ đi tiếp ({outgoingEdges.length})
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      // Add new branch to an existing or dummy target
                      const firstOther = allNodes.find((n) => n.id !== node.id);
                      if (firstOther) {
                        onAddEdge(node.id, firstOther.id);
                      }
                    }}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-blue hover:underline"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Thêm nhánh rẽ
                  </button>
                </div>

                {outgoingEdges.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-line bg-canvas p-4 text-center">
                    <p className="text-xs text-muted">
                      Chưa có nhánh rẽ nào từ bước này.
                    </p>
                    <p className="text-[11px] text-muted mt-1">
                      {node.is_terminal
                        ? "Đây là nút kết thúc phiên."
                        : "Lưu ý: Nút chưa có nhánh và chưa đánh dấu là nút kết sẽ bị cổng đo cảnh báo."}
                    </p>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {outgoingEdges.map((edge, idx) => {
                      const targetNode = allNodes.find((n) => n.id === edge.target);
                      return (
                        <div
                          key={edge.id}
                          className="rounded-xl border border-line bg-paper p-3.5 space-y-2.5 shadow-sm"
                        >
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-bold text-blue">
                              Nhánh rẽ {idx + 1}
                            </span>
                            <button
                              type="button"
                              onClick={() => onDeleteEdge(edge.id)}
                              className="text-muted hover:text-flag"
                              title="Xóa nhánh này"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>

                          <IntentSelect value={edge.intent} edges={edges} onChange={intent => onUpdateEdge({ ...edge, intent })} />

                          <div>
                            <label className="block text-[11px] font-semibold text-muted mb-1">
                              Mô tả điều kiện (Condition):
                            </label>
                            <input
                              type="text"
                              value={edge.condition}
                              onChange={(e) =>
                                onUpdateEdge({
                                  ...edge,
                                  condition: e.target.value,
                                })
                              }
                              placeholder="VD: Khách hỏi giá hoặc chính sách thanh toán"
                              className="w-full rounded border border-line bg-canvas px-2.5 py-1 text-xs text-ink focus:border-blue focus:outline-none"
                            />
                          </div>

                          <div>
                            <label className="block text-[11px] font-semibold text-muted mb-1">
                              Câu nói mẫu của khách AI (Mỗi dòng 1 câu):
                            </label>
                            <textarea
                              rows={2}
                              value={edge.examples.join("\n")}
                              onChange={(e) =>
                                onUpdateEdge({
                                  ...edge,
                                  examples: e.target.value.split("\n"),
                                })
                              }
                              placeholder="Nhập các câu nói điển hình của khách..."
                              className="w-full rounded border border-line bg-canvas p-2 text-xs text-ink focus:border-blue focus:outline-none"
                            />
                          </div>

                          <div className="flex items-center justify-between gap-3 pt-1 border-t border-line">
                            <div className="flex-1">
                              <label className="block text-[11px] font-semibold text-muted mb-1">
                                Dẫn đến bước:
                              </label>
                              <select
                                value={edge.target}
                                onChange={(e) =>
                                  onUpdateEdge({
                                    ...edge,
                                    target: e.target.value,
                                  })
                                }
                                className="w-full rounded border border-line bg-paper px-2 py-1 text-xs text-ink focus:border-blue focus:outline-none"
                              >
                                {allNodes.map((n) => (
                                  <option key={n.id} value={n.id}>
                                    {n.title || n.id}
                                  </option>
                                ))}
                              </select>
                            </div>

                            {targetNode && (
                              <button
                                type="button"
                                onClick={() => onJumpToNode(targetNode.id)}
                                className="mt-4 inline-flex items-center gap-1 text-xs text-blue hover:underline shrink-0"
                              >
                                Mở bước này
                                <ArrowRight className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Incoming Branches */}
              <div className="pt-3 border-t border-line">
                <label className="text-xs font-bold text-ink2 uppercase tracking-wider block mb-2">
                  Các bước dẫn tới bước này ({incomingEdges.length})
                </label>
                {incomingEdges.length === 0 ? (
                  <p className="text-xs text-muted">
                    {isRoot
                      ? "Đây là bước mở đầu, không có bước trước."
                      : "Chưa có bước nào trỏ tới bước này (Node mồ côi)."}
                  </p>
                ) : (
                  <ul className="space-y-1.5">
                    {incomingEdges.map((e) => {
                      const srcNode = allNodes.find((n) => n.id === e.source);
                      return (
                        <li
                          key={e.id}
                          className="flex items-center justify-between rounded-lg border border-line bg-canvas p-2 text-xs"
                        >
                          <span className="truncate">
                            Từ <b className="text-ink">{srcNode?.title || "Bước trước"}</b>
                          </span>
                          <button
                            type="button"
                            onClick={() => onJumpToNode(e.source)}
                            className="inline-flex items-center gap-1 text-xs text-blue hover:underline shrink-0"
                          >
                            Xem nguồn
                            <ArrowRight className="h-3 w-3" />
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>
          )}

          {/* TAB 4: ACTIONS */}
          {activeTab === "actions" && (
            <div className="space-y-3">
              <div className="rounded-xl border border-line bg-canvas p-4 space-y-2">
                <h3 className="text-xs font-bold text-ink uppercase tracking-wider">
                  Cấu hình vị trí
                </h3>
                <p className="text-xs text-muted">
                  Đặt bước này làm khởi đầu cho kịch bản hội thoại.
                </p>
                <button
                  type="button"
                  disabled={isRoot}
                  onClick={() => onSetRoot(node.id)}
                  className={`w-full rounded-lg border py-2 text-xs font-semibold transition-colors flex items-center justify-center gap-1.5 ${
                    isRoot
                      ? "border-line bg-mist text-muted cursor-not-allowed"
                      : "border-blue bg-paper text-blue hover:bg-blue-soft"
                  }`}
                >
                  <Play className="h-3.5 w-3.5" />
                  {isRoot ? "Đang là bước mở đầu" : "Đặt làm bước mở đầu (Root)"}
                </button>
              </div>

              <div className="rounded-xl border border-line bg-canvas p-4 space-y-2">
                <h3 className="text-xs font-bold text-ink uppercase tracking-wider">
                  Nhân bản bước
                </h3>
                <p className="text-xs text-muted">
                  Tạo bản sao của bước này kèm toàn bộ câu chuẩn, tone và claims.
                </p>
                <button
                  type="button"
                  onClick={() => onDuplicateNode(node.id)}
                  className="w-full rounded-lg border border-line bg-paper py-2 text-xs font-semibold text-ink hover:bg-mist transition-colors flex items-center justify-center gap-1.5"
                >
                  <Copy className="h-3.5 w-3.5" />
                  Nhân bản bước này
                </button>
              </div>

              <div className="rounded-xl border border-flag-edge bg-flag-soft/40 p-4 space-y-2">
                <h3 className="text-xs font-bold text-flag uppercase tracking-wider">
                  Vùng nguy hiểm
                </h3>
                <p className="text-xs text-muted">
                  Xóa bước và các nhánh nối trực tiếp khỏi bản nháp. Có thể hoàn tác.
                </p>
                <button
                  type="button"
                  onClick={() => onDeleteNode(node.id)}
                  className="w-full rounded-lg border border-flag bg-flag py-2 text-xs font-semibold text-paper hover:opacity-90 transition-opacity flex items-center justify-center gap-1.5"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Xóa bước này khỏi kịch bản
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Drawer Footer info */}
        <div className="border-t border-line bg-canvas/40 px-5 py-3 text-right">
          <span className="text-xs text-muted font-mono">
            Tự động cập nhật vào bản nháp
          </span>
        </div>
      </aside>
    </>
  );
}
