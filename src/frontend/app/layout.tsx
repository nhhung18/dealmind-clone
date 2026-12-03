import type { Metadata } from "next";
import { Archivo, Be_Vietnam_Pro, Geist_Mono } from "next/font/google";
import NextTopLoader from "nextjs-toploader";
import "./globals.css";

/** Heading + button font — SaasAble style.
 *  Subset vietnamese đã xác minh: ✅ Archivo có, Figtree không có. */
const archivo = Archivo({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-archivo",
  display: "swap",
});

const beVietnamPro = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["300", "400", "500", "600", "700", "800"],
  variable: "--font-be-vietnam-pro",
  display: "swap",
});

const geistMono = Geist_Mono({
  subsets: ["latin"],
  variable: "--font-geist-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: {
    default: "DealMind AI Agent",
    template: "%s · DealMind",
  },
  description:
    "Nền tảng AI Sales Coaching & Role-play đa doanh nghiệp (Multi-tenant): luyện hội thoại với persona khách hàng AI, chấm kỹ năng kèm trích dẫn, và bắt lỗi nói sai thông tin sản phẩm/dịch vụ của công ty.",
  keywords: [
    "AI sales training",
    "sales roleplay",
    "multi-tenant",
    "B2B sales",
    "O2O",
    "đào tạo sale",
    "huấn luyện bán hàng",
    "DealMind",
  ],
  openGraph: {
    title: "DealMind AI Agent",
    description:
      "Biết chính xác sale nào đã sẵn sàng ra hiện trường — trước khi họ nói sai với khách thật.",
    locale: "vi_VN",
    type: "website",
  },
  icons: {
    icon: [
      { url: "/images/new_logo-removebg-preview.png", type: "image/png" },
      { url: "/favicon.ico", sizes: "32x32" },
    ],
    apple: [{ url: "/images/new_logo-removebg-preview.png" }],
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html
      lang="vi"
      suppressHydrationWarning
      className={`${archivo.variable} ${beVietnamPro.variable} ${geistMono.variable}`}
    >
      {/* Khung chung cho cả ba khu vực: marketing, đăng nhập, và app.
          Nav/Footer giới thiệu nằm ở layout của (marketing), không ở đây. */}
      <body suppressHydrationWarning>
        <NextTopLoader color="#006397" height={3} showSpinner={false} shadow="0 0 8px #006397, 0 0 4px #006397" />
        {children}
      </body>
    </html>
  );
}
