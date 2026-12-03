import { cn } from "@/lib/utils";

type HeatmapCell = {
  value: number | null;
  label?: string;
};

type HeatmapRow = {
  criterion: string;
  cells: HeatmapCell[];
};

function cellColor(value: number | null): string {
  if (value === null) return "bg-mist text-muted";
  if (value >= 80) return "bg-teal/15 text-teal";
  if (value >= 60) return "bg-blue-soft text-blue";
  if (value >= 40) return "bg-gold-soft text-gold";
  if (value >= 20) return "bg-flag-soft/60 text-flag";
  return "bg-flag-soft text-flag";
}

export function CriterionHeatmap({
  columns,
  rows,
  className,
}: {
  columns: string[];
  rows: HeatmapRow[];
  className?: string;
}) {
  return (
    <div className={cn("overflow-x-auto rounded-2xl border border-line bg-paper", className)}>
      <table className="w-full border-collapse text-sm">
        <thead>
          <tr>
            <th className="border-b border-line bg-mist px-4 py-3 text-left text-[13px] font-semibold text-muted">
              Tiêu chí
            </th>
            {columns.map((col) => (
              <th
                key={col}
                className="border-b border-line bg-mist px-3 py-3 text-center text-[13px] font-semibold text-muted"
              >
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.criterion} className="border-b border-line-soft last:border-b-0">
              <td className="px-4 py-3 text-[14px] font-medium text-ink2 max-w-[280px]">
                {row.criterion}
              </td>
              {row.cells.map((cell, i) => (
                <td key={i} className="px-3 py-3 text-center">
                  <span
                    className={cn(
                      "inline-block min-w-[48px] rounded-lg px-3 py-1.5 text-[14px] font-semibold tabular-nums",
                      cellColor(cell.value),
                    )}
                  >
                    {cell.value !== null ? `${cell.value}%` : "N/A"}
                  </span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
