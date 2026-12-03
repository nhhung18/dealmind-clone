"use client";

import React, { useState } from "react";
import { X, CheckCircle2, AlertTriangle, Share2 } from "lucide-react";

interface PublishApprovalModalProps {
  isOpen: boolean;
  version: string;
  gatePassed: boolean;
  isPublishing: boolean;
  onClose: () => void;
  onPublish: (approverName: string, note: string) => void;
}

export function PublishApprovalModal({
  isOpen,
  version,
  gatePassed,
  isPublishing,
  onClose,
  onPublish,
}: PublishApprovalModalProps) {
  const [approverName, setApproverName] = useState("Trưởng nhóm (Lead)");
  const [note, setNote] = useState(
    gatePassed ? "Đã kiểm duyệt đạt cổng đo chất lượng." : ""
  );

  if (!isOpen) return null;

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!approverName.trim()) {
      alert("Vui lòng nhập tên người duyệt.");
      return;
    }
    if (!gatePassed && !note.trim()) {
      alert("Bắt buộc ghi rõ lý do khi duyệt kịch bản chưa đạt cổng đo.");
      return;
    }
    onPublish(approverName.trim(), note.trim());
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
        aria-labelledby="publish-modal-title"
        className="relative z-10 w-full max-w-lg rounded-2xl border border-line bg-paper p-6 shadow-luxury"
      >
        <div className="flex items-center justify-between border-b border-line pb-4 mb-4">
          <div className="flex items-center gap-2.5">
            <span
              className={`flex h-8 w-8 items-center justify-center rounded-xl border ${
                gatePassed
                  ? "border-ok-edge bg-ok-soft text-ok"
                  : "border-warn-edge bg-warn-soft text-warn"
              }`}
            >
              {gatePassed ? (
                <CheckCircle2 className="h-4 w-4" />
              ) : (
                <AlertTriangle className="h-4 w-4" />
              )}
            </span>
            <div>
              <h2 id="publish-modal-title" className="font-display text-sm font-bold text-ink">
                Duyệt &amp; Công bố kịch bản ({version})
              </h2>
              <p className="text-xs text-muted">
                Phát hành phiên bản chính thức cho đội ngũ Sale luyện tập
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-7 w-7 items-center justify-center rounded-lg border border-line bg-paper text-ink2 hover:bg-mist hover:text-ink"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          {gatePassed ? (
            <div className="rounded-xl border border-ok-edge bg-ok-soft/50 p-3 text-ok">
              <span className="font-bold block">✓ Đủ điều kiện công bố</span>
              <p className="mt-0.5 text-ink2">
                Kịch bản đã vượt qua toàn bộ 16 chỉ số kiểm tra chất lượng. Sale trong nhóm sẽ thấy kịch bản này ngay trong phòng luyện.
              </p>
            </div>
          ) : (
            <div className="rounded-xl border border-warn-edge bg-warn-soft/50 p-3 text-warn">
              <span className="font-bold block">⚠ Cổng đo chưa đạt hoàn toàn</span>
              <p className="mt-0.5 text-ink2">
                Kịch bản còn cảnh báo hoặc lỗi. Trưởng nhóm có quyền duyệt đặc cách nhưng phải giải trình lý do vào hồ sơ duyệt.
              </p>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-ink2 uppercase tracking-wider mb-1.5">
              Tên người duyệt
            </label>
            <input
              type="text"
              required
              value={approverName}
              onChange={(e) => setApproverName(e.target.value)}
              placeholder="VD: Nguyễn Văn A (Trưởng nhóm Sale)"
              className="w-full rounded-lg border border-line bg-paper px-3 py-2 text-xs text-ink focus:border-blue focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-ink2 uppercase tracking-wider mb-1.5">
              Ghi chú duyệt {!gatePassed && <span className="text-flag">* (Bắt buộc)</span>}
            </label>
            <textarea
              rows={3}
              required={!gatePassed}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder={
                gatePassed
                  ? "Ghi chú bổ sung (tùy chọn)..."
                  : "Nêu rõ lý do duyệt dù cổng đo chưa hoàn hảo..."
              }
              className="w-full rounded-lg border border-line bg-paper p-3 text-xs text-ink placeholder:text-muted focus:border-blue focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-line">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-line bg-paper px-4 py-2 text-xs font-semibold text-ink hover:bg-mist"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={isPublishing}
              className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold text-paper transition-opacity ${
                gatePassed
                  ? "bg-ok hover:opacity-90"
                  : "bg-warn hover:opacity-90"
              } disabled:opacity-50`}
            >
              <Share2 className="h-3.5 w-3.5" />
              <span>{isPublishing ? "Đang công bố…" : "Xác nhận duyệt & Công bố"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
