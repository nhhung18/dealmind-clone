/** Four legacy defaults; live rubric keys and labels come from the API. */
export const AXIS_KEYS = ["need", "objection", "close", "attitude"] as const;
export type AxisKey = string;
export type Axes = Record<AxisKey, number | null>;

export const AXIS_LABEL: Record<AxisKey, string> = {
  need: "Khai thác nhu cầu",
  objection: "Xử lý phản đối",
  close: "Chốt / next step",
  attitude: "Thái độ tư vấn",
};

export const AXIS_SHORT: Record<AxisKey, string> = {
  need: "Nhu cầu",
  objection: "Phản đối",
  close: "Chốt",
  attitude: "Thái độ",
};

/** Trục điểm thấp nhất. */
export function weakestAxis(a: Axes): AxisKey | null {
  const assessed = Object.keys(a).filter((k) => a[k] != null);
  return assessed.reduce<AxisKey | null>((w, k) => w === null || a[k]! < a[w]! ? k : w, null);
}

export function averageAxes(rows: Axes[]): Axes {
  const keys = [...new Set(rows.flatMap((a) => Object.keys(a)))];
  return Object.fromEntries(keys.map((k) => {
    const values = rows.map((a) => a[k]).filter((v): v is number => v != null);
    return [k, values.length ? Math.round(values.reduce((a, b) => a + b, 0) / values.length) : null];
  })) as Axes;
}

export type ScoreScale = { scale_min?: number; scale_max?: number; scale_kind?: "numeric" | "binary" };
export function axisPercent(value: number, axis: ScoreScale): number {
  return (value - (axis.scale_min ?? 0)) * 100 / ((axis.scale_max ?? 100) - (axis.scale_min ?? 0));
}
export function scoreText(value: number | null, axis: ScoreScale): string {
  if (value === null) return "Chưa đủ cơ sở";
  return axis.scale_kind === "binary" ? (value === 1 ? "Đạt" : "Không đạt") : `${value}/${axis.scale_max ?? 100}`;
}
export function labelsFor(labels?: Record<string, string>): Record<string, string> {
  return { ...AXIS_LABEL, ...labels };
}

/** Màu theo điểm so với ngưỡng đạt. */
export function toneFor(value: number, passMark: number): "good" | "blue" | "warn";
export function toneFor(value: number | null, passMark: number): "good" | "blue" | "warn" | "muted";
export function toneFor(value: number | null, passMark: number): "good" | "blue" | "warn" | "muted" {
  if (value === null) return "muted";
  if (value < passMark) return "warn";
  if (value >= 75) return "good";
  return "blue";
}
