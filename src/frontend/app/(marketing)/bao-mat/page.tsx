import type { Metadata } from "next";
import Link from "next/link";
import PageHeader from "@/components/PageHeader";
import { CONTACT_HREF } from "@/lib/site";

export const metadata: Metadata = {
  title: "Bảo mật & Tuân thủ — DealMind",
  description: "Kiến trúc bảo mật multi-tenant, phân tách dữ liệu nghiêm ngặt, định hướng theo Nghị định 13/2023 về bảo vệ dữ liệu cá nhân.",
};

const PILLARS = [
  {
    icon: "🔒",
    title: "Phân tách tenant tuyệt đối",
    body: "Mỗi doanh nghiệp hoạt động trong một namespace độc lập. API key xác định tenant — không có tham số tenant_id nào được truyền từ client. Một yêu cầu không thể truy cập dữ liệu của tenant khác.",
  },
  {
    icon: "📄",
    title: "Tài liệu nội bộ giữ nguyên trong tenant",
    body: "Hồ sơ pháp lý, bảng giá, kịch bản nội bộ bạn tải lên chỉ được dùng để fact-check cho phiên luyện của doanh nghiệp bạn. Không chia sẻ cho mô hình chung hoặc tenant khác.",
  },
  {
    icon: "🛡️",
    title: "Kiểm soát truy cập phân cấp",
    body: "Platform admin → Tenant admin → Lead/Manager → Sale. Mỗi cấp chỉ thấy dữ liệu thuộc phạm vi mình. Sale không thấy kết quả của đồng nghiệp; Manager không thấy dữ liệu ngoài nhóm.",
  },
  {
    icon: "🔐",
    title: "Không lưu khóa API phía client",
    body: "Khóa tích hợp AI và khóa dịch vụ bên thứ ba được lưu ở server — không bao giờ đưa vào biến NEXT_PUBLIC_* hay gửi về browser. Frontend chỉ nhận token phiên ngắn hạn.",
  },
  {
    icon: "✅",
    title: "Trung thực kết quả",
    body: "Hệ thống không hiển thị thông báo lưu thành công nếu backend chưa xác nhận. Mọi điểm đánh giá, nhận xét fact-check đều gắn với phiên luyện thực tế đã hoàn tất.",
  },
  {
    icon: "🗑️",
    title: "Quyền xóa dữ liệu",
    body: "Tenant admin có thể yêu cầu xóa toàn bộ dữ liệu phiên luyện, tài liệu và tài khoản người dùng thuộc tenant. Dữ liệu bị xóa không được giữ lại để huấn luyện mô hình.",
  },
];

const COMPLIANCE = [
  { label: "Theo Nghị định 13/2023/NĐ-CP", desc: "Thu thập dữ liệu cá nhân tối thiểu, đúng mục đích. Ghi âm và hình ảnh camera chỉ được xử lý khi người dùng đồng ý trước mỗi phiên." },
  { label: "Mật khẩu & đăng nhập", desc: "Mật khẩu băm scrypt có salt, không lưu dạng đọc được. Nhập sai nhiều lần liên tiếp sẽ tạm khóa đăng nhập." },
  { label: "HTTPS toàn bộ", desc: "Mọi luồng dữ liệu đều qua TLS — không có kết nối HTTP không mã hóa nào được cho phép." },
  { label: "Audit log", desc: "Mọi thao tác ghi (tạo phiên, tải tài liệu, cấp quyền) được ghi vào audit log với timestamp và actor." },
];

export default function BaoMatPage() {
  return (
    <>
      <PageHeader
        href="/bao-mat"
        title="Dữ liệu nội bộ của bạn — giữ nguyên trong tenant của bạn"
        lede="Kiến trúc multi-tenant với phân tách dữ liệu nghiêm ngặt, thiết kế để doanh nghiệp có thể kiểm toán và tuân thủ từng bước."
      />

      {/* Pillars */}
      <section className="section">
        <div className="wrap">
          <div className="flex flex-col gap-8 md:gap-10">
            <div className="flex flex-col items-center text-center gap-2 sm:gap-3" data-animate>
              <span className="eyebrow">Nguyên tắc thiết kế</span>
              <h2 className="font-display font-bold text-[clamp(1.75rem,3vw,2.5rem)] leading-[1.1] tracking-[-0.03em] text-ink max-w-[560px]">
                6 trụ cột bảo mật cốt lõi
              </h2>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {PILLARS.map((p, i) => (
                <div
                  key={p.title}
                  className="rounded-[24px] md:rounded-[28px] bg-mist p-6 flex flex-col gap-3"
                  data-animate
                  data-delay={String(Math.min(i % 3 + 1, 5))}
                >
                  <span className="text-3xl leading-none">{p.icon}</span>
                  <div className="flex flex-col gap-1.5">
                    <h3 className="font-display font-semibold text-[16px] text-ink">{p.title}</h3>
                    <p className="text-[14px] leading-[1.65] text-ink2">{p.body}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Compliance strip */}
      <section className="section">
        <div className="wrap">
          <div className="rounded-[32px] md:rounded-[40px] bg-mist p-8 md:p-12" data-animate>
            <div className="flex flex-col gap-6 md:gap-8">
              <div className="flex flex-col gap-2">
                <span className="eyebrow">Tuân thủ & Tiêu chuẩn</span>
                <h2 className="font-display font-bold text-[clamp(1.5rem,2.5vw,2rem)] leading-tight tracking-tight text-ink max-w-[480px]">
                  Xây theo tiêu chuẩn doanh nghiệp từ đầu
                </h2>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {COMPLIANCE.map((item, i) => (
                  <div
                    key={item.label}
                    className="rounded-[16px] bg-paper p-5 flex flex-col gap-1.5"
                    data-animate
                    data-delay={String(i + 1)}
                  >
                    <p className="font-semibold text-[14px] text-blue">{item.label}</p>
                    <p className="text-[13px] leading-[1.6] text-ink2">{item.desc}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="section">
        <div className="wrap">
          <div className="rounded-[24px] bg-blue p-8 md:p-12 flex flex-col items-center text-center gap-4" data-animate>
            <h3 className="font-display font-bold text-[clamp(1.5rem,2.5vw,2rem)] text-white leading-tight">
              Cần báo cáo bảo mật chi tiết hơn?
            </h3>
            <p className="text-[15px] text-white/80 max-w-[480px]">
              Đội ngũ kỹ thuật DealMind có thể cung cấp tài liệu kiến trúc và questionnaire bảo mật cho quy trình procurement của bạn.
            </p>
            <Link
              href={CONTACT_HREF || "/login"}
              className="inline-flex items-center rounded-full bg-white px-8 py-3 text-[14px] font-semibold text-blue no-underline transition-all hover:bg-white/90"
            >
              {CONTACT_HREF ? "Yêu cầu tài liệu bảo mật" : "Đăng nhập dùng thử"}
            </Link>
          </div>
        </div>
      </section>
    </>
  );
}
