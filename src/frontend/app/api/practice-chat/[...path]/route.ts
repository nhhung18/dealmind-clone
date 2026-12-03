import { NextResponse } from "next/server";
import { backendFetch, backendUrl, forwardedFor } from "@/lib/backend.server";
import { getSession } from "@/lib/session.server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path?: string[] }> };

const UUID_REGEX = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const POSITIVE_INT_REGEX = /^[1-9]\d*$/;
const MAX_AUDIO_BYTES = 20 * 1024 * 1024; // khớp MAX_AUDIO_MB mặc định của backend

export async function POST(request: Request, context: Context) {
  // Demo login uses public sample accounts; do not expose LLM/fact-check quota in production.
  if (process.env.NODE_ENV === "production" && process.env.DEALMIND_OPEN_ALL_FEATURES !== "1") {
    return NextResponse.json(
      { error: "Cần xác thực thật trước khi bật phòng luyện công khai." },
      { status: 503, headers: { "Cache-Control": "no-store" } }
    );
  }

  // Same-origin validation for POST
  const origin = request.headers.get("origin");
  if (origin !== new URL(request.url).origin) {
    return NextResponse.json(
      { error: "Nguồn yêu cầu không hợp lệ." },
      { status: 403, headers: { "Cache-Control": "no-store" } }
    );
  }

  const session = await getSession();
  if (!session || session.role !== "trainee") {
    return NextResponse.json(
      { error: "Bạn cần đăng nhập bằng tài khoản sale." },
      { status: 401, headers: { "Cache-Control": "no-store" } }
    );
  }

  // Ensure backend revocation / current role via backend call auth
  const auth = await backendFetch("/api/v1/auth/me", { token: session.token, timeoutMs: 4000 });
  if (!auth) {
    return NextResponse.json(
      { error: "Không kết nối được backend để kiểm tra phiên đăng nhập." },
      { status: 503, headers: { "Cache-Control": "no-store" } }
    );
  }
  if (!auth.ok) {
    return NextResponse.json(
      { error: "Phiên đăng nhập không còn hợp lệ hoặc backend chưa sẵn sàng." },
      { status: auth.status, headers: { "Cache-Control": "no-store" } }
    );
  }
  const user = await auth.json().catch(() => null);
  if (user?.role !== "trainee" || user?.email !== session.email) {
    return NextResponse.json(
      { error: "Tài khoản không còn quyền sale. Vui lòng đăng nhập lại." },
      { status: 403, headers: { "Cache-Control": "no-store" } }
    );
  }

  const segments = (await context.params).path ?? [];

  // Ghi âm lượt sale vừa nói (phòng gọi): multipart, chuyển nguyên sang backend lưu MinIO.
  if (segments.length === 4 && POSITIVE_INT_REGEX.test(segments[0]) && segments[1] === "turns"
    && POSITIVE_INT_REGEX.test(segments[2]) && segments[3] === "audio") {
    const form = await request.formData().catch(() => null);
    const audio = form?.get("audio");
    if (!(audio instanceof File) || !audio.size || audio.size > MAX_AUDIO_BYTES || !audio.type.startsWith("audio/")) {
      return NextResponse.json({ error: "Ghi âm không hợp lệ hoặc vượt 20 MB." }, { status: 400 });
    }
    const body = new FormData();
    body.append("audio", audio, audio.name || "turn.webm");
    try {
      const response = await fetch(`${backendUrl()}/api/v1/trainee/practice-chat/${segments[0]}/turns/${segments[2]}/audio`, {
        method: "POST", headers: { Authorization: `Bearer ${session.token}`, ...forwardedFor(request.headers) }, body,
        cache: "no-store", redirect: "error", signal: AbortSignal.timeout(60_000),
      });
      if (response.status === 204) return new Response(null, { status: 204, headers: { "Cache-Control": "no-store" } });
      const data = await response.json().catch(() => null);
      return NextResponse.json({ error: typeof data?.detail === "string" ? data.detail : "Chưa lưu được ghi âm." },
        { status: response.status, headers: { "Cache-Control": "no-store" } });
    } catch {
      return NextResponse.json({ error: "Không kết nối được máy chủ để lưu ghi âm." }, { status: 503 });
    }
  }

  let targetEndpoint = "";
  let backendBody = "";

  if (segments.length === 1 && segments[0] === "start") {
    targetEndpoint = "/api/v1/trainee/practice-chat/start";
    let body: unknown;
    try {
      body = await request.json();
    } catch {
      return NextResponse.json({ error: "Dữ liệu JSON không hợp lệ." }, { status: 400 });
    }
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return NextResponse.json({ error: "Dữ liệu yêu cầu không hợp lệ." }, { status: 400 });
    }
    const input = body as Record<string, unknown>;
    if (Object.keys(input).some((key) => !["project_id", "persona_id", "mode", "session_date", "channel", "assignment_id", "scenario_id", "audio_consent", "image_consent"].includes(key))) {
      return NextResponse.json({ error: "Dữ liệu có trường không được phép." }, { status: 400 });
    }
    const projectId = typeof input.project_id === "string" ? input.project_id.trim() : "";
    const personaId = typeof input.persona_id === "string" ? input.persona_id.trim() : "";
    const mode = input.mode;
    const channel = input.channel === undefined ? "chat" : input.channel;
    if ([input.audio_consent, input.image_consent].some(value => value !== undefined && typeof value !== "boolean") || channel === "voice" && input.audio_consent !== true) {
      return NextResponse.json({ error: "Cần đồng ý xử lý và lưu ghi âm trước khi gọi." }, { status: 400 });
    }
    const sessionDate = typeof input.session_date === "string" ? input.session_date.trim() : "";

    if (
      !projectId || projectId.length > 64 ||
      !UUID_REGEX.test(personaId) ||
      (mode !== "guided" && mode !== "solo") ||
      (channel !== "chat" && channel !== "voice") ||
      !/^\d{4}-\d{2}-\d{2}$/.test(sessionDate)
    ) {
      return NextResponse.json(
        { error: "Thông tin bắt đầu phiên không hợp lệ (cần project_id, persona_id UUID, mode và session_date YYYY-MM-DD)." },
        { status: 400 }
      );
    }
    if ([input.assignment_id, input.scenario_id].some(id => id !== undefined && (typeof id !== "string" || !UUID_REGEX.test(id)))) return NextResponse.json({ error: "Bài được giao hoặc kịch bản không hợp lệ." }, { status: 400 });
    if (input.assignment_id && input.scenario_id) return NextResponse.json({ error: "Chọn một bài được giao hoặc một kịch bản luyện tự do." }, { status: 400 });
    backendBody = JSON.stringify({
      ...(input.audio_consent !== undefined ? { audio_consent: input.audio_consent } : {}),
      ...(input.image_consent !== undefined ? { image_consent: input.image_consent } : {}),
      ...(input.assignment_id ? { assignment_id: input.assignment_id } : {}),
      ...(input.scenario_id ? { scenario_id: input.scenario_id } : {}),
      project_id: projectId,
      persona_id: personaId,
      mode,
      session_date: sessionDate,
      channel,
    });
  } else if (segments.length === 1 && segments[0] === "briefing") {
    // Tờ phao trước cuộc gọi: cùng bộ chọn với start nhưng không mở phiên, không cần đồng ý ghi âm.
    targetEndpoint = "/api/v1/trainee/practice-chat/briefing";
    const input = await request.json().catch(() => null) as Record<string, unknown> | null;
    if (!input || typeof input !== "object" || Array.isArray(input)) {
      return NextResponse.json({ error: "Dữ liệu yêu cầu không hợp lệ." }, { status: 400 });
    }
    if (Object.keys(input).some((key) => !["project_id", "persona_id", "session_date", "assignment_id", "scenario_id"].includes(key))) {
      return NextResponse.json({ error: "Dữ liệu có trường không được phép." }, { status: 400 });
    }
    const projectId = typeof input.project_id === "string" ? input.project_id.trim() : "";
    const personaId = typeof input.persona_id === "string" ? input.persona_id.trim() : "";
    const sessionDate = typeof input.session_date === "string" ? input.session_date.trim() : "";
    if (!projectId || projectId.length > 64 || !UUID_REGEX.test(personaId) || !/^\d{4}-\d{2}-\d{2}$/.test(sessionDate)) {
      return NextResponse.json({ error: "Thông tin tờ phao không hợp lệ (cần project_id, persona_id UUID và session_date YYYY-MM-DD)." }, { status: 400 });
    }
    if ([input.assignment_id, input.scenario_id].some(id => id !== undefined && (typeof id !== "string" || !UUID_REGEX.test(id)))) return NextResponse.json({ error: "Bài được giao hoặc kịch bản không hợp lệ." }, { status: 400 });
    if (input.assignment_id && input.scenario_id) return NextResponse.json({ error: "Chọn một bài được giao hoặc một kịch bản luyện tự do." }, { status: 400 });
    backendBody = JSON.stringify({
      ...(input.assignment_id ? { assignment_id: input.assignment_id } : {}),
      ...(input.scenario_id ? { scenario_id: input.scenario_id } : {}),
      project_id: projectId,
      persona_id: personaId,
      session_date: sessionDate,
    });
  } else if (segments.length === 2 && POSITIVE_INT_REGEX.test(segments[0])) {
    const sessionId = segments[0];
    const action = segments[1];

    if (action === "turn") {
      targetEndpoint = `/api/v1/trainee/practice-chat/${sessionId}/turn`;
      let body: unknown;
      try {
        body = await request.json();
      } catch {
        return NextResponse.json({ error: "Dữ liệu JSON không hợp lệ." }, { status: 400 });
      }
      if (!body || typeof body !== "object" || Array.isArray(body)) {
        return NextResponse.json({ error: "Dữ liệu yêu cầu không hợp lệ." }, { status: 400 });
      }
      const input = body as Record<string, unknown>;
      if (Object.keys(input).some((key) => !["sale_text", "hint_level", "expected_turn_no"].includes(key))) {
        return NextResponse.json({ error: "Dữ liệu có trường không được phép." }, { status: 400 });
      }
      const saleText = typeof input.sale_text === "string" ? input.sale_text.trim() : "";
      const expectedTurnNo = input.expected_turn_no;
      if (typeof expectedTurnNo !== "number" || !Number.isInteger(expectedTurnNo) || expectedTurnNo < 1 || expectedTurnNo > 200) {
        return NextResponse.json({ error: "Số thứ tự lượt nói không hợp lệ." }, { status: 400 });
      }
      if (!saleText || saleText.length > 4000) {
        return NextResponse.json({ error: "Tin nhắn sale không hợp lệ (1-4000 ký tự)." }, { status: 400 });
      }
      let hintLevel: number | undefined;
      if (input.hint_level !== undefined) {
        if (
          typeof input.hint_level !== "number" ||
          !Number.isInteger(input.hint_level) ||
          input.hint_level < 0 ||
          input.hint_level > 3
        ) {
          return NextResponse.json({ error: "Mức gợi ý phải là số nguyên từ 0 đến 3." }, { status: 400 });
        }
        hintLevel = input.hint_level;
      }
      backendBody = JSON.stringify({
        sale_text: saleText,
        expected_turn_no: expectedTurnNo,
        ...(hintLevel !== undefined ? { hint_level: hintLevel } : {}),
      });
    } else if (action === "end") {
      const body = await request.json().catch(() => null);
      if (!body || typeof body !== "object" || Array.isArray(body) || Object.keys(body).length !== 0) {
        return NextResponse.json({ error: "Kết thúc phiên chỉ nhận JSON rỗng." }, { status: 400 });
      }
      targetEndpoint = `/api/v1/trainee/practice-chat/${sessionId}/end`;
      backendBody = JSON.stringify({});
    } else {
      return NextResponse.json({ error: "Chức năng không tồn tại." }, { status: 404 });
    }
  } else {
    return NextResponse.json({ error: "Chức năng không tồn tại." }, { status: 404 });
  }

  try {
    const response = await fetch(`${backendUrl()}${targetEndpoint}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${session.token}`,
        ...forwardedFor(request.headers),
      },
      body: backendBody,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(120_000),
    });

    const requestId = response.headers.get("x-request-id");
    const headers: Record<string, string> = { "Cache-Control": "no-store" };
    if (requestId && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(requestId)) headers["X-Request-ID"] = requestId;
    if (response.status === 204) {
      return new Response(null, { status: 204, headers });
    }

    if (!response.ok) {
      const errorData = await response.json().catch(() => null);
      const detail =
        typeof errorData?.detail === "string"
          ? errorData.detail
          : typeof errorData?.error === "string"
            ? errorData.error
            : `Dịch vụ luyện tập trả lỗi mã ${response.status}.`;
      const sanitized = detail.toLowerCase().includes("key")
        ? "Lỗi cấu hình xác thực dịch vụ kiểm chứng."
        : detail;
      return NextResponse.json(
        { error: sanitized + (headers["X-Request-ID"] ? ` Mã hỗ trợ: ${requestId}` : "") },
        { status: response.status, headers }
      );
    }

    const data = await response.json();
    return NextResponse.json(data, { status: 200, headers });
  } catch {
    return NextResponse.json(
      { error: "Không kết nối được dịch vụ luyện tập hoặc quá thời gian phản hồi. Thử lại sau." },
      { status: 503, headers: { "Cache-Control": "no-store" } }
    );
  }
}

export async function GET() {
  return NextResponse.json({ error: "Phương thức không được hỗ trợ." }, { status: 405 });
}
