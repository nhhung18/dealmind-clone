import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import FeaturePlaceholder from "@/components/app/FeaturePlaceholder";
import { findNavItem } from "@/lib/app-nav";
import { getSession } from "@/lib/session.server";

const ROLE = "trainee" as const;

type Props = { params: Promise<{ slug: string[] }> };

/** Tiêu đề tab lấy từ chính cấu hình sidebar, khỏi khai báo hai nơi. */
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const item = findNavItem(ROLE, `/${ROLE}/${slug.join("/")}`);
  return {
    title: item?.label ?? "Không tìm thấy",
    robots: { index: false, follow: false },
  };
}

export default async function Page({ params }: Props) {
  const session = await getSession();
  if (!session) redirect("/login");

  const { slug } = await params;
  const item = findNavItem(ROLE, `/${ROLE}/${slug.join("/")}`);
  if (!item) notFound();

  return <FeaturePlaceholder role={ROLE} item={item} />;
}
