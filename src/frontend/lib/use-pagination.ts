"use client";

import { useCallback, useEffect, useState } from "react";

export function paginate(total: number, pageSize: number, page: number) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.max(1, Math.min(page, totalPages));
  const start = (safePage - 1) * pageSize;
  const end = Math.min(start + pageSize, total);
  return { start, end, totalPages, safePage };
}

export function usePagination<T>(items: T[], pageSize = 10) {
  const [page, setPage] = useState(1);

  const { start, end, totalPages, safePage } = paginate(items.length, pageSize, page);

  useEffect(() => {
    if (page !== safePage) setPage(safePage);
  }, [page, safePage]);

  const reset = useCallback(() => setPage(1), []);

  return {
    page: safePage,
    totalPages,
    paged: items.slice(start, end),
    setPage,
    reset,
  };
}
