"use client";

import { useEffect, useRef, useState, useTransition } from "react";
import PageShell from "../PageShell";
import { Badge, EmptyState, Meter } from "../kit";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  CheckField,
  Dialog,
  Feedback,
  Flash,
  HINT,
  INPUT,
  LABEL,
  LoadError,
  SelectField,
  TextAreaField,
  TextField,
} from "./form";
import { activateRubric, deleteRubric, saveRubric } from "@/app/actions/admin";
import {
  DEFAULT_RUBRIC,
  formatDateTime,
  rubricName,
  type AdminRubricState,
  type RubricAxis,
  type RubricDetail,
  type RubricInput,
  type RubricVersion,
  type RubricTrial,
  type RubricTrialSession,
} from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";
import { scoreText } from "@/lib/axes";

const SMALL = `${INPUT} py-1.5 text-[14px]`;

type ExcelSheet = {
  name: string;
  rows: number;
  columns: number;
  formula_count: number;
  hidden: boolean;
};

export function ImportProgress({ filename, phase }: {
  filename: string;
  phase: "sheets" | "rubric";
}) {
  const message = phase === "sheets"
    ? "Đang tải tài liệu và đọc danh sách tab…"
    : "Đang đọc tài liệu và tạo bản đề xuất rubric…";
  return (
    <section role="status" aria-live="polite" aria-busy="true"
      className="mb-5 rounded-xl border border-blue-edge bg-blue-soft p-4">
      <p className="font-semibold text-ink">{message}</p>
      <p className={`mt-1 break-words ${HINT}`}>{filename}</p>
      <div role="progressbar" aria-label="Tiến trình nhập tài liệu" aria-valuetext={message}
        className="mt-3 h-2 w-full overflow-hidden rounded-full bg-blue-edge">
        <div aria-hidden="true"
          className="h-full w-full rounded-full bg-blue animate-loading-bar motion-reduce:!animate-none motion-reduce:!transform-none motion-reduce:w-1/3" />
      </div>
    </section>
  );
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/admin-rubric/${path}`, {
    ...init,
    cache: "no-store",
  }).catch(() => {
    throw new Error("Không kết nối được máy chủ. Hãy thử lại.");
  });
  const data = await res.json().catch(() => null);
  if (!res.ok)
    throw Object.assign(
      new Error(
        typeof data?.detail === "string"
          ? data.detail
          : "Dữ liệu chưa hợp lệ; kiểm tra lại các ô đã nhập.",
      ),
      { status: res.status },
    );
  if (data === null)
    throw new Error("Máy chủ trả dữ liệu chưa đầy đủ. Hãy thử lại.");
  return data as T;
}

function SourceNotes({ source }: { source: RubricInput["source"] }) {
  if (!source) return null;
  return (
    <details className="mb-5 overflow-hidden rounded-xl border border-line bg-paper">
      <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3 text-[13px] [&::-webkit-details-marker]:hidden">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-soft text-[10px] font-semibold text-blue" aria-hidden="true">{source.filename.split(".").pop()?.toUpperCase().slice(0, 4)}</span>
        <span className="min-w-0 flex-1">
          <span className="block truncate font-medium text-ink" title={source.filename}>{source.filename}</span>
          <span className="mt-0.5 block text-[12px] text-muted">Đề xuất AI · cần đối chiếu trước khi áp dụng</span>
        </span>
        <span className="shrink-0 text-[12px] font-medium text-blue">{source.warnings.length} lưu ý · Xem</span>
      </summary>
      <div className="space-y-3 border-t border-line px-4 py-3 text-[13px] leading-relaxed text-ink2">
        {!!source.warnings.length && <ul className="list-disc space-y-1.5 pl-4">
          {source.warnings.map((w, i) => <li key={i}>{w}</li>)}
        </ul>}
        {!!source.excluded_metrics.length && <div>
          <p className="font-medium text-ink">Chưa đưa vào chấm hội thoại</p>
          <ul className="mt-1 list-disc space-y-1 pl-4">{source.excluded_metrics.map((m, i) => <li key={i}>{m}</li>)}</ul>
        </div>}
        <details>
          <summary className="cursor-pointer font-medium text-blue">Đối chiếu văn bản nguồn</summary>
          <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-mist p-3 font-sans text-[12px]">{source.content}</pre>
        </details>
      </div>
    </details>
  );
}

export function TrialResult({
  result,
  axes,
}: {
  result: RubricTrial;
  axes: RubricAxis[];
}) {
  return (
    <section
      aria-label="Kết quả chấm thử"
      className="rounded-xl border border-blue-edge bg-mist p-4"
    >
      <h3 className="text-[14px] font-bold">
        Chấm thử phiên #{result.session_id}: {result.total}/
        {result.total_scale ?? 100}
      </h3>
      <p className={HINT}>
        Ngưỡng đạt {result.pass_mark} ·{" "}
        {result.total >= result.pass_mark ? "Đạt" : "Chưa đạt"} · Độ tin cậy{" "}
        {{ high: "cao", medium: "vừa", low: "thấp" }[result.confidence]}.
      </p>
      <p className={HINT}>
        Điểm AI đã lưu (quy đổi /100): {result.original_total ?? "chưa có"}. Kết
        quả thử chưa lưu vào phiên. Có thể dùng rubric khác nên điểm không so
        sánh trực tiếp.
      </p>
      <p className={HINT}>
        {result.info_errors} lỗi thông tin có bằng chứng · trừ {result.penalty}{" "}
        điểm tổng. Tiêu chí chưa đủ cơ sở được loại khỏi mẫu số; tổng tính trên
        trọng số đã đánh giá.
      </p>
      {result.axes.map((a) => (
        <div key={a.axis_key} className="mt-4 border-t border-line pt-3">
          <b>
            {axes.find((x) => x.axis_key === a.axis_key)?.label}:{" "}
            {scoreText(
              a.score,
              axes.find((x) => x.axis_key === a.axis_key) ?? {},
            )}
          </b>
          {a.not_assessed_reason && (
            <p className={HINT}>{a.not_assessed_reason}</p>
          )}
          {a.evidence.map((e, i) => (
            <div key={i} className="mt-2 text-[16px] text-ink2">
              <blockquote className="border-l-2 border-blue-edge pl-3">
                Lượt {e.turn_no}: “{e.quote}”
              </blockquote>
              <p className="mt-1">{e.note}</p>
              {e.rewrite && <p className={HINT}>Gợi ý: {e.rewrite}</p>}
            </div>
          ))}
        </div>
      ))}
      {result.flags.map((f, i) => (
        <p key={i} className="mt-2 text-[16px] text-flag">
          Cần Lead xem: lượt {f.turn_no}, “{f.quote}” — {f.note}
        </p>
      ))}
    </section>
  );
}

export function EditorDialog({
  initial,
  onClose,
  onDone,
}: {
  initial: RubricInput;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [passMark, setPassMark] = useState(String(initial.pass_mark));
  const [totalScale, setTotalScale] = useState(
    String(initial.total_scale ?? 100),
  );
  const [axes, setAxes] = useState<RubricAxis[]>(() =>
    structuredClone(
      initial.axes.map((a) => ({
        ...a,
        bands: a.bands.length
          ? a.bands
          : (DEFAULT_RUBRIC.axes.find((d) => d.axis_key === a.axis_key)
            ?.bands ?? []),
      })),
    ),
  );
  const supported = initial.penalties.find(
    (p) => p.rule === "Nói sai thông tin dự án",
  );
  const [penaltyOn, setPenaltyOn] = useState(!!supported);
  const [penalty, setPenalty] = useState(
    supported?.effect.match(/[−–-](\d+)/)?.[1] ?? "15",
  );
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  const [sessions, setSessions] = useState<RubricTrialSession[] | null>(null);
  const [sessionError, setSessionError] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [trial, setTrial] = useState<RubricTrial | null>(null);
  const form = useRef<HTMLFormElement>(null);
  const total = axes.reduce((n, a) => n + a.weight, 0);
  const setAxis = (i: number, patch: Partial<RubricAxis>) => {
    setTrial(null);
    setAxes((prev) => prev.map((a, j) => (j === i ? { ...a, ...patch } : a)));
  };

  useEffect(() => {
    let alive = true;
    request<RubricTrialSession[]>("sessions")
      .then((rows) => {
        if (alive) {
          setSessions(rows);
          setSessionId(String(rows[0]?.id ?? ""));
        }
      })
      .catch(() => {
        if (alive)
          setSessionError(
            "Không tải được phiên để chấm thử. Đóng và mở lại để thử lại.",
          );
      });
    return () => {
      alive = false;
    };
  }, []);

  const [name, setName] = useState(() => rubricName(initial));
  const input = (): RubricInput => ({
    name: name.trim(),
    pass_mark: Number(passMark),
    total_scale: Number(totalScale),
    axes: axes.map((a) => ({
      ...a,
      label: a.label.trim(),
      description: a.description.trim(),
      criteria: a.criteria ?? [],
    })),
    penalties: penaltyOn
      ? [
        {
          rule: "Nói sai thông tin dự án",
          effect: `−${Number(penalty)} điểm tổng`,
          note: "Mỗi lỗi INCORRECT có trích dẫn tài liệu đã kiểm chứng.",
        },
      ]
      : [],
    source: initial.source ?? null,
  });

  return (
    <Dialog title="Soạn khung đánh giá" onClose={onClose} full>
      <form
        ref={form}
        className="flex min-h-0 flex-1 flex-col"
        onInvalidCapture={(e) => {
          let details = (e.target as HTMLElement).closest("details");
          while (details) {
            details.open = true;
            details = details.parentElement?.closest("details") ?? null;
          }
        }}
        onChange={() => setTrial(null)}
        onSubmit={(e) => {
          e.preventDefault();
          start(async () => {
            const r = await saveRubric(input()).catch((): ActionResult => ({
              ok: false,
              error: "Chưa xác nhận được việc lưu. Tải lại lịch sử để kiểm tra trước khi gửi lại.",
            }));
            setResult(r);
            if (r.ok)
              onDone(
                "Đã lưu bản nháp mới. Rubric đang dùng chưa thay đổi; xem lại rồi bấm Áp dụng.",
              );
          });
        }}
      >
        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-6">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <p className="text-[13px] text-muted">Chọn tiêu chí để chỉnh nội dung, trọng số và thang điểm.</p>
            <span className="font-mono text-[12px] text-muted">{axes.length}/30 tiêu chí</span>
          </div>
          <SourceNotes source={initial.source} />
          <div className="mb-5">
            <TextField label="Tên khung đánh giá" required maxLength={160} value={name}
              disabled={pending} onChange={(e) => setName(e.target.value)} />
          </div>
          <fieldset disabled={pending} className="grid min-w-0 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
            <section className="min-w-0 space-y-3" aria-label="Danh sách tiêu chí">
              <h2 className="mb-3 text-[14px] font-semibold text-ink">Tiêu chí đánh giá</h2>
              {axes.map((a, i) => (
                <details key={a.axis_key} ref={(element) => { if (element && !a.label) element.open = true; }} className="group min-w-0 overflow-hidden rounded-xl border border-line bg-paper">
                  <summary className="flex cursor-pointer list-none items-center gap-3 px-4 py-3.5 text-[14px] hover:bg-mist [&::-webkit-details-marker]:hidden">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-mist font-mono text-[12px] text-muted">{String(i + 1).padStart(2, "0")}</span>
                    <span className="min-w-0 flex-1 truncate font-medium text-ink">{a.label || "Tiêu chí mới"}</span>
                    <span className="hidden shrink-0 font-mono text-[12px] text-muted sm:inline">{a.scale_kind === "binary" ? "Đạt / Không đạt" : `${a.scale_min ?? 0}–${a.scale_max ?? 100}`}</span>
                    <span className="w-12 shrink-0 text-right font-mono text-[13px] font-semibold text-blue">{a.weight}%</span>
                    <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-muted transition-transform group-open:rotate-180" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                      <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  </summary>
                  <fieldset aria-label={`Chi tiết tiêu chí ${i + 1}`} className="min-w-0 border-t border-line px-4 py-4">
                    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                      <span className={HINT}>Mã: {a.axis_key}</span>
                      <button
                        type="button"
                        className={BTN_SECONDARY}
                        disabled={axes.length <= 1}
                        onClick={() => {
                          setTrial(null);
                          setAxes((prev) => prev.filter((_, n) => n !== i));
                        }}
                      >
                        Bỏ tiêu chí chấm này
                      </button>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-[1fr_7rem]">
                      <TextField
                        label="Tên tiêu chí chấm"
                        required
                        value={a.label}
                        minLength={2}
                        maxLength={120}
                        onChange={(e) => setAxis(i, { label: e.target.value })}
                      />
                      <TextField
                        label="Trọng số %"
                        type="number"
                        required
                        min={0}
                        max={100}
                        value={String(a.weight)}
                        onChange={(e) =>
                          setAxis(i, { weight: Number(e.target.value) })
                        }
                      />
                    </div>
                    <div className="mt-3 grid gap-3 sm:grid-cols-3">
                      <SelectField
                        label="Loại thang điểm"
                        value={a.scale_kind ?? "numeric"}
                        options={[
                          { value: "numeric", label: "Điểm số nguyên" },
                          { value: "binary", label: "Đạt / Không đạt" },
                        ]}
                        onChange={(kind) =>
                          setAxis(
                            i,
                            kind === "binary"
                              ? {
                                scale_kind: "binary",
                                scale_min: 0,
                                scale_max: 1,
                                bands: [
                                  { range: "0", label: "Không đạt", desc: "" },
                                  { range: "1", label: "Đạt", desc: "" },
                                ],
                              }
                              : { scale_kind: "numeric" },
                          )
                        }
                      />
                      <TextField
                        label="Điểm nhỏ nhất"
                        type="number"
                        required
                        min={0}
                        max={999}
                        disabled={a.scale_kind === "binary"}
                        value={String(a.scale_min ?? 0)}
                        onChange={(e) =>
                          setAxis(i, { scale_min: Number(e.target.value) })
                        }
                      />
                      <TextField
                        label="Điểm lớn nhất"
                        type="number"
                        required
                        min={1}
                        max={1000}
                        disabled={a.scale_kind === "binary"}
                        value={String(a.scale_max ?? 100)}
                        onChange={(e) =>
                          setAxis(i, { scale_max: Number(e.target.value) })
                        }
                      />
                    </div>
                    <p className={`mt-2 ${HINT}`}>
                      Mức điểm bên dưới phải phủ đủ {a.scale_min ?? 0}–
                      {a.scale_max ?? 100}. Có thể nhập một mức như 1 hoặc khoảng như
                      2–5. Khi đổi thang, hãy sửa lại các mức.
                    </p>
                    <div className="mt-3">
                      <TextAreaField
                        label="Tiêu chí này đo gì"
                        required
                        maxLength={4000}
                        value={a.description}
                        onChange={(e) => setAxis(i, { description: e.target.value })}
                      />
                    </div>
                    <details className="mt-4 border-t border-line pt-3">
                      <summary className="cursor-pointer text-[13px] font-semibold text-ink">Hành vi quan sát ({a.criteria?.length ?? 0})</summary>
                      <div className="pt-2">
                        {(a.criteria ?? []).map((c, k) => (
                        <div
                          key={k}
                          className="mt-2 rounded-lg border border-line-soft bg-mist p-3"
                        >
                          <TextField
                            label={`Tiêu chí ${k + 1}`}
                            required
                            minLength={2}
                            maxLength={120}
                            value={c.name}
                            onChange={(e) =>
                              setAxis(i, {
                                criteria: a.criteria!.map((x, n) =>
                                  n === k ? { ...x, name: e.target.value } : x,
                                ),
                              })
                            }
                          />
                          <div className="mt-2">
                            <TextAreaField
                              label="Hành vi / điều kiện đánh giá"
                              required
                              maxLength={4000}
                              value={c.description}
                              onChange={(e) =>
                                setAxis(i, {
                                  criteria: a.criteria!.map((x, n) =>
                                    n === k ? { ...x, description: e.target.value } : x,
                                  ),
                                })
                              }
                            />
                          </div>
                          {c.source_quote ? (
                            <blockquote className="mt-2 border-l-2 border-blue-edge pl-3 text-[12px] text-muted">
                              Nguồn: “{c.source_quote}”
                            </blockquote>
                          ) : (
                            initial.source && (
                              <p className={HINT}>
                                Tiêu chí đề xuất / nhập tay; chưa có trích dẫn nguồn.
                              </p>
                            )
                          )}
                          <button
                            type="button"
                            className={`${BTN_SECONDARY} mt-2`}
                            onClick={() =>
                              setAxis(i, {
                                criteria: a.criteria!.filter((_, n) => n !== k),
                              })
                            }
                          >
                            Bỏ tiêu chí {k + 1}
                          </button>
                        </div>
                      ))}
                        {(a.criteria?.length ?? 0) < 12 && (
                          <button
                            type="button"
                            className={`${BTN_SECONDARY} mt-2`}
                            onClick={() =>
                              setAxis(i, {
                                criteria: [
                                  ...(a.criteria ?? []),
                                  { name: "", description: "", source_quote: "" },
                                ],
                              })
                            }
                          >
                            Thêm tiêu chí
                          </button>
                        )}
                      </div>
                    </details>
                    <details className="mt-3 border-t border-line pt-3">
                      <summary className="cursor-pointer text-[13px] font-semibold text-ink">Mức điểm ({a.bands.length})</summary>
                      <div className="pt-2">
                        {a.bands.map((b, k) => (
                        <div
                          key={k}
                          className="mt-2 grid gap-2 sm:grid-cols-[6rem_7rem_1fr_auto]"
                        >
                          {(["range", "label", "desc"] as const).map((field) => (
                            <input
                              key={field}
                              required
                              aria-label={
                                field === "range"
                                  ? "Khoảng điểm"
                                  : field === "label"
                                    ? "Tên mức"
                                    : "Mô tả mức"
                              }
                              value={b[field]}
                              maxLength={
                                field === "desc" ? 500 : field === "label" ? 40 : 20
                              }
                              onChange={(e) =>
                                setAxis(i, {
                                  bands: a.bands.map((x, n) =>
                                    n === k ? { ...x, [field]: e.target.value } : x,
                                  ),
                                })
                              }
                              className={`${SMALL} min-w-0`}
                            />
                          ))}
                          <button
                            type="button"
                            className={BTN_SECONDARY}
                            aria-label={`Bỏ mức điểm ${k + 1}`}
                            onClick={() =>
                              setAxis(i, { bands: a.bands.filter((_, n) => n !== k) })
                            }
                          >
                            Bỏ
                          </button>
                        </div>
                      ))}
                        {a.bands.length < 20 && (
                          <button
                            type="button"
                            className={`${BTN_SECONDARY} mt-2`}
                            onClick={() =>
                              setAxis(i, {
                                bands: [...a.bands, { range: "", label: "", desc: "" }],
                              })
                            }
                          >
                            Thêm mức điểm
                          </button>
                        )}
                      </div>
                    </details>
                  </fieldset>
                </details>
              ))}
              <button
                type="button"
                className={BTN_SECONDARY}
                disabled={axes.length >= 30}
                onClick={() => {
                  let n = axes.length + 1;
                  while (axes.some((a) => a.axis_key === `criterion_${n}`)) n++;
                  setTrial(null);
                  setAxes((prev) => [
                    ...prev,
                    {
                      axis_key: `criterion_${n}`,
                      label: "",
                      description: "",
                      weight: 0,
                      scale_min: 0,
                      scale_max: 10,
                      scale_kind: "numeric",
                      criteria: [],
                      bands: [],
                    },
                  ]);
                }}
              >
                Thêm tiêu chí chấm riêng
              </button>

            </section>
            <aside className="min-w-0 space-y-4 lg:sticky lg:top-0" aria-label="Thiết lập và kiểm tra">
              <section className="rounded-xl border border-line bg-mist p-4">
                <h2 className="mb-4 text-[14px] font-semibold text-ink">Điểm & ngưỡng đạt</h2>
                <div className="grid items-end gap-4 sm:grid-cols-2">
                  <TextField
                    label="Ngưỡng đạt"
                    type="number"
                    required
                    min={0}
                    max={Number(totalScale)}
                    value={passMark}
                    onChange={(e) => setPassMark(e.target.value)}
                  />
                  <TextField
                    label="Tổng điểm tối đa"
                    type="number"
                    required
                    min={1}
                    max={1000}
                    value={totalScale}
                    onChange={(e) => setTotalScale(e.target.value)}
                  />
                </div>
                <details className="mt-4 border-t border-line pt-3">
                  <summary className="cursor-pointer text-[12px] font-medium text-muted">Cách tính tổng điểm</summary>
                  <p className={`${HINT} mt-2`}>
                    Điểm từng tiêu chí giữ nguyên thang gốc. Tổng = trung bình có trọng
                    số của (điểm − nhỏ nhất) / (lớn nhất − nhỏ nhất) × thang tổng, rồi
                    trừ lỗi thông tin. Ví dụ 1/5 quy đổi 0%, 5/5 là 100%. Thống kê dùng
                    điểm quy đổi /100 và chỉ gộp cùng phiên bản.
                  </p>
                </details>

              </section>
              <details className="overflow-hidden rounded-xl border border-line bg-paper">
                <summary className="cursor-pointer px-4 py-3.5 text-[13px] font-semibold text-ink">Quy tắc trừ điểm</summary>
                <div className="border-t border-line p-4">
                  <CheckField
                    label="Trừ điểm tổng khi nói sai thông tin đã được kiểm chứng"
                    checked={penaltyOn}
                    onChange={setPenaltyOn}
                  />
                  {penaltyOn && (
                    <div className="mt-3">
                      <TextField
                        label="Số điểm trừ cho mỗi lỗi"
                        type="number"
                        required
                        min={0}
                        max={Number(totalScale)}
                        value={penalty}
                        onChange={(e) => setPenalty(e.target.value)}
                      />
                    </div>
                  )}
                  <p className={`mt-2 ${HINT}`}>
                    Chỉ trừ khi fact-check kết luận INCORRECT kèm trích dẫn. NOT_FOUND
                    / UNVERIFIABLE không bị trừ. Hành vi cố điều khiển máy chấm vẫn
                    được gắn cờ cho Lead.
                  </p>
                  {initial.penalties.some(
                    (p) => p.rule !== "Nói sai thông tin dự án",
                  ) && (
                      <p className={`mt-2 ${HINT}`}>
                        Bản cũ có luật văn bản chưa được thực thi; các luật này không
                        chuyển vào bản nháp mới. Chỉ luật trừ điểm thông tin ở trên được
                        áp dụng.
                      </p>
                    )}
                </div>
              </details>
              <details className="overflow-hidden rounded-xl border border-line bg-paper">
                <summary className="cursor-pointer px-4 py-3.5 text-[13px] font-semibold text-ink">Chấm thử hội thoại</summary>
                <div className="space-y-3 border-t border-line p-4">
                  <p className={`mb-3 ${HINT}`}>
                    Dùng AI và hạn mức công ty. Không đổi điểm, phiên bản rubric hoặc
                    hàng đợi duyệt của phiên thật.
                  </p>
                  {sessionError ? (
                    <p role="alert" className={HINT}>
                      {sessionError}
                    </p>
                  ) : sessions === null ? (
                    <p className={HINT}>Đang tải phiên…</p>
                  ) : sessions.length === 0 ? (
                    <p className={HINT}>
                      Chưa có hội thoại hoàn thành để chấm thử. Sale cần luyện và kết
                      thúc một phiên trước.
                    </p>
                  ) : (
                    <>
                      <SelectField
                        label="Phiên để chấm thử (30 phiên gần nhất)"
                        value={sessionId}
                        onChange={setSessionId}
                        options={sessions.map((s) => ({
                          value: String(s.id),
                          label: `#${s.id} · ${s.trainee_name} · ${formatDateTime(s.started_at)}`,
                        }))}
                      />
                      <button
                        type="button"
                        disabled={total !== 100 || !sessionId}
                        className={`${BTN_SECONDARY} mt-3`}
                        onClick={() => {
                          if (!form.current?.reportValidity()) return;
                          setTrial(null);
                          setResult(null);
                          start(async () => {
                            try {
                              setTrial(
                                await request<RubricTrial>("trial", {
                                  method: "POST",
                                  headers: { "Content-Type": "application/json" },
                                  body: JSON.stringify({
                                    ...input(),
                                    session_id: Number(sessionId),
                                  }),
                                }),
                              );
                            } catch (e) {
                              setResult({
                                ok: false,
                                status:
                                  e instanceof Error && "status" in e
                                    ? Number(e.status)
                                    : undefined,
                                error:
                                  e instanceof Error
                                    ? e.message
                                    : "Chưa chấm thử được.",
                              });
                            }
                          });
                        }}
                      >
                        Chấm thử cấu hình này
                      </button>
                    </>
                  )}

                  {trial && <TrialResult result={trial} axes={axes} />}
                </div>
              </details>
            </aside>
          </fieldset>
        </div>
        <footer className="shrink-0 space-y-2 border-t border-line bg-paper px-5 py-4 sm:px-6">
          {pending && (
            <p role="status" className={HINT}>
              Đang xử lý…
            </p>
          )}
          <Feedback result={result} />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className={`text-[13px] font-semibold ${total === 100 ? "text-ink" : "text-flag"}`}>Tổng trọng số {total}%{total !== 100 ? " · cần đủ 100% để lưu" : ""}</p>
              <p className="mt-1 text-[12px] text-muted">Lưu bản nháp, sau đó xem lại để áp dụng.</p>
            </div>
            <button
              type="submit"
              disabled={pending || total !== 100}
              className={`${BTN_PRIMARY} w-full sm:w-auto`}
            >
              Lưu bản nháp mới
            </button>
          </div>
        </footer>
      </form>
    </Dialog>
  );
}

