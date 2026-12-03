export type Column = { key: string; label: string; value: number | null; hint?: string };

/**
 * Biểu đồ cột một chuỗi, thang 0–max. Cột rộng tối đa 24px, bo 4px ở đầu, mọc từ đường đáy;
 * giá trị ghi trên đầu cột, rê chuột hoặc focus vào cột để xem chú thích. `reference` vẽ một
 * đường ngang (ví dụ ngưỡng đạt) kèm nhãn.
 */
export default function ColumnChart({
  columns,
  label,
  max = 100,
  reference,
}: {
  columns: Column[];
  label: string;
  max?: number;
  reference?: { value: number; label: string };
}) {
  const pct = (v: number) => `${Math.max(0, Math.min(100, (v / max) * 100))}%`;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(f * max));

  return (
    <figure aria-label={label} className="m-0">
      {reference && (
        <p className="mb-1 flex items-center justify-end gap-1.5 text-[14px] text-ink2">
          <span aria-hidden="true" className="w-4 border-t border-ink2/60" />
          {reference.label}
        </p>
      )}
      <div className="flex pt-5">
        <div aria-hidden="true" className="relative h-44 w-7 shrink-0">
          {ticks.map((t) => (
            <span
              key={t}
              className="absolute right-1.5 translate-y-1/2 font-mono text-[14px] tabular-nums text-muted"
              style={{ bottom: pct(t) }}
            >
              {t}
            </span>
          ))}
        </div>

        <div className="relative h-44 min-w-0 flex-1 border-b border-line">
          {ticks.slice(1).map((t) => (
            <span key={t} aria-hidden="true" className="absolute inset-x-0 border-t border-line-soft" style={{ bottom: pct(t) }} />
          ))}
          {reference && (
            <span aria-hidden="true" className="absolute inset-x-0 z-10 border-t border-ink2/60" style={{ bottom: pct(reference.value) }} />
          )}

          <ol className="absolute inset-0 flex list-none">
            {columns.map((c) => (
              <li
                key={c.key}
                tabIndex={0}
                aria-label={`${c.label}: ${c.value ?? "chưa có"}${c.hint ? ` · ${c.hint}` : ""}`}
                className="group relative flex-1 outline-none"
              >
                {c.value === null ? (
                  <span className="absolute bottom-1 left-1/2 -translate-x-1/2 font-mono text-[14px] text-muted">—</span>
                ) : (
                  <>
                    <span
                      className="column-bar absolute left-1/2 w-[min(24px,60%)] -translate-x-1/2 rounded-t-[4px] bg-blue transition-colors group-hover:bg-blue-hi group-focus-visible:bg-blue-hi"
                      style={{ bottom: 0, height: pct(c.value) }}
                    />
                    <span
                      className="absolute left-1/2 -translate-x-1/2 pb-1 font-mono text-[14px] font-semibold text-ink"
                      style={{ bottom: pct(c.value) }}
                    >
                      {c.value}
                    </span>
                  </>
                )}
                <span
                  role="tooltip"
                  style={{ bottom: `calc(${pct(c.value ?? 0)} + 22px)` }}
                  className="pointer-events-none absolute left-1/2 z-20 hidden w-max max-w-44 -translate-x-1/2 rounded-md border border-line bg-paper px-2.5 py-1.5 shadow-sm group-hover:block group-focus-visible:block"
                >
                  <b className="block font-mono text-[14px] text-ink">{c.value ?? "Chưa có điểm"}</b>
                  <span className="block text-[14px] text-ink2">{c.label}</span>
                  {c.hint && <span className="block text-[14px] text-muted">{c.hint}</span>}
                </span>
              </li>
            ))}
          </ol>
        </div>
      </div>

      <figcaption className="ml-7 flex">
        {columns.map((c) => (
          <span key={c.key} className="flex-1 px-0.5 pt-1.5 text-center text-[14px] leading-[1.3] text-ink2">
            {c.label}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
