/**
 * Card — SaasAble surface card.
 * Bán kính lớn (rounded-2xl = 28px), border mỏng, shadow nhẹ.
 */
import { clsx } from "clsx";
import type { HTMLAttributes } from "react";

type CardProps = HTMLAttributes<HTMLDivElement> & {
  /** Bỏ hover effect nếu card không phải interactive */
  noHover?: boolean;
};

export function Card({ className, noHover = false, children, ...rest }: CardProps) {
  return (
    <div
      className={clsx(
        "bg-paper border border-line rounded-2xl",
        "shadow-[var(--dm-shadow-bento)]",
        !noHover && "transition-[box-shadow,border-color] duration-200 hover:shadow-[var(--dm-shadow-bento-hover)]",
        className
      )}
      {...rest}
    >
      {children}
    </div>
  );
}