export function DeleteRubricDialog({ version, onClose, onDone }: {
  version: RubricVersion; onClose: () => void; onDone: (message: string) => void;
}) {
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  return <Dialog title={`Xoá phiên bản v${version.version}?`} onClose={onClose}>
    <div className="space-y-4 p-5">
      <p className="break-words text-[14px] font-semibold text-ink">{rubricName(version)}</p>
      <p className={HINT}>Phiên bản sẽ được gỡ khỏi danh sách và không thể áp dụng lại. Các phiên luyện, điểm và báo cáo đã dùng phiên bản này vẫn được giữ nguyên.</p>
      <Feedback result={result} />
      <div className="flex justify-end gap-2">
        <button type="button" className={BTN_SECONDARY} disabled={pending} onClick={onClose}>Huỷ</button>
        <button type="button" className={`${BTN_SECONDARY} text-flag`} disabled={pending} onClick={() => start(async () => {
          const r = await deleteRubric(version.id).catch((): ActionResult => ({ ok: false,
            error: "Chưa xác nhận được việc xoá. Tải lại lịch sử để kiểm tra trước khi thử lại." }));
          setResult(r);
          if (r.ok) onDone(`Đã xoá phiên bản v${version.version}.`);
        })}>{pending ? "Đang xoá…" : "Xoá phiên bản"}</button>
      </div>
    </div>
  </Dialog>;
}

