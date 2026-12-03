import type { IconName } from "@/components/app/Icon";
import type { Role } from "./roles";

export type NavItem = {
  href: string;
  label: string;
  /** mô tả ngắn, dùng cho tiêu đề trang con và tooltip */
  desc: string;
  icon: IconName;
  placement?: "account";
};

export type NavGroup = {
  title: string;
  items: NavItem[];
};

/**
 * Nguồn duy nhất cho điều hướng khu vực app: sidebar, tiêu đề trang con và
 * danh sách chức năng trên bảng điều khiển đều đọc từ đây.
 */
export const APP_NAV: Record<Role, NavGroup[]> = {
  trainee: [
    {
      title: "Luyện tập",
      items: [
        {
          href: "/trainee/phong-luyen",
          label: "Phòng luyện tập",
          desc: "Luyện với khách AI: chọn chế độ nhắn tin hoặc gọi thoại trong cùng một không gian.",
          icon: "chat",
        },
        {
          href: "/trainee/lo-trinh",
          label: "Lộ trình huấn luyện",
          desc: "Cây kỹ năng theo từng chặng và bài luyện được giao.",
          icon: "route",
        },
      ],
    },
    {
      title: "Tài liệu",
      items: [
        {
          href: "/trainee/tai-lieu",
          label: "Tài liệu sản phẩm",
          desc: "Bảng hàng, chính sách và pháp lý từng dự án — nguồn duy nhất để trả lời khách cho đúng.",
          icon: "doc",
        },
      ],
    },
    {
      title: "Kết quả",
      items: [
        {
          href: "/trainee/tien-bo",
          label: "Lịch sử phiên",
          desc: "Danh sách các phiên đã luyện, điểm số và liên kết xem chi tiết.",
          icon: "trend",
        },
        {
          href: "/trainee/bao-cao",
          label: "Phân tích",
          desc: "Điểm theo tiêu chí công ty, câu trích dẫn và cảnh báo nói sai thông tin.",
          icon: "report",
        },
        {
          href: "/trainee/gop-y",
          label: "Góp ý của trưởng nhóm",
          desc: "Nhận xét bổ sung sau khi phiên luyện được duyệt.",
          icon: "comment",
        },
      ],
    },
    {
      title: "Chứng nhận",
      items: [
        {
          href: "/trainee/chung-nhan",
          label: "Chứng nhận dự án",
          desc: "Trạng thái đạt hay chưa đạt cho từng dự án đang mở bán.",
          icon: "badge",
        },
      ],
    },
  ],

  lead: [
    {
      title: "Tổng quan",
      items: [
        {
          href: "/lead",
          label: "Bảng điều khiển đội",
          desc: "Tình hình chung của nhóm và việc đang chờ bạn xử lý.",
          icon: "home",
        },
        {
          href: "/lead/du-an",
          label: "Dự án",
          desc: "Tài liệu, bài luyện và tiến độ theo dự án",
          icon: "folder",
        },
      ],
    },
    {
      title: "Duyệt & thẩm định",
      items: [
        {
          href: "/lead/hang-doi",
          label: "Thẩm định luyện tập",
          desc: "Phiên sát ngưỡng, phiên bị khiếu nại và mẫu ngẫu nhiên.",
          icon: "inbox",
        },
        {
          href: "/lead/gop-y",
          label: "Góp ý & chỉnh điểm",
          desc: "Sửa điểm kèm lý do; lý do được dùng để hiệu chỉnh hệ thống.",
          icon: "comment",
        },
      ],
    },
    {
      title: "Đội ngũ",
      items: [
        {
          href: "/lead/nhan-su",
          label: "Danh sách nhân sự",
          desc: "Từng người trong nhóm và trạng thái luyện tập của họ.",
          icon: "users",
        },
        {
          href: "/lead/nang-luc",
          label: "Bản đồ năng lực",
          desc: "Điểm theo tiêu chí công ty của từng nhân sự và cả nhóm.",
          icon: "map",
        },
        {
          href: "/lead/giao-bai",
          label: "Giao bài luyện",
          desc: "Gán nhiệm vụ đúng điểm yếu và theo dõi mức cải thiện.",
          icon: "assign",
        },
        {
          href: "/lead/kich-ban",
          label: "Kịch bản của nhóm",
          desc: "Kịch bản nhóm đang dùng: đổi tên, phạm vi, lưu trữ; dựng bản mới ở xưởng kịch bản.",
          icon: "persona",
        },
      ],
    },
    {
      title: "Báo cáo",
      items: [
        {
          href: "/lead/chung-nhan",
          label: "Tiến độ chứng nhận",
          desc: "Ai đã đủ điều kiện nhận lead dự án mới, ai còn thiếu gì.",
          icon: "badge",
        },
      ],
    },
  ],

  company_admin: [
    {
      title: "Tổng quan",
      items: [
        { href: "/cong-ty/goi-dich-vu", label: "Gói dịch vụ", desc: "Đăng ký gói, thanh toán và xem hạn mức còn lại.", icon: "trend", placement: "account" },
        { href: "/cong-ty", label: "Tổng quan công ty", desc: "Thông tin và quy mô sử dụng của công ty bạn.", icon: "home" },
      ],
    },
    {
      title: "Người dùng",
      items: [
        { href: "/cong-ty/nguoi-dung", label: "Tài khoản & phân quyền", desc: "Tạo tài khoản, gán vai trò, khoá hoặc mở lại truy cập.", icon: "users" },
        { href: "/cong-ty/doi-nhom", label: "Cơ cấu đội nhóm", desc: "Nối nhân viên với trưởng nhóm phụ trách.", icon: "map" },
      ],
    },
    {
      title: "Tri thức",
      items: [
        { href: "/cong-ty/du-an", label: "Dự án", desc: "Danh mục dự án đang mở bán và trạng thái tài liệu từng dự án.", icon: "folder" },
        { href: "/cong-ty/tai-lieu", label: "Kho tài liệu", desc: "Bảng hàng, chính sách chiết khấu, tiến độ pháp lý.", icon: "doc" },
      ],
    },
    {
      title: "Huấn luyện",
      items: [
        { href: "/cong-ty/kich-ban", label: "Kịch bản & chân dung khách", desc: "Tạo tình huống và chỉnh mức độ khó tính của khách hàng AI.", icon: "persona" },
        { href: "/cong-ty/khung-danh-gia", label: "Khung đánh giá", desc: "Tiêu chí riêng, thang điểm và trọng số theo chuẩn công ty.", icon: "rubric" },
        { href: "/cong-ty/lo-trinh", label: "Lộ trình huấn luyện", desc: "Chặng, bài học và yêu cầu luyện mà sale đi qua theo thứ tự.", icon: "route" },
      ],
    },
    {
      title: "Vận hành",
      items: [
        { href: "/cong-ty/chat-luong", label: "Chất lượng chấm điểm", desc: "Độ khớp giữa điểm hệ thống và điểm quản lý đã duyệt.", icon: "quality" },
        { href: "/cong-ty/nhat-ky", label: "Nhật ký hệ thống", desc: "Lịch sử thao tác trên điểm số, phục vụ đối chiếu khi khiếu nại.", icon: "log" },
        { href: "/cong-ty/cau-hinh", label: "Cấu hình chung", desc: "Giới hạn thời lượng phiên, ngưỡng cảnh báo, thiết lập vận hành.", icon: "settings" },
      ],
    },
  ],

  admin: [
    {
      title: "Nền tảng",
      items: [
        {
          href: "/admin",
          label: "Bảng điều khiển",
          desc: "Tình trạng hệ thống và mức độ sử dụng của mọi công ty.",
          icon: "home",
        },
        {
          href: "/admin/cong-ty",
          label: "Công ty",
          desc: "Tạo, khoá hoặc mở công ty và cấp tài khoản quản trị cho từng công ty.",
          icon: "users",
        },
        { href: "/admin/su-dung", label: "Sử dụng & chi phí", desc: "Mức tiêu thụ, ngân sách và chi phí AI từng công ty.", icon: "trend" },
        { href: "/admin/goi-dich-vu", label: "Gói dịch vụ & bảng giá", desc: "Gói, hạn mức và đơn giá dịch vụ AI.", icon: "settings" },
        { href: "/admin/van-hanh", label: "Vận hành & hỗ trợ", desc: "Sức khỏe dịch vụ, tác vụ lỗi, request ID và backup.", icon: "quality" },
        { href: "/admin/ai-tracing", label: "AI Tracing", desc: "Theo dõi luồng AI, độ trễ, token và lỗi theo công ty.", icon: "route" },
        { href: "/admin/nhat-ky", label: "Nhật ký nền tảng", desc: "Người thực hiện, lý do và lịch sử thay đổi.", icon: "log" },
        { href: "/admin/thong-bao", label: "Thông báo", desc: "Thông báo bảo trì và vận hành cho khách hàng.", icon: "comment" },
        { href: "/admin/quan-tri-vien", label: "Đội vận hành", desc: "Cấp và thu hồi quyền quản trị nền tảng.", icon: "users" },
        { href: "/admin/bao-mat", label: "Bảo mật tài khoản", desc: "Mật khẩu và phiên đăng nhập của bạn.", icon: "settings" },
      ],
    },
  ],
};

export function navItems(role: Role): NavItem[] {
  return APP_NAV[role].flatMap((g) => g.items);
}

export function findNavItem(role: Role, href: string): NavItem | null {
  return navItems(role).find((i) => i.href === href) ?? null;
}

/** Mục đang mở — khớp chính xác, hoặc đồng bộ phòng gọi theo phòng luyện tập. */
export function isActive(itemHref: string, pathname: string): boolean {
  if (itemHref === "/trainee/phong-luyen" && (pathname === "/trainee/phong-goi" || pathname.startsWith("/trainee/phong-goi/"))) {
    return true;
  }
  return pathname === itemHref;
}

