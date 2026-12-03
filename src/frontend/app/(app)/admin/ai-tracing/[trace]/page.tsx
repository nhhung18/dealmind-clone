import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { AiTraceDetailView } from "@/components/app/admin/AiTracingView";
import { LoadError } from "@/components/app/admin/form";
import PageShell from "@/components/app/PageShell";
import { pageGet } from "@/lib/page-data.server";
import type { AiTraceDetail } from "@/lib/ai-tracing";

export const metadata: Metadata = { title: "Chi tiết AI Trace", robots: { index: false, follow: false } };

export default async function Page({ params }: { params: Promise<{ trace: string }> }) {
  const { trace } = await params;
  if (!trace || !/^[0-9a-zA-Z_-]{1,120}$/.test(trace)) notFound();
  const r = await pageGet<AiTraceDetail>(`/api/v1/platform/traces/${trace}`, "chi tiết AI trace", { timeoutMs: 25000 });
  return r.data ? <AiTraceDetailView data={r.data} /> : <PageShell title="Chi tiết AI Trace" desc="Tra cứu luồng AI."><LoadError message={r.error} /></PageShell>;
}
