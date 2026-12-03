/**
 * Section — SaasAble section rhythm (.section + .wrap).
 * Dùng cho marketing pages; khu app dùng wrap-app trực tiếp.
 */
import { clsx } from "clsx";
import type { HTMLAttributes } from "react";

type SectionProps = HTMLAttributes<HTMLElement> & {
  /** Bọc nội dung trong .wrap (1128px). Default: true */
  contained?: boolean;
};

export function Section({
  className,
  contained = true,
  children,
  ...rest
}: SectionProps) {
  return (
    <section className={clsx("section", className)} {...rest}>
      {contained ? <div className="wrap">{children}</div> : children}
    </section>
  );
}
