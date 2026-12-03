"use client";

import { cn } from "@/lib/utils";

export type AvatarState = "idle" | "speaking" | "thinking";

const STATE_CONFIG: Record<AvatarState, { ring: string; glow: string; label: string }> = {
  idle: {
    ring: "ring-line",
    glow: "",
    label: "Chờ",
  },
  speaking: {
    ring: "ring-teal",
    glow: "shadow-[var(--dm-glow-teal)]",
    label: "Đang nói",
  },
  thinking: {
    ring: "ring-gold",
    glow: "shadow-[var(--dm-glow-gold)]",
    label: "Đang suy nghĩ",
  },
};

export function CallInterfaceAvatar({
  name,
  state = "idle",
  timer,
  className,
}: {
  name: string;
  state?: AvatarState;
  timer?: string;
  className?: string;
}) {
  const config = STATE_CONFIG[state];
  const initials = name
    .split(" ")
    .slice(-2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();

  return (
    <div className={cn("flex flex-col items-center gap-4", className)}>
      {/* Avatar with glow ring */}
      <div className="relative">
        {state !== "idle" && (
          <div
            className={cn(
              "absolute inset-0 rounded-full",
              state === "speaking"
                ? "bg-teal/20 animate-pulse-ring"
                : "bg-gold/20 animate-glow-pulse",
            )}
          />
        )}
        <div
          className={cn(
            "relative flex h-24 w-24 items-center justify-center rounded-full ring-4 transition-all duration-300",
            "bg-gradient-to-br from-hero-from to-hero-to",
            config.ring,
            config.glow,
          )}
        >
          <span className="text-2xl font-bold text-white">{initials}</span>
        </div>
      </div>

      {/* Name & State */}
      <div className="text-center">
        <p className="text-[17px] font-bold text-ink">{name}</p>
        <p className="text-[14px] text-muted">{config.label}</p>
      </div>

      {/* Timer */}
      {timer && (
        <span className="font-mono text-[21px] font-semibold tabular-nums text-ink2">
          {timer}
        </span>
      )}
    </div>
  );
}
