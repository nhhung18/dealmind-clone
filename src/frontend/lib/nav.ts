export type Route = {
  href: string;
  label: string;
  /** câu hỏi trang này trả lời — dùng cho card điều hướng ở trang chủ */
  question: string;
  blurb: string;
};

/** Thứ tự ở đây là thứ tự đọc: nav, card trang chủ và nút trước/sau đều lấy từ đây. */
export const ROUTES: Route[] = [
  {
    href: "/",
    label: "Tổng quan",
    question: "DealMind là gì?",
    blurb: "Nền tảng kiểm chứng năng lực tư vấn và mức độ sẵn sàng của Sale trước khi gặp khách hàng thật.",
  },
  {
    href: "/van-de",
    label: "Vấn đề",
    question: "Doanh nghiệp đang mất gì?",
    blurb:
      "Vì sao đào tạo truyền thống không ngăn được lỗi tư vấn sai, và nhu cầu thực tế của 3 vai trò cốt lõi.",
  },
  {
    href: "/cach-hoat-dong",
    label: "Cách hoạt động",
    question: "Sale luyện tập như thế nào?",
    blurb:
      "Vòng lặp 5 bước role-play, bộ tiêu chí 4 trục và cơ chế kiểm duyệt trước khi ghi nhận điểm số.",
  },
  {
    href: "/bang-chung",
    label: "Bằng chứng",
    question: "Căn cứ đánh giá của AI?",
    blurb:
      "Cơ chế fact-check minh bạch bám sát tài liệu dự án và bộ chỉ số cam kết đo lường thực tế.",
  },
  {
    href: "/trien-khai",
    label: "Triển khai",
    question: "Lộ trình áp dụng?",
    blurb:
      "4 bước chuẩn hóa dữ liệu và đưa DealMind vào quy trình đào tạo vận hành hàng ngày.",
  },
  {
    href: "/gia-ca",
    label: "Bảng giá",
    question: "Chi phí triển khai?",
    blurb: "Gói Starter, Professional và Enterprise — theo quy mô và mức độ tùy chỉnh.",
  },
  {
    href: "/bao-mat",
    label: "Bảo mật",
    question: "Dữ liệu nội bộ được bảo vệ thế nào?",
    blurb: "Phân tách tenant tuyệt đối, kiểm soát truy cập phân cấp và audit log đầy đủ.",
  },
];

/** Tuyến đường hiển thị trên thanh điều hướng header. */
export const NAV_ROUTES: Route[] = ROUTES.filter(
  (r) => r.href !== "/bang-chung" && r.href !== "/trien-khai"
);

export function routeIndex(href: string): number {
  return ROUTES.findIndex((r) => r.href === href);
}

export function neighbours(href: string): { prev: Route | null; next: Route | null } {
  const i = routeIndex(href);
  return {
    prev: i > 0 ? ROUTES[i - 1] : null,
    next: i >= 0 && i < ROUTES.length - 1 ? ROUTES[i + 1] : null,
  };
}
