import { NextResponse } from "next/server";
import { getSession } from "@/lib/session.server";
import { backendFetch, backendUrl, forwardedFor } from "@/lib/backend.server";

export const runtime = "nodejs";

const MAX_FRAMES = 60; // khớp backend (src/services/vision_processor.py)
const MAX_FRAME_BYTES = 80_000;

export async function POST(request: Request) {
  if (process.env.NODE_ENV === "production" && process.env.DEALMIND_OPEN_ALL_FEATURES !== "1") {
    return NextResponse.json({ error: "Cần xác thực thật trước khi bật phân tích khuôn mặt công khai." }, { status: 503 });
  }
  if (request.headers.get("origin") !== new URL(request.url).origin) {
    return NextResponse.json({ error: "Nguồn yêu cầu không hợp lệ." }, { status: 403 });
  }
  const session = await getSession();
  if (!session || session.role !== "trainee") {
    return NextResponse.json({ error: "Bạn cần đăng nhập bằng tài khoản sale." }, { status: 401 });
  }
  const auth = await backendFetch("/api/v1/auth/me", { token: session.token, timeoutMs: 4000 });
  if (!auth) return NextResponse.json({ error: "Không kiểm tra được phiên đăng nhập." }, { status: 503 });
  if (!auth.ok) return NextResponse.json({ error: "Phiên đăng nhập không còn hợp lệ." }, { status: auth.status });
  const user = await auth.json().catch(() => null);
  if (user?.role !== "trainee" || user?.email !== session.email) {
    return NextResponse.json({ error: "Tài khoản không còn quyền sale. Vui lòng đăng nhập lại." }, { status: 403 });
  }
  try {
    const formData = await request.formData();
    const meta = formData.get("meta");
    const sessionId = formData.get("session_id"), turnNo = formData.get("turn_no");
    if (typeof sessionId !== "string" || !/^[1-9]\d*$/.test(sessionId) || typeof turnNo !== "string" || !/^[1-9]\d*$/.test(turnNo)) {
      return NextResponse.json({ error: "Cần phiên luyện và lượt nói hợp lệ." }, { status: 422 });
    }
    if (typeof meta !== "string" || !meta.length || meta.length > 4000) {
      return NextResponse.json({ error: "Thông tin khung hình không hợp lệ." }, { status: 422 });
    }
    let timestamps: unknown;
    try { timestamps = (JSON.parse(meta) as { timestamps?: unknown }).timestamps; } catch {
      return NextResponse.json({ error: "Thông tin khung hình không hợp lệ." }, { status: 422 });
    }
    // Khung JPEG nhỏ chụp khi Sale nói; server phân tích sau cuộc gọi rồi xoá ảnh
    const frames = formData.getAll("frames");
    if (!Array.isArray(timestamps) || frames.length !== timestamps.length || frames.length > MAX_FRAMES) {
      return NextResponse.json({ error: "Số khung hình không hợp lệ." }, { status: 422 });
    }
    if (frames.some((frame) => !(frame instanceof File) || frame.type !== "image/jpeg" || !frame.size || frame.size > MAX_FRAME_BYTES)) {
      return NextResponse.json({ error: "Khung hình phải là ảnh JPEG nhỏ hơn 80 KB." }, { status: 413 });
    }
    const upload = new FormData();
    upload.append("meta", meta);
    upload.append("session_id", sessionId);
    upload.append("turn_no", turnNo);
    for (const frame of frames as File[]) upload.append("frames", frame, frame.name || "frame.jpg");

    const response = await fetch(`${backendUrl()}/api/voice/vision`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session.token}`, ...forwardedFor(request.headers) },
      body: upload,
      cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(20_000)]),
    });

    if (!response.ok) {
      return NextResponse.json(
        { error: "Chưa lưu được khung hình camera." },
        { status: response.status }
      );
    }

    const data = await response.json();
    return NextResponse.json(data);
  } catch {
    return NextResponse.json(
      { error: "Không kết nối được máy chủ để lưu khung hình camera." },
      { status: 503 }
    );
  }
}
