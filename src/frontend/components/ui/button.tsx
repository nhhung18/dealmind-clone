/**
 * Button — SaasAble pill style (border-radius: 100px)
 *
 * Variants: primary | outline | light | link
 * Sizes: sm | md | lg
 * Hỗ trợ polymorphic render qua prop `as` (default: "button") để dùng với next/link.
 */
import { clsx } from "clsx";
import type { ComponentPropsWithoutRef, ElementType, ReactNode } from "react";

type Variant = "primary" | "outline" | "light" | "link";
type Size = "sm" | "md" | "lg";

const variantClass: Record<Variant, string> = {
  primary: [
    "bg-blue text-white border border-blue",
    "hover:bg-blue-hi hover:border-blue-hi hover:-translate-y-px",
    "hover:shadow-[0_4px_12px_rgba(0,99,151,0.30)]",
  ].join(" "),
  outline: [
    "bg-transparent text-blue border border-blue",
    "hover:bg-blue-soft hover:-translate-y-px",
  ].join(" "),
  light: [
    "bg-blue-soft text-blue border border-transparent",
    "hover:bg-blue hover:text-white hover:-translate-y-px",
  ].join(" "),
  link: [
    "bg-transparent text-blue border border-transparent p-0!",
    "hover:text-blue-hi underline-offset-2 hover:underline",
  ].join(" "),
};

const sizeClass: Record<Size, string> = {
  sm: "py-2 px-4 text-xs",
  md: "py-2.5 px-6 text-sm",
  lg: "py-4 px-8 text-sm max-sm:py-2.5",
};

type ButtonProps<T extends ElementType = "button"> = {
  as?: T;
  variant?: Variant;
  size?: Size;
  children?: ReactNode;
  className?: string;
} & Omit<ComponentPropsWithoutRef<T>, "as" | "variant" | "size" | "className" | "children">;

export function Button<T extends ElementType = "button">({
  as,
  variant = "primary",
  size = "md",
  className,
  children,
  ...rest
}: ButtonProps<T>) {
  const Tag = (as ?? "button") as ElementType;
  return (
    <Tag
      className={clsx(
        /* pill shape — SaasAble signature */
        "inline-flex items-center gap-2 rounded-[100px]",
        "font-semibold leading-none tracking-[0.1px]",
        "cursor-pointer select-none transition-all duration-[250ms] ease-in-out",
        "disabled:cursor-default disabled:pointer-events-none disabled:opacity-75",
        variantClass[variant],
        sizeClass[size],
        className
      )}
      {...rest}
    >
      {children}
    </Tag>
  );
}
