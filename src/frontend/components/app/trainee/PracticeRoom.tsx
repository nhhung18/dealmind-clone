"use client";

import { reportQuotaError } from "@/lib/quota";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Badge } from "../kit";
import PersonaPicker from "./PersonaPicker";
import TrainingChoice from "./TrainingChoice";
import { practiceTarget } from "@/lib/practice-target";
import { DIFFICULTY } from "@/lib/admin";
import {
  MODE_META,
  type HelpLevel,
  type PracticeMode,
} from "@/lib/demo/coach";
import type {
  CatalogPersona,
  CatalogProject,
  CoachGrade,
  PracticeChatStartResponse,
  PracticeChatTurnResponse,
  TraineeCatalog,
} from "@/lib/trainee";
import { CoachFeedback } from "./CoachFeedback";

type Msg = {
  id: number;
  who: "customer" | "sale";
  text: string;
  /** Lượt này viết sau khi mở gợi ý từ mức 2 trở lên. */
  helped?: 2 | 3;
  coach_grade?: CoachGrade;
};

const NEUTRAL_HELP = [
  {
    level: 1 as HelpLevel,
    title: "Nhắc hướng",
    body: "Lắng nghe kỹ nhu cầu của khách hàng trước khi cung cấp thông tin. Tập trung làm rõ các băn khoăn chính thay vì liệt kê dồn dập các điểm mạnh dự án.",
    cost: "Gợi ý cách trao đổi; phiên hiện chưa chấm điểm.",
    free: true,
  },
  {
    level: 2 as HelpLevel,
    title: "Khung câu trả lời",
    body: "1. Thừa nhận và đồng cảm với mối bận tâm của khách. 2. Đưa ra dữ kiện chính xác theo tài liệu dự án để giải tỏa thắc mắc. 3. Đặt câu hỏi mở để kiểm tra mức độ hài lòng của khách.",
    cost: "Mức gợi ý được lưu cùng lượt nói.",
    free: false,
  },
  {
    level: 3 as HelpLevel,
    title: "Gợi ý diễn đạt",
    body: "Dạ em rất hiểu băn khoăn của anh/chị về điểm này. Căn cứ theo tài liệu và chính sách hiện hành của dự án, thông tin cụ thể là [dữ kiện chính xác]. Anh/chị thấy phương án này có phù hợp với kế hoạch của mình không ạ?",
    cost: "Mức gợi ý được lưu cùng lượt nói.",
    free: false,
  },
];

const NEUTRAL_GOALS = [
  "Bám sát thông tin dự án, tư vấn đúng sự thật theo tài liệu và chính sách đã ban hành.",
  "Giải đáp thắc mắc và phản biện tự nhiên trước các câu hỏi phản bác của khách hàng.",
  "Khơi gợi nhu cầu, duy trì thái độ tư vấn chuyên nghiệp và tích cực suốt cuộc trao đổi.",
];

const COMMON_EMOJIS = [
  "😊","😄","😂","🤣","😅","😍","🥰","😘","😎","🤔",
  "👍","👏","🙏","🤝","💪","✌️","👌","🎉","🎊","🔥",
  "❤️","💙","💯","✅","⭐","💡","📌","🚀","💬","🗣️",
];

