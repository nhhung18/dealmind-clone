import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { companyPageLabel, renderCompanyPage } from "@/components/app/admin/company-pages";

type Props = { params: Promise<{ slug?: string[] }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug = [] } = await params;
  return { title: companyPageLabel(slug) ?? "Không tìm thấy", robots: { index: false, follow: false } };
}

/**
 * Khu quản trị nội bộ công ty. Middleware chỉ cho vai trò `company_admin` vào; công ty là
 * công ty của tài khoản đăng nhập nên không có trong URL và không chọn được công ty khác.
 */
export default async function Page({ params }: Props) {
  const { slug = [] } = await params;
  return renderCompanyPage(slug) ?? notFound();
}
