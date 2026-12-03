/**
 * Dữ liệu tổ chức dùng cho demo — nguồn chung cho cả màn quản trị và màn
 * trưởng nhóm, để các con số không đá nhau giữa hai khu vực.
 *
 * Khi nối API thật, thay các mảng ở đây bằng lời gọi dữ liệu; phần tính
 * toán và hiển thị giữ nguyên.
 */

import { AXIS_KEYS, averageAxes, weakestAxis as assessedWeakestAxis, type Axes, type AxisKey } from "../axes";

// Nhãn trục dùng chung với màn đọc dữ liệu thật — giữ export cũ cho các màn demo.
export { AXIS_KEYS, AXIS_LABEL, AXIS_SHORT } from "../axes";
export type { Axes, AxisKey } from "../axes";

/** Trọng số khớp với màn Khung đánh giá của quản trị. */
export const AXIS_WEIGHT: Record<AxisKey, number> = {
  need: 0.3,
  objection: 0.3,
  close: 0.25,
  attitude: 0.15,
};

export const PASS_MARK = 65;

export type Status = "active" | "idle" | "risk";

export type Trainee = {
  name: string;
  email: string;
  months: number;
  axes: Axes;
  sessionsWeek: number;
  totalSessions: number;
  infoErrors: number;
  lastActive: string;
  status: Status;
  /** Dự án đã đạt chứng nhận */
  certified: string[];
};

export const PROJECTS = ["Sunrise Residence", "The Mira"] as const;

/** Nhóm của Trần Thị Lan — tài khoản trưởng nhóm dùng thử đang đăng nhập. */
export const TEAM_LAN: Trainee[] = [
  {
    name: "Bùi Quang Huy",
    email: "huy.bq@congty.vn",
    months: 11,
    axes: { need: 88, objection: 82, close: 76, attitude: 90 },
    sessionsWeek: 8,
    totalSessions: 147,
    infoErrors: 0,
    lastActive: "2 giờ trước",
    status: "active",
    certified: ["Sunrise Residence", "The Mira"],
  },
  {
    name: "Lê Thị Hằng",
    email: "hang.lt@congty.vn",
    months: 7,
    axes: { need: 80, objection: 72, close: 64, attitude: 84 },
    sessionsWeek: 7,
    totalSessions: 98,
    infoErrors: 1,
    lastActive: "1 giờ trước",
    status: "active",
    certified: ["Sunrise Residence"],
  },
  {
    name: "Đặng Thuỳ Linh",
    email: "linh.dt@congty.vn",
    months: 5,
    axes: { need: 82, objection: 70, close: 62, attitude: 86 },
    sessionsWeek: 6,
    totalSessions: 71,
    infoErrors: 1,
    lastActive: "4 giờ trước",
    status: "active",
    certified: ["Sunrise Residence"],
  },
  {
    name: "Phan Thu Trang",
    email: "trang.pt@congty.vn",
    months: 4,
    axes: { need: 78, objection: 68, close: 60, attitude: 80 },
    sessionsWeek: 0,
    totalSessions: 52,
    infoErrors: 0,
    lastActive: "9 ngày trước",
    status: "idle",
    certified: ["Sunrise Residence"],
  },
  {
    name: "Vũ Minh Châu",
    email: "chau.vm@congty.vn",
    months: 3,
    axes: { need: 74, objection: 62, close: 50, attitude: 78 },
    sessionsWeek: 6,
    totalSessions: 44,
    infoErrors: 2,
    lastActive: "hôm qua",
    status: "active",
    certified: [],
  },
  {
    name: "Ngô Văn Sơn",
    email: "son.nv@congty.vn",
    months: 6,
    axes: { need: 68, objection: 58, close: 46, attitude: 74 },
    sessionsWeek: 3,
    totalSessions: 61,
    infoErrors: 2,
    lastActive: "2 ngày trước",
    status: "active",
    certified: [],
  },
  {
    name: "Nguyễn Văn Minh",
    email: "minh.nv@congty.vn",
    months: 2,
    axes: { need: 72, objection: 58, close: 44, attitude: 80 },
    sessionsWeek: 5,
    totalSessions: 23,
    infoErrors: 1,
    lastActive: "12 phút trước",
    status: "active",
    certified: [],
  },
  {
    name: "Đỗ Trung Kiên",
    email: "kien.dt@congty.vn",
    months: 1,
    axes: { need: 62, objection: 52, close: 40, attitude: 70 },
    sessionsWeek: 4,
    totalSessions: 11,
    infoErrors: 3,
    lastActive: "3 giờ trước",
    status: "risk",
    certified: [],
  },
];