function EmojiPicker({ onInsert, disabled }: { onInsert: (emoji: string) => void; disabled: boolean }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [open]);

  return (
    <div ref={ref} className="relative shrink-0">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={disabled}
        aria-label="Chọn emoji"
        className="flex h-[42px] w-[42px] items-center justify-center rounded-full border border-line bg-paper text-[18px] transition-colors hover:border-blue-edge hover:bg-mist disabled:opacity-40"
      >
        😊
      </button>
      {open && (
        <div className="absolute bottom-full left-0 z-50 mb-2 w-[220px] rounded-xl border border-line bg-paper p-2 shadow-lg">
          <div className="grid grid-cols-6 gap-1">
            {COMMON_EMOJIS.map((emoji) => (
              <button
                key={emoji}
                type="button"
                onClick={() => { onInsert(emoji); setOpen(false); }}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[18px] transition-colors hover:bg-mist"
              >
                {emoji}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

const ATTACHMENT_OPTS = [
  { label: "Gửi ảnh", icon: (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <circle cx="8.5" cy="8.5" r="1.5" />
      <path d="M21 15l-5-5L5 21" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )},
  { label: "Gửi video", icon: (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <rect x="2" y="5" width="15" height="14" rx="2" />
      <path d="M17 9l5-3v12l-5-3V9z" />
    </svg>
  )},
  { label: "Gửi file", icon: (
    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
      <path d="M14 2v6h6" strokeLinecap="round" />
    </svg>
  )},
];

function AttachmentPicker({ disabled }: { disabled: boolean }) {
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [open]);

  function handleOpt() {
    setOpen(false);
    setToast(true);
    setTimeout(() => setToast(false), 2500);
  }

  return (
    <div ref={ref} className="relative shrink-0">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        disabled={disabled}
        aria-label="Đính kèm"
        className="flex h-[42px] w-[42px] items-center justify-center rounded-full border border-line bg-paper text-ink2 transition-colors hover:border-blue-edge hover:bg-mist hover:text-ink disabled:opacity-40"
      >
        <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
          <path d="M12 5v14M5 12h14" strokeLinecap="round" />
        </svg>
      </button>
      {open && (
        <div className="absolute bottom-full right-0 z-50 mb-2 w-[180px] overflow-hidden rounded-xl border border-line bg-paper shadow-lg">
          {ATTACHMENT_OPTS.map((opt) => (
            <button
              key={opt.label}
              type="button"
              onClick={handleOpt}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-[14px] text-ink transition-colors hover:bg-mist"
            >
              <span className="shrink-0 text-ink2">{opt.icon}</span>
              {opt.label}
            </button>
          ))}
        </div>
      )}
      {toast && (
        <div className="absolute bottom-full right-0 z-50 mb-2 whitespace-nowrap rounded-lg border border-line bg-paper px-3 py-2 text-[13px] text-muted shadow-md">
          Tính năng đang phát triển
        </div>
      )}
    </div>
  );
}

function mmss(sec: number) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function getTodayDateString(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export default function PracticeRoom({
  catalog,
  loadError,
  initialProjectId,
  initialPersonaId,
  initialTraining = "",
  initialPracticeMode = "guided",
  userName,
}: {
  catalog: TraineeCatalog | null;
  loadError?: string;
  initialProjectId?: string | null;
  initialPersonaId?: string | null;
  initialTraining?: string;
  initialPracticeMode?: PracticeMode;
  userName?: string;
}) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const currentMode = searchParams.get("mode") ?? "setup";
  const showSetup = currentMode === "setup";

  // Danh sách dự án & chân dung khách hàng
  const allPersonas = useMemo(() => catalog?.personas ?? [], [catalog]);

  const projects = catalog?.projects ?? [];
  const [training, setTraining] = useState(initialTraining);

  // Khởi tạo lựa chọn
  const [selectedProjectId, setSelectedProjectId] = useState<string>(() => {
    if (initialProjectId && projects.some((p) => p.id === initialProjectId)) {
      return initialProjectId;
    }
    if (initialPersonaId) {
      const matched = allPersonas.find((p) => p.id === initialPersonaId);
      if (matched?.project_id && projects.some((p) => p.id === matched.project_id)) return matched.project_id;
    }
    return projects[0]?.id ?? "";
  });

  const availablePersonas = useMemo(() => {
    if (!selectedProjectId) return allPersonas;
    return allPersonas.filter(
      (p) => !p.project_id || p.project_id === selectedProjectId
    );
  }, [allPersonas, selectedProjectId]);

  const [selectedPersonaId, setSelectedPersonaId] = useState<string>(() => {
    if (initialPersonaId && availablePersonas.some((p) => p.id === initialPersonaId)) {
      return initialPersonaId;
    }
    return availablePersonas[0]?.id ?? "";
  });

  const [mode, setMode] = useState<PracticeMode>(initialPracticeMode);
  const [showModeModal, setShowModeModal] = useState(false);
  const [modalStep, setModalStep] = useState<"choose">("choose");
  const [sessionDate, setSessionDate] = useState<string>(getTodayDateString());

  // Trạng thái phiên
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [draft, setDraft] = useState("");
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [thinking, setThinking] = useState(false);
  const [turnError, setTurnError] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [ended, setEnded] = useState(false);
  const [ending, setEnding] = useState(false);

  // Gợi ý
  const [helpOpen, setHelpOpen] = useState(false);
  const [helpLevel, setHelpLevel] = useState<number>(0);

  const endRef = useRef<HTMLDivElement>(null);
  const timerRef = useRef<number | null>(null);
  const nextMsgId = useRef(1);
  const nextTurnNo = useRef(2);
  const busyRef = useRef(false);

  // Cập nhật persona khi đổi dự án
  function handleProjectChange(newProjectId: string) {
    setSelectedProjectId(newProjectId);
    setTraining("");
    const matching = allPersonas.filter(
      (p) => !p.project_id || p.project_id === newProjectId
    );
    if (!matching.some((p) => p.id === selectedPersonaId)) {
      setSelectedPersonaId(matching[0]?.id ?? "");
    }
  }

  // Đồng hồ phiên
  useEffect(() => {
    if (sessionId === null || ended) {
      if (timerRef.current) window.clearInterval(timerRef.current);
      return;
    }
    timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
    };
  }, [sessionId, ended]);

  // Tự động cuộn xuống tin nhắn mới nhất
  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [msgs, thinking]);

  const activePersona: CatalogPersona | undefined = useMemo(() => {
    return allPersonas.find((p) => p.id === selectedPersonaId);
  }, [allPersonas, selectedPersonaId]);

  const activeProject: CatalogProject | { id: string; name: string } | undefined = useMemo(() => {
    return projects.find((p) => p.id === selectedProjectId);
  }, [projects, selectedProjectId]);

  const locked = sessionId !== null;
  const helpedTurns = msgs.filter((m) => m.helped).length;
  const saleTurns = msgs.filter((m) => m.who === "sale").length;

  // Bắt đầu phiên — sau khi khởi tạo thành công, chuyển sang tab Nhắn tin
  async function startSession() {
    if (!selectedProjectId || !availablePersonas.some((p) => p.id === selectedPersonaId) || busyRef.current || locked) return;
    busyRef.current = true;
    setStarting(true);
    setStartError(null);

    try {
      const res = await fetch("/api/practice-chat/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          project_id: selectedProjectId,
          ...practiceTarget(catalog, selectedProjectId, training),
          persona_id: selectedPersonaId,
          mode,
          session_date: sessionDate,
        }),
      });

      const data = await res.json().catch(() => null);
      if (!res.ok) {
        reportQuotaError(res.status, data?.error);
        throw new Error(data?.error || `Khởi tạo phiên thất bại (mã ${res.status}).`);
      }

      const startResp = data as PracticeChatStartResponse;
      setSessionId(startResp.session_id);
      nextTurnNo.current = startResp.next_turn_no ?? (startResp.customer ? startResp.customer.turn_no + 1 : 1);
      nextMsgId.current = 1;
      setMsgs(startResp.customer ? [{ id: 0, who: "customer", text: startResp.customer.text }] : []);
      setEnded(startResp.done);

      // Chuyển sang tab Nhắn tin
      const nav = new URLSearchParams({ mode: "chat" });
      if (selectedProjectId) nav.set("project", selectedProjectId);
      if (selectedPersonaId) nav.set("persona", selectedPersonaId);
      if (training.startsWith("assignment:")) nav.set("assignment", training.slice(11));
      if (training.startsWith("scenario:")) nav.set("scenario", training.slice(9));
      router.push(`/trainee/phong-luyen?${nav}`);
    } catch (err) {
      setStartError(
        err instanceof Error ? err.message : "Không thể khởi tạo phiên luyện. Vui lòng thử lại."
      );
    } finally {
      setStarting(false);
      busyRef.current = false;
    }
  }

  // Gửi phát ngôn của sale, nhận ngay lời khách (đối chiếu tài liệu chạy sau khi kết thúc phiên)
  async function send() {
    const text = draft.trim();
    if (!text || sessionId === null || busyRef.current || ended) return;
    busyRef.current = true;
    let sessionDone = false;

    const saleId = nextMsgId.current++;
    const currentHelp = helpLevel >= 2 ? ((helpLevel === 3 ? 3 : 2) as 2 | 3) : undefined;

    setMsgs((m) => [
      ...m,
      { id: saleId, who: "sale", text, helped: currentHelp },
    ]);
    setDraft("");
    setHelpOpen(false);
    setHelpLevel(0);
    setThinking(true);
    setTurnError(null);

    try {
      const res = await fetch(`/api/practice-chat/${sessionId}/turn`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sale_text: text,
          expected_turn_no: nextTurnNo.current,
          hint_level: currentHelp ? Number(currentHelp) : 0,
        }),
      });

      const data = await res.json().catch(() => null);
      if (!res.ok) {
        reportQuotaError(res.status, data?.error);
        throw new Error(data?.error || `Gửi tin nhắn thất bại (mã ${res.status}).`);
      }

      const turnResp = data as PracticeChatTurnResponse;
      nextTurnNo.current = turnResp.customer.turn_no + 1;

      setMsgs((messages) => [
        ...messages,
        {
          id: nextMsgId.current++,
          who: "customer",
          text: turnResp.customer.text,
          coach_grade: turnResp.coach_grade,
        },
      ]);

      if (turnResp.done) { setEnded(true); sessionDone = true; }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Chưa thể gửi tin nhắn lúc này.";
      setTurnError(msg);
      setMsgs((messages) => messages.filter((m) => m.id !== saleId));
      setDraft(text);
      setHelpLevel(currentHelp ?? 0);
    } finally {
      setThinking(false);
      busyRef.current = false;
      // Khách chủ động kết thúc: tự động kết phiên và chuyển sang báo cáo
      if (sessionDone) void handleEnd();
    }
  }

  // Kết thúc phiên
  async function handleEnd(createNew = false) {
    if (sessionId === null || busyRef.current) return;
    busyRef.current = true;
    setEnding(true);
    setTurnError(null);

    try {
      const res = await fetch(`/api/practice-chat/${sessionId}/end`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        reportQuotaError(res.status, data?.error);
        throw new Error(data?.error || "Chưa lưu được kết thúc phiên. Vui lòng thử lại.");
      }
      const result = await res.json().catch(() => null);
      setEnded(true);
      if (result?.scoring_status === "error") {
        setTurnError("Phiên đã lưu nhưng chấm điểm chưa thành công. Bấm kết thúc lần nữa để thử chấm lại, hoặc mở báo cáo phiên.");
        return;
      }
      if (createNew) resetSession();
      else router.push(`/trainee/bao-cao?session=${sessionId}`);
    } catch (err) {
      setTurnError(err instanceof Error ? err.message : "Chưa lưu được kết thúc phiên.");
    } finally {
      setEnding(false);
      busyRef.current = false;
    }
  }

  // Bắt đầu lại / tạo phiên mới — quay về Thiết lập
  function resetSession() {
    setSessionId(null);
    setMsgs([]);
    setDraft("");
    setSeconds(0);
    setEnded(false);
    setStartError(null);
    setTurnError(null);
    setThinking(false);
    setHelpOpen(false);
    setHelpLevel(0);
    router.push("/trainee/phong-luyen?mode=setup");
  }

  const canConfirm = !!selectedProjectId && availablePersonas.some((p) => p.id === selectedPersonaId) && !!sessionDate;
  const isLoading = starting;

  return (
    <>
      <div>
        {/* Thanh loading phía trên — hiển thị khi đang khởi tạo hoặc chuyển trang */}
        {isLoading && (
          <div className="fixed inset-x-0 top-0 z-[100] h-[3px] overflow-hidden bg-blue/20">
            <div className="h-full w-full bg-blue animate-loading-bar" />
          </div>
        )}

      <header className="px-5 py-5 sm:px-8">
        <div className="mx-auto w-full max-w-[1600px]">
          <h1 className="font-display text-[clamp(22px,2.5vw,26px)] font-bold text-ink">
            {showSetup ? `Chào ${userName ? userName : "bạn"}!` : "Phòng nhắn tin"}
          </h1>
          <p className="mt-0.5 text-[14px] text-muted">
            {showSetup ? "Thiết lập phiên luyện để bắt đầu." : "Luyện hội thoại tương tác cùng khách hàng AI."}
          </p>
        </div>
      </header>
    <div className="mx-auto w-full max-w-[1600px] px-5 py-6 sm:px-7">
      {loadError && (
        <div className="card mb-4 border-flag-edge bg-paper p-4 text-[14px] text-flag">
          {loadError}
        </div>
      )}

      {/* TAB: THIẾT LẬP */}
      {showSetup && (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_350px] lg:items-start">
          {/* Cột trái: Dự án + Kịch bản + Khách hàng */}
          <div className="flex flex-col gap-4">
            <section className="card overflow-hidden" data-tour="practice-project">
              <div className="p-5">
                <label htmlFor="select-project" className="mb-1.5 block text-[13px] font-semibold uppercase tracking-wide text-muted">
                  Dự án
                </label>
                {projects.length > 0 ? (
                  <select
                    id="select-project"
                    disabled={starting}
                    value={selectedProjectId}
                    onChange={(e) => handleProjectChange(e.target.value)}
                    className="w-full rounded-lg border border-line bg-paper px-3 py-2.5 text-[14px] text-ink focus:border-blue focus:outline-none"
                  >
                    {projects.map((proj) => (
                      <option key={proj.id} value={proj.id}>{proj.name}</option>
                    ))}
                  </select>
                ) : (
                  <p className="rounded-lg border border-dashed border-line bg-mist px-3 py-2.5 text-[14px] text-muted">
                    Chưa có dự án nào mở cho luyện tập.
                  </p>
                )}
              </div>
            </section>

            <section className="card overflow-hidden p-5" data-tour="practice-training">
              <TrainingChoice catalog={catalog} projectId={selectedProjectId} value={training} onChange={setTraining} disabled={starting} />
            </section>

            <section className="card overflow-hidden p-5" data-tour="practice-persona">
              <PersonaPicker personas={availablePersonas} value={selectedPersonaId}
                onChange={setSelectedPersonaId} disabled={starting} />
            </section>
          </div>

          {/* Cột phải: Chế độ luyện tập + Nút bắt đầu */}
          <div className="flex flex-col gap-3.5">
            <section className="card overflow-hidden p-4" data-tour="practice-mode">
              <p className="mb-2.5 text-[12px] font-semibold uppercase tracking-wide text-muted">
                Chế độ luyện tập
              </p>
              <div className="flex flex-col gap-2">
                {(["guided", "solo"] as PracticeMode[]).map((mKey) => {
                  const m = MODE_META[mKey];
                  const on = mode === mKey;
                  return (
                    <label
                      key={mKey}
                      className={`flex cursor-pointer items-center gap-2.5 rounded-xl border px-3 py-2.5 transition-all ${
                        on
                          ? "border-blue bg-blue-soft shadow-sm"
                          : "border-line bg-paper hover:border-blue/50 hover:bg-blue-soft/30"
                      }`}
                    >
                      <input
                        type="radio"
                        name="practice-mode"
                        disabled={starting}
                        checked={on}
                        onChange={() => setMode(mKey)}
                        className="h-3.5 w-3.5 shrink-0 accent-blue"
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block text-[13.5px] font-semibold text-ink leading-snug">{m.label}</span>
                        <span className="block text-[12px] text-muted leading-tight">
                          {mKey === "guided" ? "Có gợi ý khi bạn cần" : "Tự trả lời, không gợi ý"}
                        </span>
                      </span>
                    </label>
                  );
                })}
              </div>
            </section>

            {startError && (
              <div className="rounded-xl border border-flag-edge bg-paper px-3.5 py-2.5 text-[13.5px] text-flag">
                {startError}
              </div>
            )}

            <button
              type="button"
              data-tour="practice-start"
              onClick={() => { setModalStep("choose"); setShowModeModal(true); }}
              disabled={!canConfirm || isLoading}
              className={`w-full rounded-xl px-5 py-3 text-[14.5px] font-bold text-white transition-all ${
                isLoading
                  ? "cursor-not-allowed bg-ink2/60"
                  : "bg-blue hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50"
              } flex items-center justify-center gap-2`}
            >
              <span>Bắt đầu luyện tập</span>
              <span className="sr-only">Thiết lập</span>
            </button>
          </div>
        </div>
      )}

      {/* ── Modal chọn hình thức luyện tập ── */}
      {showModeModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 backdrop-blur-sm"
          onClick={(e) => { if (e.target === e.currentTarget) setShowModeModal(false); }}
        >
          <div className="w-full max-w-md rounded-2xl border border-line bg-paper p-6 shadow-xl">
            <>
                <h2 className="mb-1 font-display text-[18px] font-bold text-ink">Chọn hình thức luyện tập</h2>
                <p className="mb-5 text-[13.5px] text-muted">Bạn muốn luyện bằng giọng nói hay nhắn tin?</p>

                <div className="grid grid-cols-2 gap-3">
                  {/* Gọi thoại */}
                  <button
                    type="button"
                    onClick={() => {
                      setShowModeModal(false);
                      const nav = new URLSearchParams({ mode: "voice", practice_mode: mode });
                      if (selectedProjectId) nav.set("project", selectedProjectId);
                      if (selectedPersonaId) nav.set("persona", selectedPersonaId);
                      if (training.startsWith("assignment:")) nav.set("assignment", training.slice(11));
                      if (training.startsWith("scenario:")) nav.set("scenario", training.slice(9));
                      router.push(`/trainee/phong-luyen?${nav}`);
                    }}
                    className="group flex flex-col items-center gap-3 rounded-2xl border border-line bg-paper px-4 py-5 text-center transition-all hover:border-blue hover:bg-blue-soft/50 hover:shadow-sm"
                  >
                    <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-mist text-ink transition-colors group-hover:bg-blue group-hover:text-white">
                      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="M7.5 3.5h-2A2.5 2.5 0 0 0 3 6c0 8.3 6.7 15 15 15a2.5 2.5 0 0 0 2.5-2.5v-2l-4.5-1.8-2 2.4a15.6 15.6 0 0 1-5.6-5.6l2.4-2z" />
                      </svg>
                    </span>
                    <div>
                      <span className="block text-[14.5px] font-bold text-ink transition-colors group-hover:text-blue">Gọi thoại</span>
                      <span className="block text-[12.5px] text-muted">Nói chuyện với khách AI</span>
                    </div>
                  </button>

                  {/* Nhắn tin */}
                  <button
                    type="button"
                    onClick={() => {
                      setShowModeModal(false);
                      const nav = new URLSearchParams({ mode: "chat", practice_mode: mode });
                      if (selectedProjectId) nav.set("project", selectedProjectId);
                      if (selectedPersonaId) nav.set("persona", selectedPersonaId);
                      if (training.startsWith("assignment:")) nav.set("assignment", training.slice(11));
                      if (training.startsWith("scenario:")) nav.set("scenario", training.slice(9));
                      router.push(`/trainee/phong-luyen?${nav}`);
                    }}
                    className="group flex flex-col items-center gap-3 rounded-2xl border border-line bg-paper px-4 py-5 text-center transition-all hover:border-blue hover:bg-blue-soft/50 hover:shadow-sm"
                  >
                    <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-mist text-ink transition-colors group-hover:bg-blue group-hover:text-white">
                      <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
                      </svg>
                    </span>
                    <div>
                      <span className="block text-[14.5px] font-bold text-ink transition-colors group-hover:text-blue">Nhắn tin</span>
                      <span className="block text-[12.5px] text-muted">Chat với khách AI</span>
                    </div>
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setShowModeModal(false)}
                  className="mt-4 w-full rounded-xl border border-line px-4 py-2.5 text-[14px] font-semibold text-ink2 transition-colors hover:border-ink2"
                >
                  Hủy
                </button>
            </>
          </div>
        </div>
      )}

      {/* TAB: NHẮN TIN */}
      {!showSetup && (
        <>
          {/* Thanh trạng thái phiên */}
          <div className="card mb-4 flex flex-wrap items-center gap-x-5 gap-y-3 px-4.5 py-3.5">
            <span className="flex items-center gap-2">
              <span
                aria-hidden="true"
                className={`h-2 w-2 rounded-full ${
                  !locked ? "bg-muted" : ended ? "bg-muted" : "animate-pulse bg-flag"
                }`}
              />
              <span
                className={`font-mono text-[14px] tracking-[0.08em] uppercase ${
                  !locked ? "text-muted" : ended ? "text-muted" : "font-semibold text-flag"
                }`}
              >
                {!locked ? "Chưa bắt đầu" : ended ? "Đã kết thúc" : "Đang ghi phiên"}
              </span>
            </span>

            <span className="flex flex-wrap items-center gap-2">
              <Badge tone="blue">{activeProject?.name ?? "Dự án"} · RAG</Badge>
              {activePersona && (
                <>
                  <Badge>{activePersona.name}</Badge>
                  <Badge tone={DIFFICULTY[activePersona.difficulty].tone}>
                    {DIFFICULTY[activePersona.difficulty].label}
                  </Badge>
                </>
              )}
              <Badge tone={mode === "guided" ? "blue" : "good"}>{MODE_META[mode].label}</Badge>
              <Badge tone="muted">Ngày: {sessionDate}</Badge>
              {helpedTurns > 0 && <Badge tone="warn">Đã dùng gợi ý {helpedTurns} lượt</Badge>}
            </span>

            <span className="ml-auto flex items-center gap-4">
              <span className="text-right">
                <span className="block font-mono text-[11.5px] tracking-[0.1em] uppercase text-muted">Thời lượng</span>
                <span className="block font-mono text-[14px] font-semibold tabular-nums text-ink">{mmss(seconds)}</span>
              </span>
              <span className="text-right">
                <span className="block font-mono text-[11.5px] tracking-[0.1em] uppercase text-muted">Lượt của bạn</span>
                <span className="block font-mono text-[14px] font-semibold tabular-nums text-ink">{saleTurns}</span>
              </span>
              <button
                type="button"
                onClick={() => (locked ? handleEnd(true) : resetSession())}
                disabled={thinking || ending || starting}
                className="rounded-lg border border-line bg-paper px-3 py-2 text-[14px] font-semibold text-ink2 transition-colors hover:border-blue-edge hover:text-blue disabled:opacity-50"
              >
                Tạo phiên mới
              </button>
              {!locked ? (
                <button
                  type="button"
                  onClick={() => void startSession()}
                  disabled={isLoading}
                  className="rounded-lg bg-blue px-3.5 py-2 text-[14px] font-semibold text-white transition-colors hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isLoading ? (
                    <span className="flex items-center gap-1.5">
                      <svg className="h-3.5 w-3.5 animate-spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
                        <circle cx="12" cy="12" r="9" strokeOpacity=".25" />
                        <path d="M12 3a9 9 0 019 9" strokeLinecap="round" />
                      </svg>
                      Đang mở…
                    </span>
                  ) : (
                    "Bắt đầu phiên"
                  )}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => handleEnd()}
                  disabled={ending || thinking || ended}
                  className="rounded-lg bg-flag px-3.5 py-2 text-[14px] font-semibold text-white transition-colors hover:bg-flag/90 disabled:opacity-50"
                >
                  {ending ? "Đang lưu…" : ended ? "Đã kết thúc" : "Kết thúc phiên"}
                </button>
              )}
            </span>
          </div>

          {startError && (
            <div className="card mb-4 border-flag-edge bg-paper p-3.5 text-[13.5px] text-flag">
              {startError}
            </div>
          )}

          {/* Khung hội thoại & cột hướng dẫn */}
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_280px] lg:items-start">
            {/* Goals panel — bên phải */}
            <div className="flex flex-col gap-4 lg:order-last">
              <div className="card overflow-hidden">
                <div className="flex items-center gap-2 border-b border-line-soft px-4 py-3">
                  <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-blue" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                    <circle cx="12" cy="12" r="10" />
                    <circle cx="12" cy="12" r="6" />
                    <circle cx="12" cy="12" r="2" />
                  </svg>
                  <span className="text-[13px] font-semibold text-ink">Mục tiêu phiên</span>
                </div>
                <ol className="flex flex-col gap-0 p-4">
                  {(NEUTRAL_GOALS).map((goal, idx) => (
                    <li key={idx} className={`flex gap-3 ${idx < NEUTRAL_GOALS.length - 1 ? "pb-3 mb-3 border-b border-line-soft" : ""}`}>
                      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-soft text-[11px] font-bold text-blue">
                        {idx + 1}
                      </span>
                      <span className="text-[13px] leading-[1.55] text-ink">{goal}</span>
                    </li>
                  ))}
                </ol>
              </div>
            </div>

            {/* Khung chat */}
            <section className="card flex flex-col overflow-hidden">
              {/* Chat header — avatar khách + trạng thái */}
              <div className="flex items-center gap-3 border-b border-line-soft px-4 py-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-soft text-[13px] font-bold text-blue">
                  KH
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[14px] font-semibold text-ink">
                    {activePersona?.name ?? "Khách hàng AI"}
                  </p>
                  <p className="flex items-center gap-1.5 text-[12px] text-muted">
                    <span className={`h-1.5 w-1.5 rounded-full ${ended ? "bg-muted" : "bg-ok"}`} aria-hidden="true" />
                    {ended ? "Ngoại tuyến" : "Đang hoạt động"}
                  </p>
                </div>
              </div>
              <div
                className="flex max-h-[26rem] flex-col gap-4 overflow-y-auto p-4.5 lg:max-h-[32rem]"
                aria-live="polite"
                aria-label="Nội dung hội thoại"
              >
                {msgs.length === 0 && !locked && (
                  <div className="py-12 text-center text-[14px] text-muted">
                    Bấm{" "}
                    <b className="font-semibold text-ink">Bắt đầu phiên</b> ở thanh phía trên để bắt đầu trò chuyện cùng khách hàng.
                  </div>
                )}

                {msgs.map((m) => (
                  <div
                    key={m.id}
                    className={`flex gap-2.5 ${m.who === "sale" ? "flex-row-reverse" : ""}`}
                  >
                    <span
                      aria-hidden="true"
                      className={`grid h-7 w-7 shrink-0 place-items-center rounded-full border font-mono text-[11.5px] font-bold ${
                        m.who === "sale"
                          ? "border-blue bg-blue text-white"
                          : "border-line bg-mist2 text-ink2"
                      }`}
                    >
                      {m.who === "sale" ? "Tôi" : "KH"}
                    </span>
                    <div className="max-w-[80%]">
                      <p
                        className={`rounded-xl px-3.5 py-2.5 text-[14px] leading-[1.6] ${
                          m.who === "sale"
                            ? "rounded-tr-sm bg-blue-soft text-ink"
                            : "rounded-tl-sm border border-line bg-mist text-ink"
                        }`}
                      >
                        {m.text}
                        {m.helped && (
                          <span className="mt-1.5 block border-t border-blue-edge pt-1.5 font-mono text-[14px] text-muted">
                            ◈ Lượt này viết sau khi mở gợi ý mức {m.helped}
                          </span>
                        )}
                      </p>
                      {m.who === "customer" && <CoachFeedback grade={m.coach_grade} />}
                    </div>
                  </div>
                ))}

                {thinking && (
                  <div className="flex gap-2.5">
                    <span
                      aria-hidden="true"
                      className="grid h-7 w-7 shrink-0 place-items-center rounded-full border border-line bg-mist2 font-mono text-[11.5px] font-bold text-ink2"
                    >
                      KH
                    </span>
                    <span className="rounded-xl rounded-tl-sm border border-line bg-mist px-3.5 py-3">
                      <span className="flex gap-1" aria-label="Khách đang phản hồi">
                        {[0, 1, 2].map((d) => (
                          <span
                            key={d}
                            className="h-1.5 w-1.5 animate-pulse rounded-full bg-muted"
                            style={{ animationDelay: `${d * 0.15}s` }}
                          />
                        ))}
                      </span>
                    </span>
                  </div>
                )}

                {ended && !thinking && (
                  <p className="rounded-lg border border-dashed border-line bg-mist px-4 py-3 text-center text-[14px] text-muted">
                    Phiên luyện thoại đã hoàn thành. Bấm{" "}
                    <b className="font-semibold text-ink">Kết thúc phiên</b> để xem báo cáo chi tiết.
                  </p>
                )}

                <div ref={endRef} />
              </div>

              {/* Gợi ý trong chế độ guided */}
              {mode === "guided" && helpOpen && (
                <div className="border-t border-line-soft bg-blue-soft px-3.5 py-3">
                  <p className="mb-2 flex items-center gap-2">
                    <span className="font-mono text-[11.5px] font-bold tracking-[0.12em] uppercase text-blue">
                      Gợi ý phản xạ cho lượt này
                    </span>
                    <button
                      type="button"
                      onClick={() => setHelpOpen(false)}
                      className="ml-auto font-mono text-[14px] text-muted hover:text-ink"
                    >
                      Đóng
                    </button>
                  </p>

                  <ol className="flex list-none flex-col gap-2">
                    {NEUTRAL_HELP.map((meta) => {
                      const lv = meta.level;
                      if (lv > helpLevel) {
                        return (
                          <li key={lv}>
                            <button
                              type="button"
                              onClick={() => setHelpLevel(lv)}
                              className="flex w-full flex-wrap items-center gap-x-2 gap-y-0.5 rounded-lg border border-dashed border-blue-edge bg-paper px-3 py-2 text-left transition-colors hover:border-blue"
                            >
                              <span className="text-[14px] font-semibold text-ink">
                                Mức {lv} · {meta.title}
                              </span>
                              <span className={`w-full font-mono text-[14px] ${meta.free ? "text-ok" : "text-flag"}`}>
                                {meta.cost}
                              </span>
                            </button>
                          </li>
                        );
                      }

                      return (
                        <li key={lv} className="rounded-lg border border-line bg-paper px-3 py-2.5">
                          <p className="mb-1 flex flex-wrap items-center gap-2">
                            <span className="font-mono text-[11.5px] font-bold tracking-[0.1em] uppercase text-blue">
                              Mức {lv} · {meta.title}
                            </span>
                            <span className={`font-mono text-[14px] ${meta.free ? "text-ok" : "text-flag"}`}>
                              {meta.cost}
                            </span>
                          </p>
                          <p className="text-[14px] leading-[1.6] text-ink">{meta.body}</p>
                          {lv === 3 && (
                            <p className="mt-2 border-t border-line-soft pt-2 text-[14px] leading-[1.45] text-muted">
                              Đọc rồi{" "}
                              <b className="font-semibold text-ink">tự viết lại bằng lời của bạn</b>
                              . Tránh sao chép nguyên văn để rèn phản xạ thực tế.
                            </p>
                          )}
                        </li>
                      );
                    })}
                  </ol>
                </div>
              )}

              {/* Ô nhập tin nhắn */}
              <div className="border-t border-line-soft bg-mist p-3.5">
                {turnError && (
                  <p className="mb-2 text-[14px] text-flag">{turnError}</p>
                )}
                {/* Nút "Tôi đang bí" — phía trên input */}
                {mode === "guided" && locked && (
                  <div className="mb-2">
                    <button
                      type="button"
                      onClick={() => {
                        setHelpOpen(true);
                        setHelpLevel((l) => (l === 0 ? 1 : l));
                      }}
                      disabled={ended || thinking || ending}
                      aria-expanded={helpOpen}
                      className="rounded-lg border border-blue bg-paper px-3.5 py-1.5 text-[13px] font-semibold text-blue transition-colors hover:bg-blue-soft disabled:opacity-50"
                    >
                      Tôi đang bí
                    </button>
                  </div>
                )}
                <div className="flex items-end gap-2">
                  {/* Emoji picker */}
                  <EmojiPicker onInsert={(emoji) => setDraft((d) => d + emoji)} disabled={!locked || ended || thinking} />
                  <label htmlFor="say" className="sr-only">Câu trả lời của bạn</label>
                  <textarea
                    id="say"
                    rows={2}
                    maxLength={4000}
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        send();
                      }
                    }}
                    disabled={!locked || ended || thinking || ending}
                    placeholder={
                      !locked
                        ? "Bấm \"Bắt đầu phiên\" ở trên để bắt đầu trò chuyện…"
                        : "Trả lời khách… (Enter để gửi, Shift+Enter xuống dòng)"
                    }
                    className="min-w-0 flex-1 resize-none rounded-lg border border-line bg-paper px-3.5 py-2.5 text-[14px] text-ink placeholder:text-muted/70 focus:border-blue focus:outline-none disabled:opacity-60"
                  />
                  {/* Nút gửi — paper plane */}
                  <button
                    type="button"
                    onClick={send}
                    disabled={!draft.trim() || !locked || thinking || ended || ending}
                    aria-label="Gửi tin nhắn"
                    className="shrink-0 flex h-[42px] w-[42px] items-center justify-center rounded-full bg-blue text-white transition-colors hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <svg viewBox="0 0 24 24" className="h-4 w-4 translate-x-[1px] -rotate-45" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M22 2L11 13" />
                      <path d="M22 2L15 22l-4-9-9-4 20-7z" />
                    </svg>
                  </button>
                  {/* Attachment button */}
                  <AttachmentPicker disabled={!locked || ended || thinking} />
                </div>
              </div>
            </section>

          </div>
        </>
      )}
      </div>
    </div>
    </>
  );
}
