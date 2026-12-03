"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";

/**
 * Mounts an IntersectionObserver that adds class `in-view` to every
 * element with `data-animate` attribute once it enters the viewport.
 * Place once in (marketing)/layout.tsx — no per-component setup needed.
 * Layout không mount lại khi chuyển trang client-side, nên quét lại theo pathname;
 * nếu không, phần tử của trang mới giữ opacity 0 và trang trông như trống.
 */
export default function AnimateProvider() {
  const pathname = usePathname();
  useEffect(() => {
    const els = document.querySelectorAll<HTMLElement>("[data-animate]:not(.in-view)");
    if (!els.length) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("in-view");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -40px 0px" }
    );

    els.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [pathname]);

  return null;
}
