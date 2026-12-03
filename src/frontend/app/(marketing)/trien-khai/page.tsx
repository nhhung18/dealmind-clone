import type { Metadata } from "next";
import PageHeader from "@/components/PageHeader";
import Rollout from "@/components/Rollout";
import ProductScope from "@/components/ProductScope";
import PageNav from "@/components/PageNav";
import CTA from "@/components/CTA";

export const metadata: Metadata = {
  title: "Triển khai",
  description:
    "Bốn bước đưa DealMind vào đội sale, ai phụ trách bước nào, và phạm vi sản phẩm ở thời điểm hiện tại.",
};

export default function Page() {
  return (
    <>
      <PageHeader
        href="/trien-khai"
        title="Bốn bước, và một quyết định của ban giám đốc."
        lede="Ba bước đầu là chuẩn bị dữ liệu và hiệu chỉnh, chúng tôi làm cùng đội của bạn. Bước thứ tư mới quyết định công cụ có thực sự được dùng hay không — và đó là quyết định chính sách, không phải quyết định kỹ thuật."
      />
      <Rollout />
      <ProductScope />
      <PageNav current="/trien-khai" />
      <CTA />
    </>
  );
}
