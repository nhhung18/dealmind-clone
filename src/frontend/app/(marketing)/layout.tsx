import Nav from "@/components/Nav";
import SiteFooter from "@/components/SiteFooter";
import AnimateProvider from "@/components/ui/AnimateProvider";

/** Khung cho các trang giới thiệu. Khu vực đăng nhập và app không dùng khung này. */
export default function MarketingLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <>
      <Nav />
      <main id="top">{children}</main>
      <SiteFooter />
      <AnimateProvider />
    </>
  );
}