export default function RubricView({
  state,
  loadError,
}: {
  state: AdminRubricState | null;
  loadError?: string;
}) {
  const [editing, setEditing] = useState<RubricInput | null>(null);
  const [applying, setApplying] = useState<RubricDetail | null>(null);
  const [deleting, setDeleting] = useState<RubricVersion | null>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const [error, setError] = useState<ActionResult | null>(null);
  const [importProgress, setImportProgress] = useState<{
    filename: string; phase: "sheets" | "rubric";
  } | null>(null);
  const [workbook, setWorkbook] = useState<{
    file: File; sheets: ExcelSheet[]; selected: string[];
  } | null>(null);
  const [pending, start] = useTransition();
  const upload = useRef<HTMLInputElement>(null);
  const busy = pending || importProgress !== null;
  const active = state?.active ?? null;
  const total = active?.axes.reduce((n, a) => n + a.weight, 0) ?? 0;
  const importDocument = (file: File, sheetNames?: string[]) => {
    setError(null);
    setImportProgress({ filename: file.name, phase: "rubric" });
    start(async () => {
      try {
        const body = new FormData();
        body.set("file", file);
        sheetNames?.forEach((name) => body.append("sheet_names", name));
        const proposal = await request<RubricInput>("import", { method: "POST", body });
        setWorkbook(null);
        setEditing(proposal);
      } catch (err) {
        setError({ ok: false,
          status: err instanceof Error && "status" in err ? Number(err.status) : undefined,
          error: err instanceof Error ? err.message : "Chưa đọc được tài liệu." });
      } finally {
        setImportProgress(null);
      }
    });
  };
  const inspectWorkbook = (file: File) => {
    setError(null);
    setWorkbook(null);
    setImportProgress({ filename: file.name, phase: "sheets" });
    start(async () => {
      try {
        const body = new FormData();
        body.set("file", file);
        const sheets = await request<ExcelSheet[]>("import/sheets", { method: "POST", body });
        if (!sheets.length) throw new Error("File Excel không có tab dữ liệu để đọc.");
        setWorkbook({ file, sheets, selected: [] });
      } catch (err) {
        setError({ ok: false,
          status: err instanceof Error && "status" in err ? Number(err.status) : undefined,
          error: err instanceof Error ? err.message : "Chưa đọc được danh sách tab." });
      } finally {
        setImportProgress(null);
      }
    });
  };
  const loadVersion = (id: string, apply: boolean) =>
    start(async () => {
      setError(null);
      try {
        const detail = await request<RubricDetail>(id);
        if (apply) setApplying(detail);
        else setEditing(detail);
      } catch (e) {
        setError({
          ok: false,
          status:
            e instanceof Error && "status" in e ? Number(e.status) : undefined,
          error: e instanceof Error ? e.message : "Không tải được phiên bản.",
        });
      }
    });

  return (
    <PageShell
      title="Khung đánh giá"
      desc="Chuẩn chấm điểm riêng của công ty: soạn tiêu chí, chấm thử, rồi áp dụng phiên bản đã duyệt."
      aside={
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            disabled={!!loadError || busy}
            className={BTN_SECONDARY}
            onClick={() => upload.current?.click()}
          >
            Tạo từ tài liệu
          </button>
          <button
            type="button"
            disabled={!!loadError || busy}
            className={BTN_PRIMARY}
            onClick={() => setEditing(active ?? DEFAULT_RUBRIC)}
          >
            {active ? "Chỉnh rubric đang dùng" : "Tạo trên giao diện"}
          </button>
        </div>
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      {!workbook && <Feedback result={error} />}
      <input
        ref={upload}
        type="file"
        className="sr-only"
        aria-label="Tải tài liệu rubric"
        accept=".xlsx,.pdf,.txt,.md,.markdown"
        disabled={busy}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (!file) return;
          if (file.size > 10 * 1024 * 1024) {
            setError({ ok: false, error: "File tối đa 10 MB." });
            return;
          }
          if (file.name.toLowerCase().endsWith(".xlsx")) inspectWorkbook(file);
          else importDocument(file);
        }}
      />
      <p className={`mb-5 ${HINT}`}>
        Nhập tay hoặc tải Excel .xlsx, PDF có chữ, TXT, Markdown (tối đa 10 MB,
        40.000 ký tự). Với Excel, chọn một hoặc nhiều tab chứa tiêu chí, mức điểm
        và quy tắc tính tổng; các tab không chọn sẽ không gửi sang AI. Nếu có công
        thức, hãy sao chép và dán dưới dạng giá trị trước khi tải. File .xls cũ
        cần lưu thành .xlsx. Tài liệu rubric lưu riêng với tài liệu kiểm chứng
        sản phẩm. PDF scan cần OCR trước.
      </p>
      {importProgress && <ImportProgress {...importProgress} />}
      {pending && !importProgress && (
        <p role="status" className={`mb-4 ${HINT}`}>
          Đang xử lý yêu cầu…
        </p>
      )}
      {!active ? (
        <EmptyState
          title="Chưa có khung đánh giá đang áp dụng"
          desc="Tạo và lưu bản nháp, sau đó bấm Áp dụng ở lịch sử phiên bản để dùng cho phiên luyện mới."
        />
      ) : (
        <>
          <section className="card mb-5 p-4.5">
            <div className="mb-3.5 flex flex-wrap items-baseline justify-between gap-3">
              <div className="min-w-0">
                <h2 className="break-words text-[16px] font-bold">{rubricName(active)}</h2>
                <p className="mt-1 text-[13px] text-muted">Phiên bản {active.version} · ngưỡng đạt {active.pass_mark}/{active.total_scale ?? 100}</p>
              </div>
              <span className={`font-mono text-[14px] font-semibold tabular-nums ${total === 100 ? "text-ok" : "text-flag"}`}>
                Tổng {total}%
              </span>
            </div>
            <div className="flex flex-col gap-3">
              {active.axes.map((a) => (
                <div key={a.axis_key}>
                  <div className="mb-1.5 flex items-baseline justify-between gap-3">
                    <span className="text-[14px] font-medium text-ink2">
                      {a.label} · {a.scale_kind === "binary"
                        ? "Đạt / Không đạt"
                        : `thang ${a.scale_min ?? 0}–${a.scale_max ?? 100}`}
                    </span>
                    <span className="font-mono text-[14px] font-semibold tabular-nums text-ink">{a.weight}%</span>
                  </div>
                  <Meter value={a.weight} max={100} />
                </div>
              ))}
            </div>
          </section>

          <h2 className="mb-3 font-mono text-[14px] font-medium tracking-[0.12em] uppercase text-muted">Mô tả từng mức điểm</h2>
          <div className="mb-6 flex flex-col gap-2.5">
            {active.axes.map((a) => (
              <details key={a.axis_key} className="card group overflow-hidden">
                <summary className="flex cursor-pointer list-none items-center gap-3 px-4.5 py-3.5 transition-colors hover:bg-mist">
                  <span className="min-w-0 flex-1">
                    <span className="mb-0.5 flex items-center gap-2.5">
                      <span className="font-display text-[14px] font-bold">{a.label}</span>
                      <Badge tone="blue">{a.weight}%</Badge>
                    </span>
                    <span className="block text-[14px] leading-[1.5] text-muted">{a.description}</span>
                  </span>
                  <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-muted transition-transform group-open:rotate-180" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                    <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </summary>
                {(a.criteria ?? []).map((c, i) => (
                  <p key={i} className="border-t border-line-soft px-4.5 py-3 text-[14px] leading-[1.55] text-ink2">
                    <b>{c.name}:</b> {c.description}
                  </p>
                ))}
                {a.bands.length === 0 ? (
                  <p className={`border-t border-line-soft px-4.5 py-3 ${HINT}`}>Chưa mô tả mức điểm.</p>
                ) : (
                  <ul className="list-none border-t border-line-soft">
                    {a.bands.map((b, i) => (
                      <li key={i} className="flex flex-col gap-1 border-b border-line-soft px-4.5 py-3 last:border-b-0 sm:flex-row sm:gap-4">
                        <span className="flex shrink-0 items-center gap-2 sm:w-40">
                          <span className="font-mono text-[14px] font-semibold tabular-nums text-ink">{b.range}</span>
                          <Badge tone="muted">{b.label}</Badge>
                        </span>
                        <span className="text-[14px] leading-[1.55] text-ink2">{b.desc}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </details>
            ))}
          </div>

          <section className="card mb-5 overflow-hidden">
            <div className="border-b border-line-soft px-4.5 py-3.5">
              <h2 className="mb-1 text-[14px] font-bold">Quy tắc trừ điểm</h2>
              <p className="text-[14px] leading-[1.5] text-muted">Trừ điểm hành vi sai, thay vì cộng điểm chỉ vì chốt được.</p>
            </div>
            {active.penalties.length === 0 ? (
              <p className={`px-4.5 py-3 ${HINT}`}>Chưa có quy tắc trừ điểm.</p>
            ) : (
              <ul className="list-none">
                {active.penalties.map((p, i) => (
                  <li key={i} className="flex flex-col gap-1 border-b border-line-soft px-4.5 py-3 last:border-b-0 sm:flex-row sm:items-center sm:gap-4">
                    <span className="shrink-0 text-[14px] font-semibold text-ink sm:w-56">{p.rule}</span>
                    <span className="shrink-0 font-mono text-[14px] font-semibold text-flag sm:w-44">
                      {p.rule === "Nói sai thông tin dự án"
                        ? p.effect
                        : "Luật văn bản cũ — chưa có cơ chế thực thi riêng"}
                    </span>
                    <span className="text-[14px] leading-[1.5] text-muted">{p.note}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className={`border-t border-line-soft px-4.5 py-3 ${HINT}`}>
              Trục chưa có cơ hội đánh giá hiện “Chưa đủ cơ sở”; tổng quy đổi
              theo trọng số các trục đã chấm và chuyển Lead xem lại.
            </p>
          </section>
        </>
      )}

      {state && state.versions.length > 0 && (
        <section className="card overflow-hidden">
          <div className="border-b border-line-soft px-4.5 py-3.5">
            <h2 className="text-[14px] font-bold">Lịch sử phiên bản</h2>
          </div>
          <ul className="list-none">
            {state.versions.map((v) => (
              <li key={v.id} className="flex flex-wrap items-center gap-3 border-b border-line-soft px-4.5 py-2.5 last:border-b-0">
                <span className="font-mono text-[14px] font-semibold text-ink">v{v.version}</span>
                <Badge tone={v.is_active ? "good" : v.published_at ? "plain" : "blue"}>
                  {v.is_active ? "Đang dùng" : v.published_at ? "Đã từng áp dụng" : "Bản nháp"}
                </Badge>
                <div className="min-w-0 basis-48 flex-1">
                  <p className="break-words text-[14px] font-semibold text-ink">{rubricName(v)}</p>
                  <p className="mt-1 text-[13px] text-muted">{formatDateTime(v.created_at)}{v.created_by_name ? ` · ${v.created_by_name}` : ""}</p>
                </div>
                <button
                  type="button"
                  disabled={pending}
                  className={BTN_SECONDARY}
                  onClick={() => loadVersion(v.id, false)}
                >
                  Xem / chỉnh bản sao
                </button>
                {!v.is_active && (
                  <button
                    type="button"
                    disabled={pending}
                    className={BTN_PRIMARY}
                    onClick={() => loadVersion(v.id, true)}
                  >
                    {v.published_at ? "Dùng lại" : "Áp dụng"}
                  </button>
                )}
                {!v.is_active && <button type="button" disabled={pending} className={`${BTN_SECONDARY} text-flag`}
                  aria-label={`Xoá phiên bản v${v.version}`} onClick={() => setDeleting(v)}>Xoá</button>}
              </li>
            ))}
          </ul>
        </section>
      )}
      {deleting && <DeleteRubricDialog version={deleting} onClose={() => setDeleting(null)} onDone={(message) => {
        setDeleting(null); setFlash(message); setError(null);
      }} />}
      {editing && (
        <EditorDialog
          initial={editing}
          onClose={() => setEditing(null)}
          onDone={(message) => {
            setEditing(null);
            setFlash(message);
            setError(null);
          }}
        />
      )}
      {workbook && !importProgress && (
        <Dialog title="Chọn tab Excel để tạo rubric" onClose={() => { setWorkbook(null); setError(null); }}>
          <div className="space-y-4 p-5">
            <p className="break-words font-semibold">{workbook.file.name}</p>
            <p className={HINT}>
              Chọn tab định nghĩa tiêu chí, mức điểm hoặc cách tính tổng. Có thể chọn nhiều tab.
              Phiếu đã chấm và bảng theo dõi nhân viên thường không cần nạp vào rubric.
            </p>
            <div className="max-h-80 space-y-3 overflow-y-auto">
              {workbook.sheets.map((sheet) => (
                <div key={sheet.name} className="rounded-lg border border-line-soft p-3">
                  <label className="flex items-start gap-2.5 text-[13px] text-ink">
                    <input type="checkbox" value={sheet.name} checked={workbook.selected.includes(sheet.name)}
                      disabled={sheet.rows === 0} className="mt-0.5 h-4 w-4 accent-blue"
                      onChange={(e) => {
                        const checked = e.target.checked;
                        setWorkbook((current) => current && ({ ...current,
                          selected: checked ? [...current.selected, sheet.name]
                            : current.selected.filter((name) => name !== sheet.name) }));
                      }} />
                    <span className="break-all">{sheet.name}</span>
                  </label>
                  <p className={`mt-1 ${HINT}`}>
                    {sheet.rows} dòng · {sheet.columns} cột{sheet.hidden ? " · Tab ẩn" : ""}
                    {sheet.formula_count > 0 ? ` · ${sheet.formula_count} ô công thức: cần Paste Values nếu chọn tab này.` : ""}
                  </p>
                </div>
              ))}
            </div>
            <Feedback result={error} />
            <button type="button" className={BTN_PRIMARY} disabled={!workbook.selected.length || busy}
              onClick={() => importDocument(workbook.file, workbook.selected)}>
              Đọc {workbook.selected.length} tab đã chọn
            </button>
          </div>
        </Dialog>
      )}
      {applying && (
        <Dialog
          title={`Áp dụng rubric v${applying.version}`}
          onClose={() => setApplying(null)}
        >
          <div className="space-y-4 p-5">
            <SourceNotes source={applying.source} />
            <p>
              Ngưỡng đạt{" "}
              <b>
                {applying.pass_mark}/{applying.total_scale ?? 100}
              </b>
              . Phiên luyện bắt đầu sau khi áp dụng sẽ dùng bản này. Phiên đã mở
              và điểm cũ giữ phiên bản trước.
            </p>
            <ul className="list-none space-y-2">
              {applying.axes.map((a) => (
                <li key={a.axis_key}>
                  {a.label}: {a.weight}% · {a.criteria?.length ?? 0} tiêu chí
                </li>
              ))}
            </ul>
            <p className={HINT}>
              Nên xem tiêu chí và chấm thử trước khi áp dụng.
            </p>
            <Feedback result={error} />
            <button
              type="button"
              disabled={pending}
              className={BTN_PRIMARY}
              onClick={() =>
                start(async () => {
                  const r = await activateRubric(applying.id).catch((): ActionResult => ({
                    ok: false,
                    error: "Chưa xác nhận được việc áp dụng. Tải lại trang để kiểm tra rubric đang dùng.",
                  }));
                  setError(r.ok ? null : r);
                  if (r.ok) {
                    setFlash(
                      `Đã áp dụng rubric v${applying.version} cho phiên luyện mới.`,
                    );
                    setApplying(null);
                  }
                })
              }
            >
              {pending ? "Đang áp dụng…" : `Áp dụng v${applying.version}`}
            </button>
          </div>
        </Dialog>
      )}
    </PageShell>
  );
}
