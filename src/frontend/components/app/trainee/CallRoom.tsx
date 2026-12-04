"use client";

import { reportQuotaError } from "@/lib/quota";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeft, Loader2, Mic, MicOff, PhoneOff, Video } from "lucide-react";
import { Badge } from "../kit";
import { ConnectedStatGrid, StatCell } from "../ui";
import CustomerFace from "./CustomerFace";
import PreCallBriefing, { useBriefing, type BriefingStatus } from "./PreCallBriefing";
import { useDHLive } from "@/lib/use-dh-live";
import PersonaPicker from "./PersonaPicker";
import TrainingChoice from "./TrainingChoice";
import { practiceTarget } from "@/lib/practice-target";
import { BAND_COUNT, useMic } from "@/lib/use-mic";
import { DIFFICULTY } from "@/lib/admin";
import { savePracticeVision, speechChunks, transcribePracticeAudio, uploadTurnAudio, vietnameseVoice } from "@/lib/practice-voice";
import { createBrowserVision, type BrowserVision, type BrowserVisionData } from "@/lib/browser-vision";
import type { CoachGrade, TraineeCatalog, PracticeChatStartResponse, PracticeChatTurnResponse, PracticeCoachHint } from "@/lib/trainee";
import { CoachFeedback } from "./CoachFeedback";
import {
  DEAD_AIR_MS,
  READY_CHECKS,
  TALK_RATIO_CAP,
} from "@/lib/demo/call";

const TICK = 100;
/** Dưới mức này coi như bấm hụt, không tính thành một lượt nói. */
const MIN_TURN_MS = 400;

type Phase = "setup" | "live" | "ended";
type Mode = "customer" | "you" | "waiting" | "idle";

type Line =
  | { who: "customer"; at: number; text: string; cut?: boolean; coach_grade?: CoachGrade }
  | {
      who: "you";
      at: number;
      ms: number;
      text?: string;
      sttProvider?: string;
      sttStatus?: "transcribing" | "done" | "error";
      /** Lỗi khi lưu ghi âm lượt này vào kho (không chặn cuộc gọi). */
      audioError?: string;
    }
  | { who: "vision"; at: number; turn: number; meta: string; summary: string; status: string }
  | { who: "note"; at: number; text: string };

type Machine = {
  elapsed: number;
  mode: Mode;
  /** Số lượt khách đã được backend sinh. */
  idx: number;
  youStart: number;
  silence: number;
  youMs: number;
  custMs: number;
  maxSilence: number;
  deadAir: number;
  /** Số lần bạn cắt lời khách. */
  custCut: number;
  cutNow: boolean;
  done: boolean;
};

function fresh(): Machine {
  return {
    elapsed: 0,
    mode: "idle",
    idx: 0,
    youStart: 0,
    silence: 0,
    youMs: 0,
    custMs: 0,
    maxSilence: 0,
    deadAir: 0,
    custCut: 0,
    cutNow: false,
    done: false,
  };
}

