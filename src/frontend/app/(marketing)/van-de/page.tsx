import type { Metadata } from "next";
import PageHeader from "@/components/PageHeader";
import Problem from "@/components/Problem";
import PullQuote from "@/components/PullQuote";
import Roles from "@/components/Roles";
import PageNav from "@/components/PageNav";

export const metadata: Metadata = {
  title: "Vấn đề",
  description:
    "Vì sao role-play đơn thuần không chữa được chất lượng tư vấn, và vì sao người đau, người dùng, người quyết chi là ba người khác nhau.",
};

export default function Page() {
  return (
    <>
      <PageHeader
        href="/van-de"
        title="“Tư vấn kém” thường không phải là thiếu kỹ năng."
        lede="Đội sale O2O tuyển mới liên tục, chất lượng tư vấn không đồng đều, và không có kênh luyện tập trước khi ra hiện trường. Nhưng nếu chẩn sai nguyên nhân thì luyện tập bao nhiêu cũng không chữa được."
      />
      <Problem />
      <PullQuote />
      <Roles />
      <PageNav current="/van-de" />
    </>
  );
}
