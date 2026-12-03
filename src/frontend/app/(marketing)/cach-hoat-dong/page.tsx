import type { Metadata } from "next";
import PageHeader from "@/components/PageHeader";
import HowItWorks from "@/components/HowItWorks";
import Rubric from "@/components/Rubric";
import PageNav from "@/components/PageNav";

export const metadata: Metadata = {
  title: "Cách hoạt động",
  description:
    "Vòng lặp năm bước, luồng human-in-the-loop và rubric bốn trục — điểm chỉ thành chính thức sau khi quản lý duyệt.",
};

export default function Page() {
  return (
    <>
      <PageHeader
        href="/cach-hoat-dong"
        title="Một vòng lặp khép kín, với con người chốt chặn cuối."
        lede="DealMind không phải chatbot trò chuyện về bán hàng. Giá trị nằm ở vòng lặp lặp lại được, và ở chỗ điểm số chỉ thành chính thức sau khi quản lý duyệt."
      />
      <HowItWorks />
      <Rubric />
      <PageNav current="/cach-hoat-dong" />
    </>
  );
}