/** Nhóm của Nguyễn Tiến Dũng — chỉ dùng ở màn quản trị. */
export const TEAM_DUNG: Pick<Trainee, "name" | "email" | "months" | "axes" | "certified">[] =
  [
    {
      name: "Trịnh Anh Khoa",
      email: "khoa.ta@congty.vn",
      months: 9,
      axes: { need: 84, objection: 76, close: 70, attitude: 86 },
      certified: ["Sunrise Residence", "The Mira"],
    },
    {
      name: "Lương Bảo Ngọc",
      email: "ngoc.lb@congty.vn",
      months: 5,
      axes: { need: 76, objection: 66, close: 58, attitude: 80 },
      certified: ["Sunrise Residence"],
    },
    {
      name: "Hồ Đăng Khôi",
      email: "khoi.hd@congty.vn",
      months: 2,
      axes: { need: 66, objection: 54, close: 42, attitude: 72 },
      certified: [],
    },
    {
      name: "Tạ Thu Hà",
      email: "ha.tt@congty.vn",
      months: 8,
      axes: { need: 80, objection: 74, close: 68, attitude: 82 },
      certified: ["Sunrise Residence", "The Mira"],
    },
  ];

export const LEADS = [
  { name: "Trần Thị Lan", email: "lan.tt@congty.vn", team: "Nhóm Lan" },
  { name: "Nguyễn Tiến Dũng", email: "dung.nt@congty.vn", team: "Nhóm Dũng" },
];

export const ADMINS = [
  { name: "Phạm Quốc Tuấn", email: "admin@dealmind.vn" },
  { name: "Lý Hải Yến", email: "yen.lh@congty.vn" },
];

export const UNASSIGNED = [
  { name: "Hoàng Thị Mai", email: "mai.ht@congty.vn", note: "Tạo tài khoản 3 ngày trước" },
];

/* ---------- tính toán ---------- */

/** Điểm tổng theo trọng số khung đánh giá. */
export function score(a: Axes): number {
  const keys = AXIS_KEYS.filter((k) => a[k] !== null);
  const weight = keys.reduce((n, k) => n + AXIS_WEIGHT[k], 0);
  return weight ? Math.round(keys.reduce((n, k) => n + a[k]! * AXIS_WEIGHT[k], 0) / weight) : 0;
}

export function avgAxes(people: { axes: Axes }[]): Axes {
  return averageAxes(people.map((p) => p.axes));
}

export function avgScore(people: { axes: Axes }[]): number {
  if (people.length === 0) return 0;
  return Math.round(people.reduce((n, p) => n + score(p.axes), 0) / people.length);
}

/** Trục yếu nhất của một người. */
export function weakestAxis(a: Axes): AxisKey {
  return assessedWeakestAxis(a) ?? AXIS_KEYS[0];
}

/** Tìm nhân sự theo tên hiển thị của phiên đăng nhập. */
export function findTrainee(name: string): Trainee | undefined {
  return TEAM_LAN.find((m) => m.name === name);
}

export function toneFor(value: number): "good" | "blue" | "warn" {
  if (value >= 75) return "good";
  if (value >= PASS_MARK) return "blue";
  return "warn";
}