function mmss(ms: number) {
  const total = Math.max(0, Math.floor(ms / 1000));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

function secLabel(ms: number) {
  return `${(ms / 1000).toFixed(1).replace(".", ",")}s`;
}

async function practiceRequest<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`/api/practice-chat/${path}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  reportQuotaError(response.status, data?.error);
  if (!response.ok || !data) throw new Error(data?.error ?? "Dịch vụ hội thoại chưa sẵn sàng. Hãy thử lại.");
  return data as T;
}

/* ============================================================
   Thanh sóng âm
   ============================================================ */

function Bars({
  variant,
  bands,
  color,
}: {
  /** css = tự nhấp nhô, mic = theo tín hiệu thật, flat = đứng yên */
  variant: "css" | "mic" | "flat";
  bands: number[];
  color: string;
}) {
  return (
    <div aria-hidden="true" className="flex h-11 items-center justify-center gap-[3px]">
      {Array.from({ length: BAND_COUNT }).map((_, i) => {
        if (variant === "mic") {
          const h = Math.max(8, Math.min(100, (bands[i] ?? 0) * 165));
          return (
            <span
              key={i}
              className={`w-[4px] rounded-full transition-[height] duration-75 ${color}`}
              style={{ height: `${h}%` }}
            />
          );
        }
        if (variant === "css") {
          return (
            <span
              key={i}
              className={`eq-bar h-full w-[4px] rounded-full ${color}`}
              style={{ animationDelay: `${((i * 37) % 11) * 0.07}s` }}
            />
          );
        }
        return <span key={i} className={`h-[8%] w-[4px] rounded-full opacity-40 ${color}`} />;
      })}
    </div>
  );
}

/* ============================================================
   Phòng gọi
   ============================================================ */


function localDate(now = new Date()) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export default function CallRoom({
  catalog,
  loadError,
  initialProjectId,
  initialPersonaId,
  initialTraining = "",
  initialPracticeMode = "guided",
  onLeave,
  userName,
}: {
  catalog: TraineeCatalog | null;
  loadError?: string;
  initialProjectId?: string | null;
  initialPersonaId?: string | null;
  initialTraining?: string;
  initialPracticeMode?: "guided" | "solo";
  onLeave?: () => void;
  userName?: string;
}) {
  const router = useRouter();
  const [phase, setPhase] = useState<Phase>("setup");
  const guided = initialPracticeMode === "guided";
  const [hint, setHint] = useState<PracticeCoachHint | null>(null);
  const hintUsedRef = useRef(0);
  const [customerEndReason, setCustomerEndReason] = useState<"abuse" | "dissatisfied" | null>(null);
  const face = useDHLive();
  const avatar = face.avatar;
  const projects = catalog?.projects ?? [];
  const [training, setTraining] = useState(initialTraining);
  const [sessionDate, setSessionDate] = useState<string>(localDate());
  const [scoreError, setScoreError] = useState("");
  const personas = catalog?.personas ?? [];
  const [projectId, setProjectId] = useState(initialProjectId ?? projects[0]?.id ?? "");
  const availablePersonas = personas.filter((p) => !p.project_id || p.project_id === projectId);
  const [personaId, setPersonaId] = useState(() => availablePersonas.find((p) => p.id === initialPersonaId)?.id ?? availablePersonas[0]?.id ?? "");
  const activePersona = availablePersonas.find((p) => p.id === personaId);
  const isFemale = /^(?:chị|cô|bà)(?:\s|$|[–-])/iu.test(activePersona?.traits?.xung_ho ?? "anh");
  const [pocketOpen, setPocketOpen] = useState(false);
  const briefingTarget = projectId && activePersona
    ? { ...practiceTarget(catalog, projectId, training), project_id: projectId, persona_id: activePersona.id, session_date: sessionDate }
    : null;
  /** Vẫn cần biết có tài liệu hỗ trợ không để quyết định hiện nút "Tờ phao" khi đang gọi,
      dù không còn hiển thị tài liệu đầy đủ trước cuộc gọi. */
  const { status: briefingStatus }: { status: BriefingStatus } = useBriefing(briefingTarget);
  const pocketShown = guided && pocketOpen && briefingStatus === "available";
  const [ready, setReady] = useState<string[]>([]);
  const [imageConsent, setImageConsent] = useState(false);
  const [audioConsent, setAudioConsent] = useState(false);
  const [consentGiven, setConsentGiven] = useState(false);
  const [enableCamera, setEnableCamera] = useState(false);
  const [cameraError, setCameraError] = useState("");
  const [camStream, setCamStream] = useState<MediaStream | null>(null);
  const camStreamRef = useRef<MediaStream | null>(null);
  const selfVideoRef = useRef<HTMLVideoElement | null>(null);
  const browserVisionRef = useRef<BrowserVision | null>(null);
  const visionTurnRef = useRef<ReturnType<BrowserVision["start"]> | null>(null);
  const turnCounterRef = useRef(1);
  const callGenRef = useRef(0);
  const visionAbortRef = useRef(new Set<AbortController>());
  const pendingVisionRef = useRef<Map<number, Promise<BrowserVisionData>>>(new Map());
  const [micTestStatus, setMicTestStatus] = useState<null | "testing" | "ok">(null);
  const micTestTimerRef = useRef<number | null>(null);
  const [pushToTalk, setPushToTalk] = useState(true);
  const [lines, setLines] = useState<Line[]>([]);
  const [snap, setSnap] = useState<Machine>(fresh);
  const [note, setNote] = useState("");
  const [noteOpen, setNoteOpen] = useState(false);
  const [transcriptOpen, setTranscriptOpen] = useState(true);
  const [exitOpen, setExitOpen] = useState(false);
  const [recordAgain, setRecordAgain] = useState(false);
  const [unspokenCustomer, setUnspokenCustomer] = useState<string | null>(null);
  const expressionByTextRef = useRef<Map<string, string>>(new Map());
  const finalUnspokenRef = useRef<string | null>(null);
  const ttsProviderRef = useRef<string | null>(null);
  const [sttStatus, setSttStatus] = useState<{
    state: string; label: string; message?: string; missing?: string[]; provider?: string; provider_label?: string;
    health?: { vision?: { enabled?: boolean; device?: string; error?: string } };
  } | null>(null);
  const [startingVoice, setStartingVoice] = useState(false);
  const voiceStartRef = useRef(false);
  const voiceStatusGenerationRef = useRef(0);
  const voiceLaunching = startingVoice || ["dang_chuan_bi", "dang_xep_hang", "dang_khoi_dong"].includes(sttStatus?.state ?? "");
  const sttReady = sttStatus?.state === "san_sang";
  const sttName = sttStatus?.provider_label ?? "dịch vụ nhận diện giọng nói";
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [working, setWorking] = useState(false);
  const [ending, setEnding] = useState(false);
  const [error, setError] = useState("");
  const mic = useMic();
  const micStop = mic.stop;
  const mRef = useRef<Machine>(fresh());
  const femaleRef = useRef(isFemale);
  const mutedRef = useRef(false);
  const endRef = useRef<HTMLDivElement>(null);
  const mediaRecorderRef = useRef<{ recorder: MediaRecorder; chunks: Blob[] } | null>(null);
  const currentAudioRef = useRef<HTMLAudioElement | null>(null);
  const audioElementRef = useRef<HTMLAudioElement | null>(null);
  const ttsCacheRef = useRef<Map<string, string>>(new Map());
  const stopSpeakRef = useRef<(() => void) | null>(null);
  const speakGenerationRef = useRef(0);
  const ttsAbortRef = useRef<AbortController | null>(null);
  const sttAbortRef = useRef<AbortController | null>(null);
  const aliveRef = useRef(true);
  const busyRef = useRef(false);
  const hangUpRef = useRef<() => Promise<void>>(() => Promise.resolve());
  const endingRef = useRef(false);
  const sessionRef = useRef<number | null>(null);
  const nextTurnRef = useRef(2);
  const pendingRef = useRef<{ blob: Blob; at: number; text?: string; hintLevel: number } | null>(null);
  const [browserVoices, setBrowserVoices] = useState<SpeechSynthesisVoice[]>([]);

  useEffect(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const synth = window.speechSynthesis;
    const update = () => {
      const list = synth.getVoices?.();
      if (list && list.length > 0) setBrowserVoices(list);
    };
    update();
    synth.addEventListener?.("voiceschanged", update);
    return () => {
      synth.removeEventListener?.("voiceschanged", update);
    };
  }, []);

  const discardVision = useCallback(() => {
    visionTurnRef.current?.cancel();
    visionTurnRef.current = null;
    pendingVisionRef.current.clear();
  }, []);

  useEffect(() => {
    try { setEnableCamera(window.localStorage.getItem("dealmind.call.camera") === "1"); } catch {}
    try {
      if (window.localStorage.getItem("dealmind.call.consent") === "1") {
        setConsentGiven(true);
        setAudioConsent(true);
        setImageConsent(true);
      }
    } catch {}
  }, []);
  useEffect(() => {
    if (!imageConsent || !enableCamera || phase === "ended") return;
    let cancelled = false;
    let stream: MediaStream | null = null;
    setCameraError("");
    void (async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new Error("unsupported");
        stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 15, max: 15 } }, audio: false,
        });
        if (cancelled) { stream.getTracks().forEach((track) => track.stop()); return; }
        camStreamRef.current = stream;
        setCamStream(stream);
        try { browserVisionRef.current = createBrowserVision(stream); }
        catch { setCameraError("Không khởi động được chụp khung hình camera. Cuộc gọi vẫn tiếp tục bằng micro."); }
      } catch {
        if (!cancelled) setCameraError("Không mở được camera. Kiểm tra quyền camera hoặc thiết bị; bạn vẫn có thể gọi bằng micro.");
      }
    })();
    return () => {
      cancelled = true;
      discardVision();
      browserVisionRef.current?.close();
      browserVisionRef.current = null;
      stream?.getTracks().forEach((track) => track.stop());
      camStreamRef.current = null;
      setCamStream(null);
    };
  }, [imageConsent, enableCamera, phase === "ended", discardVision]);
  useEffect(() => {
    if (selfVideoRef.current) selfVideoRef.current.srcObject = camStream;
  }, [camStream, phase]);

  const finishVision = useCallback((at: number, turn: number) => {
    const turnCapture = visionTurnRef.current;
    visionTurnRef.current = null;
    if (!turnCapture) return;
    setLines((lines) => [...lines, { who: "vision", at, turn, meta: "Máy chủ", summary: "Chờ lưu lượt nói để gửi khung hình camera…", status: "pending" }]);
    pendingVisionRef.current.set(at, turnCapture.finish());
  }, []);

  const uploadVision = useCallback(async (at: number, sessionId: number, turnNo: number) => {
    const pendingAnalysis = pendingVisionRef.current.get(at);
    if (!pendingAnalysis) return;
    pendingVisionRef.current.delete(at);
    const gen = callGenRef.current;
    const update = (summary: string, status: string, meta = "") => {
      if (aliveRef.current && gen === callGenRef.current) {
        setLines(lines => lines.map(line => line.who === "vision" && line.at === at ? { ...line, summary, status, meta } : line));
      }
    };
    const analysis = await pendingAnalysis;
    update("Đang gửi khung hình camera…", "pending");
    if (!aliveRef.current || gen !== callGenRef.current) return;
    const abort = new AbortController();
    visionAbortRef.current.add(abort);
    try {
      const result = await savePracticeVision(analysis, abort.signal, sessionId, turnNo);
      const provider = "Máy chủ";
      update(
        result.summary || (result.status === "no_face_detected" ? "Không thấy rõ khuôn mặt."
          : result.status === "ok" ? "Đã phân tích khuôn mặt." : "Chưa phân tích được khuôn mặt. Hãy kiểm tra ánh sáng hoặc dịch vụ phân tích."),
        result.status,
        `${provider}${result.processing_ms != null ? ` · ${(result.processing_ms / 1000).toFixed(1)}s` : ""}`
      );
    } catch {
      update("Chưa gửi được khung hình camera của lượt này. Bạn vẫn có thể tiếp tục cuộc gọi.", "vision_skipped");
    } finally {
      visionAbortRef.current.delete(abort);
    }
  }, []);

  const setBusy = useCallback((busy: boolean) => {
    busyRef.current = busy;
    if (aliveRef.current) setWorking(busy);
  }, []);

  const stopSpeaking = useCallback(() => {
    speakGenerationRef.current += 1;
    if (aliveRef.current) setUnspokenCustomer(null);
    avatar.interrupt();
    ttsAbortRef.current?.abort();
    stopSpeakRef.current?.();
    stopSpeakRef.current = null;
    currentAudioRef.current?.pause();
    currentAudioRef.current = null;
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }, [avatar]);

  const fetchTTS = useCallback(async (text: string, isFemale: boolean, signal: AbortSignal, expression: string): Promise<string | null> => {
    const key = `${isFemale ? "f" : "m"}:${expression}:${text}`;
    if (ttsCacheRef.current.has(key)) return ttsCacheRef.current.get(key)!;
    try {
      const res = await fetch("/api/voice/tts", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionRef.current, text, xung_ho: isFemale ? "chị" : "anh", expression }), signal,
      });
      if (!res.ok) return null;
      const blob = await res.blob();
      if (!aliveRef.current || signal.aborted) return null;
      const url = URL.createObjectURL(blob);
      ttsCacheRef.current.set(key, url);
      return url;
    } catch { return null; }
  }, []);

  const speakCustomer = useCallback(async (text: string, isFemale: boolean, record = false, coachGrade?: CoachGrade) => {
    stopSpeaking();
    const generation = speakGenerationRef.current;
    const m = mRef.current;
    m.mode = "waiting"; // Chờ TTS không tính là khách đang nói hay sale im lặng.
    setSnap({ ...m });
    const abort = new AbortController();
    ttsAbortRef.current = abort;
    let started = false;
    const onPlaybackStart = () => {
      if (started || !aliveRef.current || abort.signal.aborted || generation !== speakGenerationRef.current) return;
      started = true;
      if (record) setLines(lines => [...lines, { who: "customer", at: m.elapsed, text, coach_grade: coachGrade }]);
      m.mode = "customer";
      setSnap({ ...m });
    };
    try {
      const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
      const allVoices = synth ? (synth.getVoices().length > 0 ? synth.getVoices() : browserVoices) : [];
      const viVoice = vietnameseVoice(allVoices, isFemale);
      const speakInBrowser = () => new Promise<void>((resolve, reject) => {
        const u = new SpeechSynthesisUtterance(text);
        u.lang = "vi-VN"; u.voice = viVoice!; u.rate = 1;
        u.onend = () => resolve();
        u.onerror = () => reject(new Error("speech"));
        u.onstart = onPlaybackStart;
        stopSpeakRef.current = () => { synth!.cancel(); resolve(); };
        synth!.speak(u);
      });
      // Giọng ElevenLabs đổi sắc thái theo cảm xúc khách nên được ưu tiên hơn giọng có sẵn của trình duyệt
      const expression = expressionByTextRef.current.get(text) ?? "neutral";
      if (synth && viVoice && avatar.state !== "ready" && ttsProviderRef.current !== "elevenlabs") {
        await speakInBrowser();
      } else {
        const chunks = speechChunks(text);
        if (chunks.length > 0) {
          let nextFetch = fetchTTS(chunks[0], isFemale, abort.signal, expression);
          for (let i = 0; i < chunks.length; i++) {
            const url = await nextFetch;
            if (generation !== speakGenerationRef.current) return;
            if (!url && i === 0 && synth && viVoice && !abort.signal.aborted) {
              // TTS backend lỗi (khoá, hạn mức, mạng): vẫn đọc được bằng giọng Việt của trình duyệt
              await speakInBrowser();
              return;
            }
            if (!url) throw new Error("tts");
            if (i + 1 < chunks.length) {
              nextFetch = fetchTTS(chunks[i + 1], isFemale, abort.signal, expression);
            }
            const animated = await avatar.speak(url, abort.signal, onPlaybackStart);
            if (generation !== speakGenerationRef.current) return;
            if (animated) continue;
            const audio = audioElementRef.current ?? new Audio();
            audioElementRef.current = audio;
            currentAudioRef.current = audio;
            audio.src = url; audio.currentTime = 0; audio.playbackRate = 1;
            await new Promise<void>((resolve, reject) => {
              audio.onended = () => resolve();
              audio.onerror = () => reject(new Error("audio"));
              audio.onplaying = onPlaybackStart;
              stopSpeakRef.current = () => { audio.pause(); resolve(); };
              void audio.play().then(() => {
                if (generation !== speakGenerationRef.current) { audio.pause(); resolve(); return; }
              }).catch(reject);
            });
            if (generation !== speakGenerationRef.current) return;
          }
        }
      }
    } catch {
      if (aliveRef.current && generation === speakGenerationRef.current) {
        if (record && !started) setUnspokenCustomer(text);
        setError("Chưa phát được giọng Việt. Bấm nghe lại để thử phát lời khách.");
      }
    } finally {
      if (aliveRef.current && generation === speakGenerationRef.current) {
        currentAudioRef.current = null;
        stopSpeakRef.current = null;
        m.mode = "idle"; m.silence = 0;
        setSnap({ ...m });
      }
    }
  }, [fetchTTS, stopSpeaking, avatar, browserVoices]);

  useEffect(() => { femaleRef.current = isFemale; }, [isFemale]);
  useEffect(() => { mutedRef.current = mic.muted; }, [mic.muted]);
  useEffect(() => {
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      callGenRef.current += 1;
      for (const abort of visionAbortRef.current) abort.abort();
      visionAbortRef.current.clear();
      discardVision();
      stopSpeaking(); sttAbortRef.current?.abort();
      const rec = mediaRecorderRef.current?.recorder;
      if (rec && rec.state !== "inactive") { rec.onstop = null; rec.stop(); }
      for (const url of ttsCacheRef.current.values()) URL.revokeObjectURL(url);
      ttsCacheRef.current.clear();
    };
  }, [stopSpeaking, discardVision]);

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const res = await fetch("/api/voice/status");
        if (!res.ok) throw new Error("Voice status unavailable");
        const status = await res.json();
        ttsProviderRef.current = status.tts_provider ?? null;
        if (active) setSttStatus(status);
      } catch {
        if (active) setSttStatus({ state: "offline", label: "Chưa kết nối backend", message: "Không kiểm tra được dịch vụ nhận dạng giọng nói. Hãy thử lại sau." });
      }
    };
    void check();
    const interval = setInterval(check, 10000);
    return () => { active = false; clearInterval(interval); };
  }, []);

  const startVoice = async () => {
    try {
      const res = await fetch("/api/voice/status");
      const status = await res.json().catch(() => null);
      if (status && aliveRef.current) setSttStatus(status);
    } catch {}
  };

  useEffect(() => {
    if (phase === "live") endRef.current?.scrollIntoView({ block: "end" });
  }, [lines, phase]);

  const startCustomer = useCallback((m: Machine, text: string, coachGrade?: CoachGrade) => {
    m.idx += 1;
    if (!endingRef.current) {
      finalUnspokenRef.current = null;
      void speakCustomer(text, femaleRef.current, true, coachGrade);
    } else {
      finalUnspokenRef.current = text;
      m.mode = "idle";
      setSnap({ ...m });
    }
  }, [speakCustomer]);

  const processPendingTurn = useCallback(async (): Promise<boolean> => {
    const pending = pendingRef.current;
    if (!pending || sessionRef.current === null || busyRef.current) return false;
    setBusy(true); setError("");
    mRef.current.mode = "waiting";
    setSnap({ ...mRef.current });
    try {
      if (!pending.text) {
        const abort = new AbortController(); sttAbortRef.current = abort;
        const transcript = await transcribePracticeAudio(pending.blob, abort.signal, sessionRef.current);
        pending.text = transcript.text;
        if (!aliveRef.current) return false;
        setLines((l) => l.map((line) => line.who === "you" && line.at === pending.at
          ? { ...line, text: pending.text, sttProvider: transcript.provider, sttStatus: "done" } : line));
      }
      const result = await practiceRequest<PracticeChatTurnResponse>(`${sessionRef.current}/turn`, {
        sale_text: pending.text, expected_turn_no: nextTurnRef.current, hint_level: pending.hintLevel,
      });
      if (!aliveRef.current) return false;
      nextTurnRef.current = result.customer.turn_no + 1;
      setHint(result.done ? null : result.hint ?? null);
      hintUsedRef.current = 0;
      pendingRef.current = null;
      mRef.current.done = result.done;
      const nextExpression = result.customer.expression ?? "neutral";
      expressionByTextRef.current.set(result.customer.text, nextExpression);
      if (!femaleRef.current) avatar.setExpression(nextExpression);
      if (result.customer_hangup_reason) {
        setLines(lines => [...lines, { who: "customer", at: mRef.current.elapsed, text: result.customer.text }]);
        stopSpeaking(); avatar.stop(); micStop(); discardVision(); setEnableCamera(false);
        mRef.current.mode = "idle";
        setSnap({ ...mRef.current });
        // Lưu ghi âm chạy nền trước khi rời trang
        if (sessionRef.current !== null && Number.isInteger(result.sale_turn_no)) {
          uploadTurnAudio(sessionRef.current, result.sale_turn_no, pending.blob).catch((err: unknown) => {
            if (!aliveRef.current) return;
            const audioError = err instanceof Error ? err.message : "Chưa lưu được ghi âm lượt này.";
            setLines((l) => l.map((line) => line.who === "you" && line.at === pending.at ? { ...line, audioError } : line));
          });
        }
        endingRef.current = true;
        if (aliveRef.current) setEnding(true);
        const targetSessionId = sessionRef.current;
        if (aliveRef.current && targetSessionId) {
          router.push(`/trainee/bao-cao?session=${targetSessionId}`);
        }
        return true;
      } else {
        startCustomer(mRef.current, result.customer.text, result.coach_grade);
      }
      void uploadVision(pending.at, sessionRef.current!, result.sale_turn_no);
      // Lưu ghi âm chạy nền để trưởng nhóm nghe lại; lỗi chỉ ghi chú dưới lượt, không dừng cuộc gọi.
      if (sessionRef.current !== null && Number.isInteger(result.sale_turn_no)) {
        uploadTurnAudio(sessionRef.current, result.sale_turn_no, pending.blob).catch((err: unknown) => {
          if (!aliveRef.current) return;
          const audioError = err instanceof Error ? err.message : "Chưa lưu được ghi âm lượt này.";
          setLines((l) => l.map((line) => line.who === "you" && line.at === pending.at ? { ...line, audioError } : line));
        });
      }
      return true;
    } catch (err) {
      if (aliveRef.current) {
        setError(err instanceof Error ? err.message : "Chưa xử lý được lượt nói. Hãy thử lại.");
        setLines((l) => l.map((line) => line.who === "you" && line.at === pending.at
          ? { ...line, sttStatus: pending.text ? "done" : "error" } : line));
        mRef.current.mode = "idle";
        setSnap({ ...mRef.current });
      }
      return false;
    } finally { setBusy(false); }
  }, [setBusy, startCustomer, avatar, uploadVision, stopSpeaking, micStop, discardVision, router]);

  const endYourTurn = useCallback(async (m: Machine): Promise<boolean> => {
    if (m.mode !== "you") return true;
    const recording = mediaRecorderRef.current;
    const rec = recording?.recorder;
    mediaRecorderRef.current = null;
    const ms = m.elapsed - m.youStart;
    const at = m.youStart;
    m.mode = "waiting"; m.silence = 0;
    if (ms < MIN_TURN_MS && !m.cutNow) {
      discardVision();
      if (rec && rec.state !== "inactive") { rec.onstop = null; rec.stop(); }
      m.mode = "idle";
      return true;
    }
    m.cutNow = false;
    setLines((l) => [...l, { who: "you", at, ms, sttStatus: "transcribing" }]);
    finishVision(at, turnCounterRef.current++);
    if (!rec || rec.state === "inactive") {
      m.mode = "idle";
      setError("Không thu được âm thanh. Kiểm tra micro và nói lại.");
      setLines((l) => l.map((line) => line.who === "you" && line.at === at ? { ...line, sttStatus: "error" } : line));
      return false;
    }
    return new Promise<boolean>((resolve) => {
      setBusy(true);
      const fail = () => {
        rec.onstop = null; setBusy(false); m.mode = "idle"; setSnap({ ...m });
        setError("Thu âm bị gián đoạn. Hãy nói lại.");
        setLines((l) => l.map((line) => line.who === "you" && line.at === at ? { ...line, sttStatus: "error" } : line));
        resolve(false);
      };
      rec.onerror = fail;
      rec.onstop = async () => {
        if (!aliveRef.current) { resolve(false); return; }
        const blob = new Blob(recording!.chunks, { type: rec.mimeType || "audio/webm" });
        if (!blob.size) {
          setBusy(false);
          m.mode = "idle"; setSnap({ ...m });
          setError("Lượt thu âm rỗng. Hãy nói lại.");
          setLines((l) => l.map((line) => line.who === "you" && line.at === at ? { ...line, sttStatus: "error" } : line));
          resolve(false); return;
        }
        pendingRef.current = { blob, at, hintLevel: hintUsedRef.current };
        setBusy(false);
        resolve(await processPendingTurn());
      };
      try { rec.stop(); } catch { fail(); }
    });
  }, [processPendingTurn, setBusy, discardVision, finishVision]);

  const startYourTurn = useCallback(() => {
    const m = mRef.current;
    if (m.mode === "you" || m.done || mutedRef.current || busyRef.current || endingRef.current || pendingRef.current || sessionRef.current === null) return;
    const stream = mic.getStream();
    if (!stream || typeof MediaRecorder === "undefined") { setError("Micro chưa sẵn sàng. Hãy kiểm tra quyền thu âm."); return; }
    try {
      const mime = ["audio/webm;codecs=opus", "audio/ogg;codecs=opus", "audio/webm"].find((type) => MediaRecorder.isTypeSupported(type));
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
      const chunks: Blob[] = [];
      rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
      rec.onerror = () => {
        discardVision();
        rec.onstop = null; mediaRecorderRef.current = null;
        m.mode = "idle"; setSnap({ ...m });
        setError("Thu âm bị gián đoạn. Kiểm tra micro và nói lại.");
      };
      rec.start(100);
      setRecordAgain(false);
      mediaRecorderRef.current = { recorder: rec, chunks };
      if (browserVisionRef.current && enableCamera && imageConsent) {
        try {
          visionTurnRef.current = browserVisionRef.current.start();
        } catch {
          visionTurnRef.current = null;
        }
      }
      stopSpeaking(); setError("");
      if (m.mode === "customer") {
        m.custCut += 1; m.cutNow = true;
        setLines((l) => {
          const copy = [...l];
          for (let i = copy.length - 1; i >= 0; i--) {
            const line = copy[i];
            if (line.who === "customer") { copy[i] = { ...line, cut: true }; break; }
          }
          return copy;
        });
      }
      m.mode = "you"; m.youStart = m.elapsed; m.silence = 0;
      setSnap({ ...m });
    } catch { setError("Trình duyệt không thu được âm thanh. Hãy thử lại micro."); }
  }, [mic, stopSpeaking, discardVision, enableCamera, imageConsent]);

  const stopYourTurn = useCallback(() => {
    const m = mRef.current;
    if (m.mode !== "you") return;
    void endYourTurn(m);
    setSnap({ ...m });
  }, [endYourTurn]);

  const AUTO_HANGUP_MS = 30_000;

  useEffect(() => {
    if (phase !== "live") return;
    const id = window.setInterval(() => {
      const m = mRef.current;
      m.elapsed += TICK;
      if (m.mode === "customer") m.custMs += TICK;
      else if (m.mode === "you") {
        m.youMs += TICK;
        const duration = m.elapsed - m.youStart;
        if (duration >= 60_000) void endYourTurn(m);
      } else if (m.mode === "idle" && !m.done && !busyRef.current && !pendingRef.current && !endingRef.current) {
        m.silence += TICK;
        m.maxSilence = Math.max(m.maxSilence, m.silence);
        if (m.silence === DEAD_AIR_MS) m.deadAir += 1;
        if (m.silence >= AUTO_HANGUP_MS) void hangUpRef.current();
      }
      setSnap({ ...m });
    }, TICK);
    return () => window.clearInterval(id);
  }, [phase, endYourTurn]);


  /* ---------- giữ phím cách để nói ---------- */

  useEffect(() => {
    if (phase !== "live" || !pushToTalk || exitOpen) return;
    const typing = (t: EventTarget | null) =>
      t instanceof HTMLElement &&
      (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);

    const down = (e: KeyboardEvent) => {
      if (e.code !== "Space" || e.repeat || typing(e.target)) return;
      e.preventDefault();
      startYourTurn();
    };
    const up = (e: KeyboardEvent) => {
      if (e.code !== "Space" || typing(e.target)) return;
      e.preventDefault();
      stopYourTurn();
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
    };
  }, [phase, pushToTalk, exitOpen, startYourTurn, stopYourTurn]);

  /* ---------- bắt đầu / kết thúc ---------- */

  const begin = useCallback(async () => {
    if (busyRef.current || endingRef.current || !projectId || !activePersona) return;
    if (!audioConsent) { setError("Bạn cần đồng ý xử lý và lưu ghi âm trước khi bắt đầu cuộc gọi."); return; }
    if (enableCamera && !imageConsent) { setError("Chính sách hình ảnh và camera đang tắt. Không thể gọi video."); return; }
    if (mic.muted) { setError("Bật micro trước khi gọi."); return; }
    if (!sttReady) { setError(sttStatus?.message ?? "Dịch vụ nhận dạng giọng nói chưa sẵn sàng. Chờ kết nối trước khi gọi."); return; }
    setBusy(true); setError(""); stopSpeaking();
    try {
      if (!mic.getStream()) await mic.start();
      if (!aliveRef.current) return;
      if (!mic.getStream() || typeof MediaRecorder === "undefined") throw new Error("Cho phép dùng micro trước khi bắt đầu cuộc gọi.");
      if (!audioElementRef.current) audioElementRef.current = new Audio();
      audioElementRef.current.src = "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";
      void audioElementRef.current.play().catch(() => {});
      const session_date = sessionDate;
      const result = await practiceRequest<PracticeChatStartResponse>("start", {
        ...practiceTarget(catalog, projectId, training),
        project_id: projectId, persona_id: activePersona.id, channel: "voice", mode: initialPracticeMode, session_date,
        audio_consent: audioConsent, image_consent: imageConsent,
      });
      if (!aliveRef.current) return;
      sessionRef.current = result.session_id; setSessionId(result.session_id);
      callGenRef.current += 1;
      for (const abort of visionAbortRef.current) abort.abort();
      visionAbortRef.current.clear();
      pendingVisionRef.current.clear();
      turnCounterRef.current = 1;
      finalUnspokenRef.current = null;
      nextTurnRef.current = (result.next_turn_no ?? (result.customer ? result.customer.turn_no + 1 : 1));
      pendingRef.current = null;
      setHint(result.hint ?? null);
      hintUsedRef.current = 0;
      setCustomerEndReason(null);
      const m = fresh(); m.done = result.done; mRef.current = m;
      setLines([]); setNoteOpen(false); setPhase("live");
      // Sale mở lời trước: tải avatar nền, không khóa micro trong lúc nạp WASM.
      const avatarReady = avatar.start(result.session_id, /^(?:chị|cô|bà)(?:\s|$|[–-])/iu.test(activePersona.traits?.xung_ho ?? "anh"));
      if (result.customer) {
        await avatarReady;
        if (!aliveRef.current) return;
        expressionByTextRef.current.set(result.customer.text, result.customer.expression ?? "neutral");
        startCustomer(m, result.customer.text);
      } else {
        setLines([{ who: "note", at: 0, text: "Khách đang chờ. Bạn hãy chào và mở đầu cuộc tư vấn." }]);
        setSnap({ ...m });
      }
    } catch (err) {
      if (aliveRef.current) setError(err instanceof Error ? err.message : "Chưa bắt đầu được cuộc gọi.");
    } finally { setBusy(false); }
  }, [audioConsent, imageConsent, projectId, training, catalog, activePersona, mic, setBusy, startCustomer, stopSpeaking, sttReady, sttStatus, avatar, initialPracticeMode, sessionDate]);

  const hangUp = useCallback(async () => {
    if (busyRef.current || endingRef.current || sessionRef.current === null) return;
    endingRef.current = true; setEnding(true); stopSpeaking(); avatar.stop(); setError("");
    try {
      const m = mRef.current;
      if (m.mode !== "you") m.mode = "idle";
      if (m.mode === "you" && !await endYourTurn(m)) return;
      if (pendingRef.current && !await processPendingTurn()) return;
      setBusy(true);
      const targetSessionId = sessionRef.current;
      const result = await practiceRequest<{ scoring_status?: string }>(`${targetSessionId}/end`, {});
      setScoreError(result?.scoring_status === "error" ? "Phiên đã lưu nhưng chấm điểm chưa thành công." : "");
      if (!aliveRef.current) return;
      if (finalUnspokenRef.current) {
        finalUnspokenRef.current = null;
      }
      m.mode = "idle"; setSnap({ ...m }); micStop(); discardVision(); setEnableCamera(false);
      if (targetSessionId) {
        router.push(`/trainee/bao-cao?session=${targetSessionId}`);
      }
    } catch (err) {
      if (aliveRef.current) setError(err instanceof Error ? err.message : "Chưa lưu được kết thúc cuộc gọi. Hãy thử lại.");
    } finally {
      endingRef.current = false;
      if (aliveRef.current) setEnding(false);
      setBusy(false);
    }
  }, [endYourTurn, processPendingTurn, micStop, setBusy, stopSpeaking, avatar, discardVision, router]);
  hangUpRef.current = hangUp;

  const leaveCall = useCallback(() => {
    if (working) return;
    stopSpeaking();
    avatar.stop();
    micStop();
    discardVision();
    if (onLeave) onLeave();
    else if (typeof window !== "undefined") window.location.assign("/trainee/phong-luyen?mode=setup");
  }, [avatar, discardVision, micStop, onLeave, stopSpeaking, working]);

  /* Escape trở lại thiết lập với lựa chọn cũ, không tạo phiên hoặc xin micro (UI_FLOW.md). */
  useEffect(() => {
    if (phase !== "setup") return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.preventDefault();
      leaveCall();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [phase, leaveCall]);

  const addNote = () => {
    const t = note.trim();
    if (!t) return;
    setLines((l) => [...l, { who: "note", at: mRef.current.elapsed, text: t }]);
    setNote("");
  };
  const toggleReady = (id: string) => setReady((r) => r.includes(id) ? r.filter((x) => x !== id) : [...r, id]);

  /* ---------- số đo ---------- */

  const [callCheckPhase, setCallCheckPhase] = useState<null | "checking" | "ready">(null);
  const [callCheckType, setCallCheckType] = useState<null | "video" | "audio">(null);

  const beginVideo = useCallback(() => {
    if (!audioConsent || !imageConsent || working || callCheckPhase) return;
    setEnableCamera(true);
    try { window.localStorage.setItem("dealmind.call.camera", "1"); } catch {}
    setCallCheckType("video");
    setCallCheckPhase("checking");
    if (mic.state !== "ok") void mic.start();
    // Tải sẵn khuôn mặt khách trong lúc kiểm tra thiết bị; không chờ, mạng chậm vẫn mở phòng gọi như cũ.
    avatar.prefetch(isFemale);
  }, [audioConsent, imageConsent, working, callCheckPhase, mic, avatar, isFemale]);

  const beginAudio = useCallback(() => {
    if (!audioConsent || working || callCheckPhase) return;
    setEnableCamera(false);
    try { window.localStorage.setItem("dealmind.call.camera", "0"); } catch {}
    setCallCheckType("audio");
    setCallCheckPhase("checking");
    if (mic.state !== "ok") void mic.start();
  }, [audioConsent, working, callCheckPhase, mic]);

  useEffect(() => {
    if (callCheckPhase !== "checking") return;
    if (mic.state === "denied" || mic.state === "unsupported") {
      setCallCheckPhase(null);
      return;
    }
    const micReady = mic.state === "ok";
    const camReady = callCheckType === "audio" || !!camStream || !!cameraError;
    if (micReady && camReady) setCallCheckPhase("ready");
  }, [callCheckPhase, callCheckType, mic.state, camStream, cameraError]);

  useEffect(() => {
    if (callCheckPhase !== "ready") return;
    setCallCheckPhase(null);
    void begin();
  }, [callCheckPhase, begin]);

  // Mic test: auto-stop sau 2s khi mic OK; báo fail khi bị chặn
  useEffect(() => {
    if (micTestStatus !== "testing") return;
    if (mic.state === "denied" || mic.state === "unsupported") {
      setMicTestStatus(null);
      return;
    }
    if (mic.state !== "ok") return;
    if (typeof window === "undefined" || typeof window.setTimeout !== "function") return;
    const id = window.setTimeout(() => {
      mic.reset();
      setMicTestStatus("ok");
    }, 2000);
    micTestTimerRef.current = id;
    return () => {
      if (typeof window !== "undefined" && typeof window.clearTimeout === "function") {
        window.clearTimeout(id);
      }
      micTestTimerRef.current = null;
    };
  }, [micTestStatus, mic.state, mic]);

  const spokenMs = snap.youMs + snap.custMs;
  const talkRatio = spokenMs > 0 ? Math.round((snap.youMs / spokenMs) * 100) : 0;
  const callScenario = {
    customer: activePersona?.name ?? "Chưa có chân dung khách",
    project: projects.find((p) => p.id === projectId)?.name ?? "Chưa có dự án",
    trains: "Thông tin / phản xạ",
    difficulty: DIFFICULTY[activePersona?.difficulty ?? 1].label,
    best: activePersona?.best ?? "Chưa chấm",
    attempts: activePersona?.attempts ?? 0,
  };
  const scenarioBadges = <>
    <Badge tone="blue">{callScenario.project}</Badge>
    <Badge>{callScenario.customer}</Badge>
  </>;
  const statusText = ending ? "Đang lưu kết thúc cuộc gọi…" : snap.mode === "customer" ? "Khách đang nói…"
    : snap.mode === "you" ? "Bạn đang nói. Thả ra để khách trả lời"
    : snap.mode === "waiting" ? "Đang nhận dạng / chờ khách đáp…"
    : pendingRef.current ? "Lượt nói chưa xử lý xong. Hãy thử lại"
    : snap.done ? "Phiên đã hết lượt. Bấm kết thúc để lưu"
    : snap.silence >= DEAD_AIR_MS ? `Đang im lặng ${Math.floor(snap.silence / 1000)}s. Khách đang chờ bạn` : "Đến lượt bạn";
  const showHint = initialPracticeMode === "guided" && phase === "live" && snap.mode === "idle"
    && !snap.done && !working && !ending && !pendingRef.current && snap.silence >= DEAD_AIR_MS
    && !!hint && hint.for_turn_no === nextTurnRef.current;
  useEffect(() => {
    if (showHint && hint) hintUsedRef.current = Math.max(hintUsedRef.current, hint.level);
  }, [showHint, hint]);
  const startBlockedReason = !audioConsent
    ? "Đồng ý chính sách dữ liệu trước khi bắt đầu cuộc gọi."
    : !projectId
      ? "Chọn dự án trước khi gọi."
      : !activePersona
        ? "Chọn chân dung khách trước khi gọi."
        : mic.muted
          ? "Micro đang tắt. Bật micro trước khi gọi."
          : !sttReady
            ? (sttStatus?.message ?? "Đang chờ kết nối dịch vụ nhận diện giọng nói.")
            : "";

  const customerTraits = [
    { label: "Phong cách", value: activePersona?.traits?.behavior_style },
    { label: "Ý định mua", value: activePersona?.traits?.buying_intent },
    { label: "Mối quan tâm", value: activePersona?.traits?.primary_objection },
  ].filter((t): t is { label: string; value: string } => !!t.value);

  const cameraPanel = (preview = false) => (
    <div className="w-full rounded-xl border border-line bg-paper p-3.5 text-ink">
      <label className="flex cursor-pointer items-center gap-2 text-[13px] font-semibold">
        <input
          type="checkbox"
          checked={enableCamera}
          disabled={!imageConsent || working || ending || snap.mode === "you"}
          onChange={(e) => {
            if (!imageConsent) return;
            setEnableCamera(e.target.checked);
            try {
              window.localStorage.setItem("dealmind.call.camera", e.target.checked ? "1" : "0");
            } catch {}
          }}
          className="h-4 w-4 accent-blue"
        />
        Bật camera
      </label>
      <p className="mt-1 text-[11.5px] leading-[1.5] text-muted">
        Khung hình nhỏ gửi lên máy chủ, phân tích sau cuộc gọi rồi xoá ngay. Chỉ lưu chỉ số biểu cảm và ghi chú.
      </p>
      {!imageConsent && (
        <p className="mt-2 text-[12px] text-muted">
          Đồng ý thông báo sử dụng hình ảnh trước khi bật camera.
        </p>
      )}
      {imageConsent && enableCamera && (
        <>
          {cameraError && <p role="status" className="mt-2 text-[12px] text-flag">{cameraError}</p>}
          {camStream ? (
            preview && (
              <video
                ref={selfVideoRef}
                autoPlay
                muted
                playsInline
                aria-label="Camera của bạn"
                className="mx-auto mt-3 aspect-video w-full max-w-[320px] -scale-x-100 rounded-lg bg-slab object-cover"
              />
            )
          ) : (
            !cameraError && <p role="status" className="mt-2 text-[12px] text-muted">Đang mở camera…</p>
          )}
        </>
      )}
    </div>
  );

  const sessionGoals = catalog?.rubric ? (
    <>
      <ul className="flex list-none flex-col gap-2.5 p-4">
        {catalog.rubric.axes.map((a) => (
          <li key={a.axis_key} className="flex items-start gap-2.5">
            <span aria-hidden="true" className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-ink2" />
            <span className="min-w-0 text-[12.5px] leading-[1.45] text-ink2">
              <span className="font-semibold text-ink">{a.label}</span>
              {a.weight !== null && <span className="ml-1.5 font-mono text-[12px] text-muted">{a.weight}%</span>}
              {a.description && <span className="block text-ink2">{a.description}</span>}
            </span>
          </li>
        ))}
      </ul>
      <p className="border-t border-line-soft px-4 py-2 font-mono text-[11px] text-muted">
        Đạt từ {`${catalog.rubric.pass_mark}/${catalog.rubric.total_scale ?? 100}`} điểm
      </p>
    </>
  ) : (
    <p className="p-4 text-[12.5px] leading-[1.45] text-muted">Công ty chưa có khung đánh giá đang dùng.</p>
  );

  const tileLabel = "absolute bottom-2 left-2 flex max-w-[calc(100%-1rem)] items-center gap-1.5 truncate rounded-md bg-slab/80 px-2 py-1 text-[12px] font-semibold text-slab-ink";


  if (phase === "setup") {
    return (
      <div
        aria-labelledby="call-entry-title"
        aria-describedby="call-entry-description"
        className="call-entry-page min-h-screen"
      >
        {/* Consent popup — shown once; remembered via localStorage */}
        {!consentGiven && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="consent-dialog-title"
            className="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 backdrop-blur-sm"
          >
            <div className="w-full max-w-md rounded-2xl border border-line bg-paper p-6 shadow-xl">
              <h2 id="consent-dialog-title" className="font-display text-[18px] font-bold text-ink">Chính sách dữ liệu</h2>
              <p className="mt-2 text-[13px] leading-[1.55] text-muted">
                Trước khi bắt đầu, vui lòng xác nhận các điều khoản sử dụng dữ liệu trong phiên luyện tập.
              </p>

              <section className="mt-4 rounded-xl border border-line bg-mist/40 p-4">
                <h3 className="text-[13.5px] font-semibold text-ink">Ghi âm và xem lại phiên luyện</h3>
                <p className="mt-1 text-[12px] leading-[1.55] text-muted">
                  Âm thanh được gửi tới dịch vụ nhận dạng, lưu để bạn và trưởng nhóm nghe lại. Công ty quản lý thời hạn giữ bản ghi; mặc định giữ audio 30 ngày và phiên/báo cáo 365 ngày.
                </p>
                <label className="mt-2.5 flex cursor-pointer items-start gap-2.5 text-[13px] text-ink">
                  <input
                    id="consent-audio"
                    type="checkbox"
                    checked={audioConsent}
                    onChange={(e) => { setAudioConsent(e.target.checked); setError(""); }}
                    className="mt-0.5 h-4 w-4 shrink-0 rounded accent-blue"
                  />
                  <span>Tôi đồng ý xử lý và lưu ghi âm trong phiên này.</span>
                </label>
              </section>

              <section className="mt-3 rounded-xl border border-line bg-mist/40 p-4">
                <h3 className="text-[13.5px] font-semibold text-ink">Hình ảnh và camera (tùy chọn)</h3>
                <p className="mt-1 text-[12px] leading-[1.55] text-muted">
                  Khi bật camera, hệ thống chụp khoảng 2 khung hình nhỏ mỗi giây lúc bạn nói và phân tích cử động khuôn mặt; ảnh bị xoá ngay sau cuộc gọi.
                </p>
                <label className="mt-2.5 flex cursor-pointer items-start gap-2.5 text-[13px] text-ink">
                  <input
                    id="consent-image"
                    type="checkbox"
                    checked={imageConsent}
                    onChange={(e) => {
                      const checked = e.target.checked;
                      setImageConsent(checked);
                      if (!checked) {
                        setEnableCamera(false);
                        try { window.localStorage.setItem("dealmind.call.camera", "0"); } catch {}
                      }
                      setError("");
                    }}
                    className="mt-0.5 h-4 w-4 shrink-0 rounded accent-blue"
                  />
                  <span>Tôi đồng ý sử dụng hình ảnh trong phiên luyện này.</span>
                </label>
              </section>

              <button
                type="button"
                disabled={!audioConsent}
                className="btn btn-primary mt-4 w-full disabled:cursor-not-allowed disabled:opacity-50"
                onClick={() => {
                  setConsentGiven(true);
                  try { window.localStorage.setItem("dealmind.call.consent", "1"); } catch {}
                }}
              >
                Đồng ý và tiếp tục
              </button>
              {!audioConsent && (
                <p className="mt-2 text-center text-[12px] text-muted">Cần đồng ý ghi âm để tiếp tục.</p>
              )}
            </div>
          </div>
        )}
        <header className="px-5 py-5 sm:px-8">
          <div className="mx-auto w-full max-w-[1600px]">
            <h1 id="call-entry-title" className="font-display text-[clamp(22px,2.5vw,26px)] font-bold text-ink">
              Tham gia cuộc gọi
            </h1>
            <p id="call-entry-description" className="mt-0.5 text-[14px] text-muted">
              {callScenario.project} · {callScenario.customer} · {initialPracticeMode === "guided" ? "Có trợ giúp" : "Tự lực"}
            </p>
          </div>
        </header>

        <div className="mx-auto w-full max-w-[1600px] px-5 py-6 sm:px-7">
          {(loadError || error) && (
            <div role="alert" className="card mb-4 border-flag-edge bg-paper px-4.5 py-3 text-[13px] text-flag">
              {error || loadError}
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] lg:items-start">
            {/* CỘT TRÁI: Thông tin khách + Chính sách + Bắt đầu gọi */}
            <div className="flex flex-col gap-4">
              <section className="card overflow-hidden">
                {/* Customer header */}
                <div className="border-b border-line-soft px-5 py-4">
                  <div className="flex items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-blue-soft text-[15px] font-bold text-blue">
                      {callScenario.customer.charAt(0)}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="font-display text-[18px] font-bold leading-tight text-ink">{callScenario.customer}</p>
                      <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[13px] text-muted">
                        <span>{callScenario.project}</span>
                        <Badge tone="warn">{callScenario.difficulty}</Badge>
                      </p>
                    </div>
                  </div>

                  {customerTraits.length > 0 && (
                    <div className="mt-3.5 grid gap-2">
                      {customerTraits.map((t) => (
                        <div key={t.label} className="flex items-baseline gap-2 text-[13px]">
                          <span className="w-[7.5rem] shrink-0 font-medium text-muted">{t.label}</span>
                          <span className="text-ink2">{t.value}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Chính sách đã đồng ý — hiển thị tóm tắt khi đã xác nhận */}
                {consentGiven && (
                  <div className="border-t border-line-soft px-5 py-3">
                    <p className="flex items-center gap-2 text-[12.5px] text-muted">
                      <svg viewBox="0 0 24 24" className="h-3.5 w-3.5 shrink-0 text-ok" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <polyline points="20 6 9 17 4 12" />
                      </svg>
                      Đã đồng ý chính sách ghi âm và hình ảnh.{" "}
                      <button
                        type="button"
                        className="text-blue underline hover:no-underline"
                        onClick={() => setConsentGiven(false)}
                      >
                        Xem lại
                      </button>
                    </p>
                  </div>
                )}

                {/* STT status — chỉ hiện khi chưa sẵn sàng */}
                {!sttReady && (
                  <div className="call-entry-service border-t border-line-soft px-5 py-3" role="status">
                    <p className="flex items-center gap-2 text-[13px] font-medium text-ink">
                      <Loader2 className="h-4 w-4 motion-safe:animate-spin" aria-hidden="true" />
                      {sttStatus?.label ?? "Đang kiểm tra kết nối cuộc gọi…"}
                    </p>
                    {sttStatus?.message && <p className="mt-1 text-[12px] text-muted">{sttStatus.message}</p>}
                  </div>
                )}

                {/* Fallback when no project or persona */}
                {(!projectId || !activePersona) && (
                  <div className="border-t border-line-soft px-5 py-3">
                    <p className="text-[13.5px] leading-[1.5] text-flag">
                      Chưa có dự án hoặc chân dung khách.{" "}
                      <Link href="/trainee/phong-luyen?mode=setup" className="text-blue underline">Chọn ở Thiết lập</Link>.
                    </p>
                  </div>
                )}

                {/* Mic denied warning */}
                {mic.state === "denied" && (
                  <div className="border-t border-line-soft px-5 py-3">
                    <p role="alert" className="text-[13px] text-flag">
                      Trình duyệt đang chặn micro. Mở biểu tượng khóa trên thanh địa chỉ và cho phép micro, rồi thử lại.
                    </p>
                  </div>
                )}

                {/* Blocked reasons */}
                {startBlockedReason && (
                  <div className="border-t border-line-soft px-5 py-3">
                    <p id="call-start-blocked" role="status" className="text-[13px] text-flag">
                      {startBlockedReason}
                    </p>
                  </div>
                )}

                {/* Action buttons */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-soft bg-paper px-5 py-4">
                  <button
                    type="button"
                    className="btn btn-secondary rounded-lg border border-line bg-paper px-4 py-2.5 text-[13.5px] font-medium text-ink2 transition-colors hover:border-ink hover:text-ink disabled:opacity-50"
                    disabled={working}
                    onClick={leaveCall}
                  >
                    Hủy
                  </button>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      className="btn btn-secondary rounded-lg border border-line bg-paper px-5 py-2.5 text-[13.5px] font-semibold text-ink transition-colors hover:border-ink hover:text-ink disabled:cursor-not-allowed disabled:opacity-50"
                      onClick={beginAudio}
                      disabled={working || !!callCheckPhase || !!startBlockedReason || !!loadError}
                      aria-describedby={startBlockedReason ? "call-start-blocked" : undefined}
                    >
                      {(working || callCheckPhase) && callCheckType === "audio" ? "Đang mở cuộc gọi…" : "Gọi thường"}
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary rounded-lg bg-blue px-5 py-2.5 text-[13.5px] font-semibold text-white shadow-sm transition-colors hover:bg-blue-hi disabled:cursor-not-allowed disabled:opacity-50"
                      onClick={beginVideo}
                      disabled={working || !!callCheckPhase || !!startBlockedReason || !!loadError || !imageConsent}
                      aria-describedby={startBlockedReason ? "call-start-blocked" : undefined}
                    >
                      {(working || callCheckPhase) && callCheckType === "video" ? "Đang mở cuộc gọi…" : "Gọi video"}
                    </button>
                  </div>
                </div>

                <p className="border-t border-line-soft px-5 py-3 text-[12.5px] text-muted">
                  Trình duyệt sẽ hỏi quyền micro khi bạn bắt đầu. Giữ phím cách hoặc nút “Giữ để nói” để nói với khách.
                </p>
              </section>
            </div>

            {/* CỘT PHẢI: Kiểm tra thiết bị → Mục tiêu → Hướng dẫn */}
            <div className="flex flex-col gap-4">
              {/* Kiểm tra thiết bị */}
              <section className="card overflow-hidden">
                <div className="flex items-center gap-2 border-b border-line-soft px-4.5 py-3">
                  <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-blue" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" />
                    <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
                    <line x1="12" y1="19" x2="12" y2="23" />
                    <line x1="8" y1="23" x2="16" y2="23" />
                  </svg>
                  <span className="text-[13.5px] font-semibold text-ink">Kiểm tra thiết bị</span>
                </div>

                {/* Mic row */}
                <div className="border-b border-line-soft p-4">
                  <label className="flex cursor-pointer items-center justify-between">
                    <span className="text-[13px] font-medium text-ink">Bật micro</span>
                    <input
                      type="checkbox"
                      checked={mic.state === "ok"}
                      disabled={working || mic.state === "denied" || mic.state === "unsupported"}
                      onChange={(e) => {
                        if (e.target.checked) {
                          setMicTestStatus("testing");
                          void mic.start();
                        } else {
                          mic.reset();
                          setMicTestStatus(null);
                        }
                      }}
                      className="h-4 w-4 accent-blue"
                    />
                  </label>
                  {mic.state === "ok" && (
                    <p className="mt-1.5 text-[12px] text-ok">Micro đã sẵn sàng</p>
                  )}
                  {mic.state === "denied" && (
                    <p className="mt-1.5 text-[12px] text-flag">Trình duyệt đang chặn micro</p>
                  )}
                </div>

                {/* Camera preview */}
                <div className="border-b border-line-soft p-4">
                  {cameraPanel(true)}
                </div>

                {/* Checklist sẵn sàng */}
                <ul className="list-none">
                  {READY_CHECKS.map((c) => {
                    const on = ready.includes(c.id);
                    return (
                      <li key={c.id} className="border-t border-line-soft first:border-t-0">
                        <label className="flex cursor-pointer items-center gap-2.5 px-4.5 py-2.5">
                          <input
                            type="checkbox"
                            checked={on}
                            disabled={working}
                            onChange={() => toggleReady(c.id)}
                            className="h-3.5 w-3.5 shrink-0 accent-ink"
                          />
                          <span className={`text-[13px] ${on ? "text-muted line-through" : "text-ink"}`}>
                            {c.label}
                          </span>
                        </label>
                      </li>
                    );
                  })}
                </ul>
              </section>

              {/* Mục tiêu phiên này */}
              <section className="card overflow-hidden">
                <div className="flex items-center gap-2 border-b border-line-soft px-4.5 py-3">
                  <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-blue" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                    <circle cx="12" cy="12" r="10" />
                    <circle cx="12" cy="12" r="6" />
                    <circle cx="12" cy="12" r="2" />
                  </svg>
                  <span className="text-[13.5px] font-semibold text-ink">Mục tiêu phiên này</span>
                </div>
                {sessionGoals}
              </section>

              {/* Cách điều khiển khi gọi */}
              <section className="card overflow-hidden">
                <div className="flex items-center gap-2 border-b border-line-soft px-4.5 py-3">
                  <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-blue" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="2" y="7" width="20" height="14" rx="2" />
                    <path d="M16 3l-4 4-4-4" />
                  </svg>
                  <span className="text-[13.5px] font-semibold text-ink">Cách điều khiển khi gọi</span>
                </div>
                <ol className="flex flex-col gap-0 p-4">
                  {[
                    ['Giữ phím cách', 'Bắt đầu lượt nói. Trên điện thoại giữ nút "Giữ để nói".'],
                    ["Thả phím ra", "Bạn dứt lời, khách bắt đầu trả lời."],
                    ["Cắt lời khách", "Được, nhưng hệ thống ghi lại."],
                    ["Nói quá dài", "Tối đa 60 giây/lượt; thả nút để khách đáp."],
                  ].map(([k, v], idx, arr) => (
                    <li key={k} className={`flex gap-3 ${idx < arr.length - 1 ? "mb-3 border-b border-line-soft pb-3" : ""}`}>
                      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-soft text-[11px] font-bold text-blue">
                        {idx + 1}
                      </span>
                      <span className="min-w-0 text-[13px] leading-[1.55] text-ink">
                        <span className="font-semibold">{k}</span>
                        <span className="text-ink2"> — {v}</span>
                      </span>
                    </li>
                  ))}
                </ol>
              </section>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="call-room-screen" data-call-phase={phase} aria-label="Phòng gọi toàn màn hình">
      {/* Top Header */}
      <header className="call-room-header">
        <div className="call-header-main">
          {phase === "live" ? (
            <button type="button" className="call-back" aria-label="Rời phòng gọi" onClick={() => setExitOpen(true)}><ArrowLeft className="h-4 w-4" /></button>
          ) : (
            <Link href="/trainee/phong-luyen?mode=setup" className="call-back" aria-label="Rời phòng gọi" onClick={(event) => { if (onLeave) { event.preventDefault(); leaveCall(); } }}><ArrowLeft className="h-4 w-4" /></Link>
          )}
          <div className="min-w-0">
            <h1>{phase === "ended" ? "Phiên luyện tập hoàn tất" : callScenario.project}</h1>
            <p>{callScenario.customer} · {initialPracticeMode === "guided" ? "Có trợ giúp" : "Tự lực"}</p>
          </div>
        </div>
        <div className="call-header-status">
          {phase === "live" && <span className="call-recording"><span aria-hidden="true" />{ending ? "Đang lưu" : "REC"}</span>}
          <span className="font-mono tabular-nums">{mmss(snap.elapsed)}</span>
        </div>
      </header>

      {exitOpen && phase === "live" && (
        <div className="call-exit-backdrop">
          <section role="dialog" aria-modal="true" aria-labelledby="call-exit-title" className="call-exit-dialog"
            onKeyDown={(event) => {
              if (event.key === "Escape") setExitOpen(false);
              if (event.key !== "Tab") return;
              const buttons = event.currentTarget.querySelectorAll<HTMLButtonElement>("button:not([disabled])");
              const first = buttons[0], last = buttons[buttons.length - 1];
              if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
              else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
            }}>
            <h2 id="call-exit-title" className="text-lg font-semibold">Kết thúc cuộc gọi?</h2>
            <p className="mt-2 text-sm text-ink2">Phiên và bản ghi sẽ được lưu trước khi bạn rời phòng gọi.</p>
            <div className="mt-5 flex flex-wrap justify-end gap-2">
              <button type="button" autoFocus className="btn btn-secondary" onClick={() => setExitOpen(false)}>Tiếp tục gọi</button>
              <button type="button" className="btn btn-primary" disabled={working || ending} onClick={() => { setExitOpen(false); void hangUp(); }}>Kết thúc và lưu phiên</button>
            </div>
          </section>
        </div>
      )}

      <div className="call-room-body">
        {(loadError || error) && (
          <div role="alert" className="card mb-4 border-flag-edge bg-paper px-4.5 py-3 text-[13px] text-flag">
            {error || loadError}
            {phase === "live" && unspokenCustomer && (
              <button
                type="button"
                disabled={working || ending}
                onClick={() => {
                  setError("");
                  void speakCustomer(unspokenCustomer, femaleRef.current, true);
                }}
                className="ml-3 rounded border border-line px-3 py-1.5 font-semibold text-ink transition-colors hover:bg-mist disabled:opacity-50"
              >
                Nghe lại lời khách
              </button>
            )}
            {pendingRef.current && (
              <button
                type="button"
                disabled={working || ending}
                onClick={() => {
                  if (pendingRef.current?.text) { void processPendingTurn(); return; }
                  pendingRef.current = null;
                  discardVision();
                  setError(""); setRecordAgain(true);
                  mRef.current.mode = "idle"; mRef.current.silence = 0;
                  setSnap({ ...mRef.current });
                }}
                className="ml-3 rounded border border-line px-3 py-1.5 font-semibold text-ink transition-colors hover:bg-mist disabled:opacity-50"
              >
                {pendingRef.current.text ? "Thử lại lượt nói" : "Nói lại câu này"}
              </button>
            )}
            {pendingRef.current && !pendingRef.current.text && (
              <button type="button" disabled={working || ending} onClick={() => void processPendingTurn()}
                className="ml-3 rounded border border-line px-3 py-1.5 font-semibold text-ink transition-colors hover:bg-mist disabled:opacity-50">
                Nhận dạng lại bản thu
              </button>
            )}
          </div>
        )}
        {recordAgain && phase === "live" && (
          <p role="status" className="mx-4 mt-3 rounded-xl border border-blue-edge bg-blue-soft px-4 py-3 text-[13px] text-ink">
            Sẵn sàng thu câu mới. {pushToTalk ? "Giữ nút nói hoặc phím cách, rồi thả ra khi nói xong." : "Bấm nút nói để bắt đầu, bấm lần nữa khi nói xong."}
          </p>
        )}

        {/* ========== ĐANG GỌI (LIVE PHASE) ========== */}
        {phase === "live" && (
          <div className="call-live-body">
            {/* Layout Sân khấu & Transcript & Pocket */}
            <div className={`call-meeting-layout ${transcriptOpen ? "" : "call-transcript-hidden"} ${pocketShown ? "call-pocket-open" : ""}`}>
              {/* Sân khấu chính */}
              <section className="call-stage" aria-label="Sân khấu cuộc gọi">


                {/* Màn hình chính: khách AI full-width + PiP self-cam góc phải dưới */}
                <div className="call-video-main relative w-full overflow-hidden bg-slab">
                  <figure className={`call-video-tile relative ring-2 transition-shadow ${snap.mode === "customer" ? "ring-ok" : "ring-transparent"}`}>
                    {enableCamera ? (
                      <CustomerFace face={face} className="w-full" />
                    ) : (
                      <div className="absolute inset-0 flex flex-col items-center justify-center bg-[#1a1f2e]">
                        {/* Avatar khách + vòng sóng — wrapper relative để ping căn giữa đúng avatar */}
                        <span className="relative flex items-center justify-center" style={{ width: 160, height: 160 }}>
                          {snap.mode === "customer" && (
                            <>
                              <span className="absolute inset-0 animate-[ping_1.4s_ease-out_infinite] rounded-full bg-ok/15" />
                              <span style={{ inset: 16 }} className="absolute animate-[ping_1.4s_ease-out_0.35s_infinite] rounded-full bg-ok/20" />
                              <span style={{ inset: 28 }} className="absolute animate-[ping_1.4s_ease-out_0.7s_infinite] rounded-full bg-ok/25" />
                            </>
                          )}
                          <span style={{ width: 96, height: 96 }} className={`relative z-10 flex shrink-0 items-center justify-center rounded-full text-[38px] font-bold shadow-lg transition-all duration-300 ${snap.mode === "customer" ? "bg-ok text-white scale-110" : "bg-[#2c3550] text-[#8899cc]"}`}>
                            {callScenario.customer.charAt(0)}
                          </span>
                        </span>
                        <p className="mt-3 text-[14px] font-semibold text-white/80">{callScenario.customer}</p>
                      </div>
                    )}
                    <figcaption className="call-participant-label absolute bottom-2 left-2 flex max-w-[calc(100%-10rem)] items-center gap-1.5 truncate rounded-md bg-slab/80 px-2 py-1 text-[12px] font-semibold text-slab-ink">
                      {callScenario.customer} <span className="font-normal opacity-70">Khách AI</span>
                    </figcaption>
                  </figure>
                  {/* PiP: góc phải dưới — camera (gọi video) hoặc avatar (gọi thường) */}
                  <figure className={`call-video-pip absolute bottom-3 right-3 overflow-hidden rounded-xl shadow-lg ring-2 transition-shadow ${snap.mode === "you" ? "ring-blue" : "ring-transparent"} ${enableCamera ? "w-36 bg-slab" : "w-auto bg-[#1a1f2e]/90 backdrop-blur-sm"}`}>
                    {enableCamera ? (
                      camStream ? (
                        <video
                          ref={selfVideoRef}
                          autoPlay
                          muted
                          playsInline
                          aria-label="Camera của bạn"
                          className="aspect-video w-full -scale-x-100 object-cover"
                        />
                      ) : (
                        <div className="call-camera-off grid aspect-video place-items-center bg-slab/60 text-center">
                          <span className="call-self-avatar grid h-8 w-8 place-items-center rounded-full bg-paper text-[11px] font-semibold text-ink">Bạn</span>
                          <p className="text-[10px] text-muted">
                            {!cameraError ? "Đang mở…" : "Camera đang tắt"}
                          </p>
                        </div>
                      )
                    ) : (
                      <div className="flex items-center gap-2.5 px-3 py-2.5">
                        <span className="relative flex items-center justify-center" style={{ width: 40, height: 40 }}>
                          {snap.mode === "you" && (() => {
                            const avg = mic.bands.reduce((s, v) => s + v, 0) / (mic.bands.length || 1);
                            const scale = 1 + Math.min(avg * 2.5, 0.8);
                            return <span className="absolute inset-0 rounded-full bg-blue/25 transition-transform duration-75" style={{ transform: `scale(${scale})` }} />;
                          })()}
                          <span className={`relative z-10 flex h-9 w-9 items-center justify-center rounded-full text-[12px] font-bold transition-colors ${snap.mode === "you" ? "bg-blue text-white" : "bg-white/15 text-white/70"}`}>
                            {userName?.charAt(0) ?? "B"}
                          </span>
                        </span>
                        <span className="text-[11px] font-semibold text-white/80">Bạn</span>
                      </div>
                    )}
                    {enableCamera && (
                      <figcaption className="call-participant-label absolute bottom-1 left-1.5 flex items-center gap-1 rounded bg-slab/80 px-1.5 py-0.5 text-[10px] font-semibold text-slab-ink">
                        Bạn {mic.muted && <MicOff className="h-3 w-3 text-flag" aria-label="Micro đang tắt" />}
                      </figcaption>
                    )}
                  </figure>
                </div>

                {enableCamera && cameraError && <p role="status" className="px-4.5 py-2 text-[12px] text-flag">{cameraError}</p>}
                <div className="call-speaking-status flex items-center justify-center border-t border-line-soft bg-paper px-4.5 py-2.5" role="status">
                  <span className="text-[13px] font-medium text-ink2">{statusText}</span>
                </div>

                {/* Toolbar điều khiển */}

              </section>

              {/* Cột phải: Transcript bên phải */}
              <div className="call-side-stack">
              <aside
                className="call-transcript-panel"
                aria-label="Transcript bên phải"
                hidden={!transcriptOpen}
              >
                <div className="call-panel-heading flex items-center justify-between border-b border-line-soft px-4.5 py-3">
                  <div>
                    <h2 className="text-[13.5px] font-bold text-ink">Bản ghi cuộc gọi</h2>
                    <p className="text-[11.5px] text-muted">Transcript · {lines.filter((l) => l.who === "you" || l.who === "customer").length} lượt</p>
                  </div>
                  <button
                    type="button"
                    className="call-panel-close text-muted hover:text-ink"
                    aria-label="Ẩn transcript"
                    onClick={() => setTranscriptOpen(false)}
                  >
                    ×
                  </button>
                </div>

                <div
                  className="call-transcript-content"
                  aria-live="polite"
                  aria-label="Bản ghi cuộc gọi"
                >
                  {lines.length === 0 && (
                    <p className="py-8 text-center text-[13px] text-muted">
                      Bạn hãy chào và mở đầu cuộc tư vấn.
                    </p>
                  )}

                  {lines.map((l, i) => (
                    <div key={i} className="flex gap-3">
                      <span className="mt-0.5 shrink-0 font-mono text-[11px] tabular-nums text-muted">{mmss(l.at)}</span>
                      {l.who === "customer" ? (
                        <div className="min-w-0 flex-1">
                          <div className="flex min-w-0 items-start justify-between gap-2">
                            <p className="min-w-0 text-[13px] leading-[1.55] text-ink">
                              <span className="mr-1.5 font-mono text-[11px] font-bold text-ink">KHÁCH</span>
                              {l.text}
                              {l.cut && <span className="ml-1.5 font-mono text-[11px] text-flag">— bạn cắt lời</span>}
                            </p>
                            <button
                              type="button"
                              onClick={() => speakCustomer(l.text, femaleRef.current)}
                              title="Nghe lại câu này"
                              disabled={working || ending || snap.mode === "you" || !!pendingRef.current}
                              className="shrink-0 rounded p-1 text-muted transition-colors hover:bg-mist hover:text-ink"
                            >
                              <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                                <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
                                <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
                              </svg>
                            </button>
                          </div>
                          <CoachFeedback grade={l.coach_grade} />
                        </div>
                      ) : l.who === "you" ? (
                        <div className="min-w-0 flex-1">
                          <p className="text-[13px] leading-[1.55] text-ink2">
                            <span className="mr-1.5 font-mono text-[11px] font-bold text-ink">BẠN</span>
                            <span className="tabular-nums">— {secLabel(l.ms)}</span>
                          </p>
                          {l.sttStatus === "transcribing" && (
                            <p className="mt-1 flex items-center gap-1.5 font-mono text-[11px] text-ink animate-pulse">
                              <span>Đang nhận diện giọng nói…</span>
                            </p>
                          )}
                          {l.text && (
                            <div className="mt-1 rounded-lg border border-line bg-paper px-2.5 py-1.5 text-[13px] font-medium text-ink">
                              “{l.text}”
                            </div>
                          )}
                          {l.audioError && <p className="mt-1 font-mono text-[11px] text-flag">{l.audioError}</p>}
                        </div>
                      ) : l.who === "vision" ? (
                        <div className="min-w-0 text-[12px] leading-[1.5] text-ink2">
                          <p className="font-semibold text-blue">
                            Khuôn mặt · lượt {l.turn}
                            {l.meta && ` · ${l.meta}`}
                          </p>
                          <p>{l.summary}</p>
                        </div>
                      ) : (
                        <p className="min-w-0 rounded border-l-2 border-ink bg-mist/30 pl-2.5 text-[12.5px] leading-[1.5] text-ink2">
                          <span className="mr-1.5 font-mono text-[11px] font-bold text-ink">GHI CHÚ</span>
                          {l.text}
                        </p>
                      )}
                    </div>
                  ))}
                  <div ref={endRef} />
                </div>

              </aside>
                <section className="call-support-panel" aria-label="Mục tiêu và tài liệu">
                  <div className="call-panel-heading"><div><h2>{pocketShown ? "Tài liệu hỗ trợ" : "Mục tiêu phiên này"}</h2><p>Đối chiếu tài liệu và chấm điểm sau cuộc gọi.</p></div></div>
                  <div className="call-reference-content">
                    {hint && showHint && (
                      <aside className="call-coach-hint" role="status" aria-label="Gợi ý cho Sale">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[12px] font-semibold text-blue">Gợi ý từ huấn luyện viên</span>
                          <Badge tone="blue">Cấp {hint.level}</Badge>
                        </div>
                        <p className="mt-2 font-semibold">{hint.title}</p>
                        <p className="mt-1 text-ink2">{hint.text}</p>
                      </aside>
                    )}
                    {pocketShown ? (
                      <PreCallBriefing target={briefingTarget} variant="pocket" onClose={() => setPocketOpen(false)} />
                    ) : sessionGoals}
                  </div>
                </section>
              </div>
            </div>
                <footer className="call-toolbar" aria-label="Điều khiển cuộc gọi">
                  {/* Trái: Mic / Camera / Pocket / Transcript */}
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={mic.toggleMute}
                      disabled={mic.state !== "ok" || ending || snap.mode === "you"}
                      aria-pressed={mic.muted}
                      aria-label={mic.muted ? "Bật lại micro" : "Tắt micro"}
                      title={mic.muted ? "Bật lại micro" : "Tắt micro"}
                      className={`rounded-lg border p-2 transition-colors ${mic.muted ? "border-flag-edge bg-flag-soft text-flag" : "border-line bg-paper text-ink hover:bg-mist"}`}
                    >
                      {mic.muted ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                    </button>
                    {enableCamera && (
                      <button
                        type="button"
                        onClick={() => {
                          setEnableCamera(false);
                          try { window.localStorage.setItem("dealmind.call.camera", "0"); } catch {}
                        }}
                        disabled={working || ending || snap.mode === "you"}
                        aria-label="Tắt camera"
                        title="Tắt camera"
                        className="rounded-lg border border-blue-edge bg-blue-soft p-2 text-blue transition-colors hover:bg-blue/10"
                      >
                        <Video className="h-4 w-4" />
                      </button>
                    )}
                    {guided && briefingStatus === "available" && (
                      <button
                        type="button"
                        onClick={() => setPocketOpen((open) => !open)}
                        aria-pressed={pocketOpen}
                        aria-label="Tờ phao"
                        title="Ghim tờ phao bên cạnh"
                        className={`rounded-lg border px-2.5 py-1.5 text-[12px] font-semibold transition-colors ${pocketOpen ? "border-blue-edge bg-blue-soft text-blue" : "border-line bg-paper text-ink hover:bg-mist"}`}
                      >
                        Tờ phao
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setTranscriptOpen((open) => !open)}
                      aria-label={transcriptOpen ? "Ẩn transcript" : "Hiện transcript"}
                      className={`rounded-lg border px-2.5 py-1.5 text-[12px] font-semibold transition-colors ${transcriptOpen ? "border-line bg-mist text-ink" : "border-line bg-paper text-muted hover:text-ink"}`}
                    >
                      {transcriptOpen ? "Ẩn transcript" : "Transcript"}
                    </button>
                  </div>

                  {/* Giữa: Push-to-talk nổi bật */}
                  <button
                    type="button"
                    onPointerDown={
                      pushToTalk
                        ? (e) => { e.currentTarget.setPointerCapture(e.pointerId); startYourTurn(); }
                        : undefined
                    }
                    onPointerUp={pushToTalk ? stopYourTurn : undefined}
                    onPointerCancel={pushToTalk ? stopYourTurn : undefined}
                    onClick={
                      pushToTalk
                        ? undefined
                        : () => (snap.mode === "you" ? stopYourTurn() : startYourTurn())
                    }
                    disabled={mic.muted || working || ending || snap.done || !!pendingRef.current}
                    className={`call-talk inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-[13.5px] font-bold shadow-sm transition-colors ${
                      snap.mode === "you"
                        ? "bg-blue text-white ring-2 ring-blue/30 scale-105"
                        : "bg-blue text-white hover:bg-blue-hi disabled:opacity-40"
                    }`}
                  >
                    <Mic className="h-4 w-4" aria-hidden="true" />
                    {snap.mode === "you" ? (pushToTalk ? "Thả ra để khách trả lời" : "Bấm để dứt lời") : mic.muted ? "Mic đang tắt" : pushToTalk ? "Giữ để nói" : "Bấm để nói"}
                  </button>

                  {/* Phải: Kết thúc */}
                  <div className="flex justify-end">
                    <button
                      type="button"
                      onClick={() => void hangUp()}
                      disabled={working || ending}
                      className="flex items-center gap-2 rounded-xl border border-flag-edge bg-flag-soft px-4 py-2 text-[13px] font-semibold text-flag transition-colors hover:bg-flag hover:text-white disabled:opacity-50"
                    >
                      <PhoneOff className="h-4 w-4" aria-hidden="true" />
                      {ending ? "Đang lưu…" : "Kết thúc"}
                    </button>
                  </div>
                </footer>
          </div>
        )}

        {/* ========== KẾT THÚC (ENDED PHASE) ========== */}
        {phase === "ended" && (
          <div className="call-summary mx-auto max-w-4xl">
            {scoreError && (
              <div className="mb-4 rounded-xl border border-flag-edge bg-flag-soft p-4 text-[13px]">
                <p role="alert" className="text-flag">
                  {scoreError === "scoring_error"
                    ? "Phiên đã lưu nhưng chấm điểm chưa thành công. Bạn vẫn có thể xem lại bản ghi hoặc thử lại sau."
                    : scoreError}
                </p>
                <button
                  type="button"
                  disabled={ending}
                  className="mt-2 font-semibold text-blue underline"
                  onClick={() => void hangUp()}
                >
                  Thử chấm lại
                </button>
              </div>
            )}

            {customerEndReason && (
              <div role="status" className="mb-4 rounded-xl border border-flag-edge bg-flag-soft px-5 py-4 text-ink">
                <p className="font-semibold text-flag">Khách đã cúp máy</p>
                <p className="mt-1 text-[13px] text-ink2">
                  {customerEndReason === "abuse"
                    ? "Khách dừng cuộc gọi vì bị xúc phạm hoặc đe doạ."
                    : "Khách không hài lòng với tư vấn và không muốn tiếp tục."}{" "}
                  Hội thoại đã lưu để chấm điểm.
                </p>
              </div>
            )}

            {/* Hero */}
            <div className="mb-6 flex flex-col items-center py-8 text-center">
              <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-ok-soft">
                <svg viewBox="0 0 24 24" className="h-7 w-7 text-ok" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                  <polyline points="22 4 12 14.01 9 11.01" />
                </svg>
              </div>
              <p className="mt-1 text-[13.5px] text-muted">
                Phiên luyện tập đã hoàn thành. Hệ thống đang đối chiếu tài liệu và chấm điểm.
              </p>
              <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
                <Badge tone="muted">Thời lượng: {mmss(snap.elapsed)}</Badge>
                <Badge tone="blue">{callScenario.project}</Badge>
                {activePersona && <Badge tone={DIFFICULTY[activePersona.difficulty].tone}>{callScenario.customer}</Badge>}
              </div>
            </div>

            {/* Metrics */}
            <ConnectedStatGrid cols={4}>
              <StatCell label="Lượt của bạn" value={String(turnCounterRef.current)} hint="Số lần bạn lên tiếng trong cuộc gọi" />
              <StatCell label="Tỷ lệ nói" value={`${talkRatio}%`} hint="Thời gian bạn nói / tổng cuộc gọi" />
              <StatCell
                label="Cắt lời khách"
                value={String(snap.custCut ?? 0)}
                hint="Số lần bạn ngắt lời khách"
                tone={(snap.custCut ?? 0) > 0 ? "warn" : "good"}
              />
              <StatCell
                label="Khoảng lặng dài"
                value={String(snap.deadAir ?? 0)}
                hint={`Số lần im lặng > ${DEAD_AIR_MS / 1000}s`}
                tone={(snap.deadAir ?? 0) > 0 ? "warn" : "good"}
              />
            </ConnectedStatGrid>

            {/* Actions */}
            <div className="mt-5 flex flex-wrap items-center gap-3">
              {sessionId && (
                <Link href={`/trainee/bao-cao?session=${sessionId}`} className="btn btn-primary">
                  Xem báo cáo chi tiết
                </Link>
              )}
              <Link href="/trainee/phong-goi" className="btn btn-secondary">
                Gọi lại phiên mới
              </Link>
              <Link
                href="/trainee/lich-su"
                className="text-[13.5px] font-medium text-muted transition-colors hover:text-ink"
              >
                Xem lịch sử luyện
              </Link>
            </div>

            {/* Transcript review */}
            <section className="mt-4 card overflow-hidden">
              <div className="border-b border-line-soft px-5 py-3.5">
                <h2 className="text-[14px] font-bold text-ink">Bản ghi cuộc gọi</h2>
                <p className="text-[12px] text-muted">{lines.filter(l => l.who === "you" || l.who === "customer").length} lượt</p>
              </div>
              <ul className="list-none divide-y divide-line-soft">
                {lines.map((l, i) => (
                  <li key={i} className="flex gap-3 px-5 py-3">
                    <span className="mt-0.5 shrink-0 font-mono text-[11px] tabular-nums text-muted">{mmss(l.at)}</span>
                    {l.who === "customer" ? (
                      <div className="min-w-0 flex-1">
                        <div className="flex min-w-0 items-start justify-between gap-2">
                          <p className="min-w-0 text-[13px] leading-[1.55] text-ink">
                            <span className="mr-1.5 inline-flex items-center rounded-md bg-ok-soft px-1.5 py-0.5 text-[10px] font-semibold text-ok">Khách</span>
                            {l.text}
                            {l.cut && <span className="ml-1.5 inline-flex items-center rounded-md bg-flag-soft px-1.5 py-0.5 text-[10px] font-semibold text-flag">cắt lời</span>}
                          </p>
                          <button
                            type="button"
                            onClick={() => speakCustomer(l.text, femaleRef.current)}
                            title="Nghe lại câu này"
                            className="shrink-0 rounded p-1 text-muted transition-colors hover:bg-mist hover:text-ink"
                          >
                            <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                              <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
                              <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
                              <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
                            </svg>
                          </button>
                        </div>
                        <CoachFeedback grade={l.coach_grade} />
                      </div>
                    ) : l.who === "you" ? (
                      <div className="min-w-0 flex-1 text-[13px] leading-[1.55]">
                        <span className="mr-1.5 inline-flex items-center rounded-md bg-blue-soft px-1.5 py-0.5 text-[10px] font-semibold text-blue">Bạn</span>
                        <span className="text-muted">nói {secLabel(l.ms)}</span>
                        {l.text && <p className="mt-1 text-ink">{l.text}</p>}
                      </div>
                    ) : l.who === "vision" ? (
                      <div className="min-w-0 text-[12px] leading-[1.5] text-ink2">
                        <p className="font-semibold text-blue">
                          Khuôn mặt · lượt {l.turn}
                          {l.meta && ` · ${l.meta}`}
                        </p>
                        <p>{l.summary}</p>
                      </div>
                    ) : (
                      <p className="min-w-0 rounded border-l-2 border-ink2/20 bg-mist/30 pl-2.5 text-[12.5px] leading-[1.5] text-ink2">
                        {l.text}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
