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
    const body = await request.json();
    const backend = (
      process.env.BACKEND_URL ||
      process.env.FACT_CHECK_BACKEND_URL ||
      "http://127.0.0.1:8000"
    ).replace(/\/$/, "");

    const response = await fetch(`${backend}/api/voice/tts`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.token}`,
        ...forwardedFor(request.headers),
      },
      body: JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(120_000),
    });

    const headers = { "Cache-Control": "no-store", ...(response.headers.get("x-request-id") ? { "X-Request-ID": response.headers.get("x-request-id")! } : {}) };
    if (!response.ok) {
      return NextResponse.json(
        { error: "Chưa phát được giọng khách AI. Kiểm tra phiên luyện, hạn mức hoặc dịch vụ giọng nói." },
        { status: response.status, headers }
      );
    }

    const audioBuffer = await response.arrayBuffer();
    return new Response(audioBuffer, {
      status: 200,
      headers: { ...headers, "Content-Type": "audio/wav" },
    });
  } catch {
    return NextResponse.json(
      { error: "Không kết nối được dịch vụ TTS." },
      { status: 503 }
    );
  }
}
