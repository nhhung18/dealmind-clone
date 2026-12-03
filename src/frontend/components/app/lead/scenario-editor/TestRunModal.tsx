"use client";

import React, { useState } from "react";
import {
  X,
  Play,
  RotateCcw,
  User,
  Bot,
  ArrowRight,
  Flag,
  CheckCircle2,
} from "lucide-react";
import type { ScenarioTree } from "./types";
import { fillUtteranceTemplate } from "./utils";

interface TestRunModalProps {
  isOpen: boolean;
  tree: ScenarioTree | null;
  onClose: () => void;
}

interface StepHistoryItem {
  nodeId: string;
  nodeTitle: string;
  saleSaid: string;
  customerChoice?: {
    intent: string;
    said: string;
  };
}

export function TestRunModal({ isOpen, tree, onClose }: TestRunModalProps) {
  const rootId = tree?.root || tree?.nodes[0]?.id || "";
  const [currentNodeId, setCurrentNodeId] = useState<string>(rootId);
  const [history, setHistory] = useState<StepHistoryItem[]>([]);

  if (!isOpen || !tree) return null;

  const currentNode = tree.nodes.find((n) => n.id === currentNodeId);
  const outgoingEdges = tree.edges.filter((e) => e.source === currentNodeId);

  const saleUtterance = currentNode
    ? fillUtteranceTemplate(
        currentNode.utterance_template,
        currentNode.allowed_claims,
        tree.claims
      )
    : "";

  const handleChooseBranch = (edgeId: string) => {
    const edge = tree.edges.find((e) => e.id === edgeId);
    if (!edge || !currentNode) return;

    const customerExample = edge.examples[0] || edge.condition;

    // Record turn in history
    setHistory((prev) => [
      ...prev,
      {
        nodeId: currentNode.id,
        nodeTitle: currentNode.title,
        saleSaid: saleUtterance,
        customerChoice: {
          intent: edge.intent,
          said: customerExample,
        },
      },
    ]);

    // Move to target node
    setCurrentNodeId(edge.target);
  };

  const handleReset = () => {
    setHistory([]);
    setCurrentNodeId(rootId);
  };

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
        aria-labelledby="testrun-title"
        className="relative z-10 flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-line bg-paper shadow-luxury"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-line px-6 py-4 bg-canvas/40">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-blue-edge bg-blue-soft text-blue">
              <Play className="h-5 w-5" />
            </span>
            <div>
              <h2 id="testrun-title" className="font-display text-base font-bold text-ink">
                Xem trước &amp; Kiểm thử kịch bản
              </h2>
              <p className="text-xs text-muted">
                Duyệt qua các nhánh hội thoại trực tiếp từ góc nhìn của Sale và Khách hàng
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleReset}
              title="Chạy lại từ đầu"
              className="flex h-8 items-center gap-1.5 rounded-lg border border-line bg-paper px-2.5 text-xs font-semibold text-ink2 hover:bg-mist"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>Chạy lại</span>
            </button>
            <button
              type="button"
              onClick={onClose}
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-paper text-ink2 hover:bg-mist hover:text-ink"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Conversation Flow Area */}
        <div className="flex-1 overflow-y-auto p-6 space-y-4">
          {/* Prior conversation history turns */}
          {history.map((item, idx) => (
            <div key={idx} className="space-y-3">
              {/* Sale turn */}
              <div className="flex items-start gap-3">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue text-paper text-xs font-bold">
                  S
                </div>
                <div className="min-w-0 max-w-[85%] rounded-2xl rounded-tl-sm border border-blue-edge bg-blue-soft/50 p-3 text-xs">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-mono font-bold text-blue">
                      {item.nodeId}
                    </span>
                    <span className="font-semibold text-ink">
                      {item.nodeTitle}
                    </span>
                  </div>
                  <p className="text-ink leading-relaxed">“{item.saleSaid}”</p>
                </div>
              </div>

              {/* Customer reaction */}
              {item.customerChoice && (
                <div className="flex items-start justify-end gap-3">
                  <div className="min-w-0 max-w-[85%] rounded-2xl rounded-tr-sm border border-warn-edge bg-warn-soft/60 p-3 text-xs text-right">
                    <span className="text-[10px] font-bold uppercase text-warn block mb-1">
                      AI Khách hàng ({item.customerChoice.intent})
                    </span>
                    <p className="text-ink font-medium leading-relaxed italic">
                      «{item.customerChoice.said}»
                    </p>
                  </div>
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-warn text-paper text-xs font-bold">
                    K
                  </div>
                </div>
              )}
            </div>
          ))}

          {/* Current Node Turn */}
          {currentNode && (
            <div className="space-y-3 pt-2">
              <div className="flex items-start gap-3">
                <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-blue text-paper text-xs font-bold shadow-sm">
                  S
                </div>
                <div className="min-w-0 max-w-[90%] rounded-2xl rounded-tl-sm border border-blue bg-paper p-3.5 text-xs shadow-card">
                  <div className="flex items-center justify-between gap-2 mb-1.5 border-b border-line-soft pb-1">
                    <div className="flex items-center gap-1.5">
                      <span className="font-mono font-bold text-blue">
                        {currentNode.id}
                      </span>
                      <span className="font-bold text-ink">
                        {currentNode.title}
                      </span>
                    </div>
                    <span className="text-[10px] font-semibold text-muted">
                      Bước hiện tại
                    </span>
                  </div>
                  <p className="text-sm font-medium text-ink leading-relaxed">
                    “{saleUtterance}”
                  </p>
                </div>
              </div>

              {/* Branching choices for the customer */}
              {currentNode.is_terminal ? (
                <div className="rounded-xl border border-ok-edge bg-ok-soft p-4 text-center mt-4">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-ok">
                    <CheckCircle2 className="h-4 w-4" />
                    Kịch bản kết thúc thành công tại bước này.
                  </span>
                  <p className="mt-1 text-xs text-ink2">
                    Sale đã hoàn thành cuộc đối thoại chuẩn theo quy trình.
                  </p>
                </div>
              ) : outgoingEdges.length === 0 ? (
                <div className="rounded-xl border border-flag-edge bg-flag-soft p-4 text-center mt-4">
                  <span className="text-xs font-bold text-flag">
                    Nút cụt: Chưa có nhánh rẽ đi tiếp từ bước này.
                  </span>
                </div>
              ) : (
                <div className="rounded-xl border border-line bg-canvas p-4 space-y-2 mt-4">
                  <span className="block text-xs font-bold uppercase tracking-wider text-muted">
                    Chọn phản hồi tiếp theo của khách hàng AI:
                  </span>
                  <div className="grid gap-2">
                    {outgoingEdges.map((e) => (
                      <button
                        key={e.id}
                        type="button"
                        onClick={() => handleChooseBranch(e.id)}
                        className="flex items-center justify-between rounded-lg border border-warn-edge bg-paper p-2.5 text-left text-xs font-medium text-ink hover:border-warn hover:bg-warn-soft/40 transition-all group"
                      >
                        <div className="min-w-0 pr-2">
                          <span className="block font-bold text-warn text-[11px]">
                            {e.intent} · {e.condition}
                          </span>
                          <span className="block text-ink italic mt-0.5">
                            «{e.examples[0] || e.condition}»
                          </span>
                        </div>
                        <ArrowRight className="h-4 w-4 text-muted group-hover:text-warn shrink-0 transition-transform group-hover:translate-x-0.5" />
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
