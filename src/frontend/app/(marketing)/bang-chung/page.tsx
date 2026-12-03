import type { Metadata } from "next";
import PageHeader from "@/components/PageHeader";
import StarFeatures from "@/components/StarFeatures";
import Metrics from "@/components/Metrics";
import PageNav from "@/components/PageNav";

export const metadata: Metadata = {
  title: "Bằng chứng",
  description:
    "Ba cơ chế khiến điểm số của DealMind kiểm chứng được, và bộ chỉ số chúng tôi cam kết đo rồi công bố cho doanh nghiệp.",
};

export default function Page() {
  return (
    <>
      <PageHeader
        href="/bang-chung"
        title="Vì sao tin được điểm của AI?"
        lede="Đây là câu hỏi đầu tiên mọi doanh nghiệp đặt ra, và là câu khó nhất. Chúng tôi trả lời bằng ba cơ chế có thể kiểm chứng, cộng một bộ chỉ số cam kết công bố dù con số đẹp hay xấu."
      />
      <StarFeatures />
      <Metrics />
      <PageNav current="/bang-chung" />
    </>
  );
}
