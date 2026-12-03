import { NextResponse } from "next/server";
import { forwardedFor } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export async function POST(request: Request) {
  if (request.headers.get("origin") !== new URL(request.url).origin) return NextResponse.json({ error: "Nguồn yêu cầu không hợp lệ." }, { status: 403 });

  const session = await getSession();
  if (!session || session.role !== "trainee") {
    return NextResponse.json({ error: "Bạn cần đăng nhập bằng tài khoản sale." }, { status: 401 });
  }
  try {
    const formData = await request.formData();
    const backend = (process.env.BACKEND_URL || process.env.FACT_CHECK_BACKEND_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

    const response = await fetch(`${backend}/api/voice/transcribe`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session.token}`, ...forwardedFor(request.headers) },
      body: formData,
      cache: "no-store",
      signal: AbortSignal.timeout(120_000),
    });

    const headers = { "Cache-Control": "no-store", ...(response.headers.get("x-request-id") ? { "X-Request-ID": response.headers.get("x-request-id")! } : {}) };
    if (!response.ok) {
      const data = await response.json().catch(() => null);
      const detail = response.status < 500 && typeof data?.detail === "string" ? data.detail.slice(0, 400) : "Dịch vụ nhận dạng giọng nói chưa sẵn sàng.";
      return NextResponse.json(
        { error: detail },
        { status: response.status, headers }
      );
    }

    const data = await response.json();
    return NextResponse.json(data, { headers });
  } catch {
    return NextResponse.json(
      { error: "Không kết nối được dịch vụ nhận dạng giọng nói." },
      { status: 503 }
    );
  }
}
