"use client";

import React, { useEffect } from "react";
import { CheckCircle2, AlertTriangle, AlertOctagon, Info, X } from "lucide-react";
import type { ToastMessage } from "./types";

interface ToastNotificationProps {
  toast: ToastMessage | null;
  onDismiss: () => void;
}

export function ToastNotification({ toast, onDismiss }: ToastNotificationProps) {
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => {
      onDismiss();
    }, 4000);
    return () => clearTimeout(timer);
  }, [toast, onDismiss]);

  if (!toast) return null;

  const ICONS = {
    success: <CheckCircle2 className="h-4 w-4 text-ok shrink-0" />,
    warn: <AlertTriangle className="h-4 w-4 text-warn shrink-0" />,
    error: <AlertOctagon className="h-4 w-4 text-flag shrink-0" />,
    info: <Info className="h-4 w-4 text-blue shrink-0" />,
  };

  const STYLES = {
    success: "border-ok-edge bg-ok-soft text-ok",
    warn: "border-warn-edge bg-warn-soft text-warn",
    error: "border-flag-edge bg-flag-soft text-flag",
    info: "border-blue-edge bg-blue-soft text-blue",
  };

  return (
    <div role={toast.type === "error" ? "alert" : "status"} className="fixed bottom-6 right-6 z-50 flex max-w-sm items-center gap-2.5 rounded-xl border p-3.5 shadow-luxury transition-all animate-in fade-in slide-in-from-bottom-2 bg-paper">
      {ICONS[toast.type]}
      <p className="flex-1 text-xs font-semibold text-ink leading-snug">
        {toast.message}
      </p>
      <button
        type="button"
        onClick={onDismiss}
        className="text-muted hover:text-ink p-1"
        aria-label="Đóng thông báo"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
