"use client";

import { useState, useTransition } from "react";
import PageShell from "../PageShell";
import { Badge, EmptyState } from "../kit";
import {
  BTN_PRIMARY,
  BTN_SECONDARY,
  ConfirmDelete,
  Dialog,
  Feedback,
  Flash,
  HINT,
  LoadError,
  SelectField,
  TextAreaField,
  TextField,
} from "./form";
import {
  createLesson,
  createStage,
  deleteLesson,
  deleteStage,
  moveLesson,
  moveStage,
  updateLesson,
  updateStage,
} from "@/app/actions/admin";
import type { AdminPath, AdminPathLesson, AdminPathStage, PathStageInput } from "@/lib/admin";
import type { ActionResult } from "@/lib/admin-users";

const NO_SCENARIO = "";
const NO_DOC = "";
const docKey = (projectId: string, id: string) => `${projectId}::${id}`;

/** Chạy một thao tác ghi; chỉ báo xong khi backend trả thành công. */
function useRun(onDone: (msg: string) => void) {
  const [result, setResult] = useState<ActionResult | null>(null);
  const [pending, start] = useTransition();
  const run = (action: () => Promise<ActionResult>, msg: string) =>
    start(async () => {
      const r = await action();
      setResult(r);
      if (r.ok) onDone(msg);
    });
  return { result, pending, run };
}

function StageDialog({
  stage,
  path,
  onClose,
  onDone,
}: {
  stage: AdminPathStage | null;
  path: AdminPath;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [code, setCode] = useState(stage?.code ?? `C${path.stages.length + 1}`);
  const [name, setName] = useState(stage?.name ?? "");
  const [goal, setGoal] = useState(stage?.goal ?? "");
  const [scenario, setScenario] = useState(stage?.practice_scenario_id ?? NO_SCENARIO);
  const [sessions, setSessions] = useState(String(stage?.required_sessions ?? 2));
  const [minScore, setMinScore] = useState(String(stage?.min_score ?? 65));
  const [armed, setArmed] = useState(false);
  const { result, pending, run } = useRun(onDone);

  return (
    <Dialog title={stage ? `Sửa chặng · ${stage.code}` : "Thêm chặng"} onClose={onClose} wide>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          const input: PathStageInput = {
            code: code.trim(),
            name: name.trim(),
            goal: goal.trim(),
            practice_scenario_id: scenario || null,
            required_sessions: Number(sessions),
            min_score: Number(minScore),
          };
          run(
            () => (stage ? updateStage(stage.id, input) : createStage(input)),
            stage ? `Đã lưu chặng ${input.code}.` : `Đã thêm chặng ${input.code} vào cuối lộ trình.`,
          );
        }}
      >
        <div className="grid gap-4 sm:grid-cols-[8rem_minmax(0,1fr)]">
          <TextField label="Mã chặng" value={code} onChange={(e) => setCode(e.target.value)} maxLength={12} autoComplete="off" />
          <TextField label="Tên chặng" value={name} onChange={(e) => setName(e.target.value)} minLength={2} maxLength={120} autoComplete="off" />
        </div>
        <TextAreaField label="Mục tiêu" value={goal} onChange={(e) => setGoal(e.target.value)} minLength={2} maxLength={500} rows={2} />
        <SelectField
          label="Kịch bản luyện"
          value={scenario}
          onChange={setScenario}
          options={[
            { value: NO_SCENARIO, label: "— Không yêu cầu luyện —" },
            ...path.scenarios.map((s) => ({ value: s.id, label: `${s.project_name} · ${s.name}` })),
          ]}
          hint="Không chọn kịch bản thì chặng hoàn thành khi sale xong các bài học."
        />
        {scenario && (
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField label="Số phiên đạt cần có" type="number" min={1} max={50} value={sessions} onChange={(e) => setSessions(e.target.value)} />
            <TextField label="Điểm tối thiểu mỗi phiên" type="number" min={0} max={100} value={minScore} onChange={(e) => setMinScore(e.target.value)} />
          </div>
        )}
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {stage ? (
            <ConfirmDelete
              label="Xoá chặng"
              confirmLabel={`Xoá hẳn · kèm ${stage.lessons.length} bài học`}
              pending={pending}
              armed={armed}
              onArm={() => setArmed(true)}
              onConfirm={() => run(() => deleteStage(stage.id), `Đã xoá chặng ${stage.code}.`)}
            />
          ) : (
            <span />
          )}
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : stage ? "Lưu thay đổi" : "Thêm chặng"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function LessonDialog({
  stage,
  lesson,
  path,
  onClose,
  onDone,
}: {
  stage: AdminPathStage;
  lesson: AdminPathLesson | null;
  path: AdminPath;
  onClose: () => void;
  onDone: (msg: string) => void;
}) {
  const [title, setTitle] = useState(lesson?.title ?? "");
  const [doc, setDoc] = useState(lesson?.document_id && lesson.project_id ? docKey(lesson.project_id, lesson.document_id) : NO_DOC);
  const [armed, setArmed] = useState(false);
  const { result, pending, run } = useRun(onDone);

  return (
    <Dialog title={lesson ? `Sửa bài học · ${stage.code}` : `Thêm bài học · ${stage.code}`} onClose={onClose}>
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          const picked = path.documents.find((d) => docKey(d.project_id, d.id) === doc);
          const input = { title: title.trim(), project_id: picked?.project_id ?? null, document_id: picked?.id ?? null };
          run(
            () => (lesson ? updateLesson(lesson.id, input) : createLesson(stage.id, input)),
            lesson ? `Đã lưu bài «${input.title}».` : `Đã thêm bài «${input.title}» vào chặng ${stage.code}.`,
          );
        }}
      >
        <TextField label="Tên bài học" value={title} onChange={(e) => setTitle(e.target.value)} minLength={2} maxLength={200} autoComplete="off" />
        <SelectField
          label="Tài liệu cần đọc"
          value={doc}
          onChange={setDoc}
          options={[
            { value: NO_DOC, label: "— Không gắn tài liệu —" },
            ...path.documents.map((d) => ({ value: docKey(d.project_id, d.id), label: `${d.project_name} · ${d.title}` })),
          ]}
          hint="Gắn tài liệu thì bài tự xong khi sale đọc tài liệu đó; không gắn thì sale tự đánh dấu xong."
        />
        <Feedback result={result} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          {lesson ? (
            <ConfirmDelete
              label="Xoá bài học"
              confirmLabel="Xoá hẳn · mất dấu hoàn thành của sale"
              pending={pending}
              armed={armed}
              onArm={() => setArmed(true)}
              onConfirm={() => run(() => deleteLesson(lesson.id), `Đã xoá bài «${lesson.title}».`)}
            />
          ) : (
            <span />
          )}
          <button type="submit" disabled={pending} className={BTN_PRIMARY}>
            {pending ? "Đang lưu…" : lesson ? "Lưu thay đổi" : "Thêm bài học"}
          </button>
        </div>
      </form>
    </Dialog>
  );
}

function MoveButtons({
  label,
  first,
  last,
  pending,
  onMove,
}: {
  label: string;
  first: boolean;
  last: boolean;
  pending: boolean;
  onMove: (direction: "up" | "down") => void;
}) {
  const cls = "grid h-8 w-8 place-items-center rounded-lg border border-line text-[13px] text-ink2 transition-colors hover:border-blue-edge hover:text-blue disabled:opacity-35";
  return (
    <span className="flex gap-1">
      <button type="button" className={cls} disabled={first || pending} onClick={() => onMove("up")} aria-label={`Đưa ${label} lên`}>
        ↑
      </button>
      <button type="button" className={cls} disabled={last || pending} onClick={() => onMove("down")} aria-label={`Đưa ${label} xuống`}>
        ↓
      </button>
    </span>
  );
}

type Editing =
  | { kind: "stage"; stage: AdminPathStage | null }
  | { kind: "lesson"; stage: AdminPathStage; lesson: AdminPathLesson | null }
  | null;

export default function PathView({ path, loadError }: { path: AdminPath | null; loadError?: string }) {
  const [editing, setEditing] = useState<Editing>(null);
  const [flash, setFlash] = useState<string | null>(null);
  const done = (msg: string) => {
    setEditing(null);
    setFlash(msg);
  };
  const { result, pending, run } = useRun(setFlash);

  return (
    <PageShell
      title="Lộ trình huấn luyện"
      desc="Các chặng sale đi qua theo thứ tự. Chặng sau chỉ mở khi xong bài học và đủ phiên luyện đạt của chặng trước. Thay đổi áp dụng ngay cho mọi sale trong công ty."
      aside={
        path && (
          <button type="button" className={BTN_PRIMARY} onClick={() => setEditing({ kind: "stage", stage: null })}>
            Thêm chặng
          </button>
        )
      }
    >
      <LoadError message={loadError} />
      <Flash message={flash} />
      <div className="mb-4">
        <Feedback result={result} />
      </div>

      {path && path.stages.length === 0 && (
        <EmptyState title="Chưa có chặng nào" desc="Thêm chặng đầu tiên để sale thấy lộ trình huấn luyện của công ty." />
      )}

      {path && (
        <ol className="flex list-none flex-col gap-4" data-tour="admin-path-stages">
          {path.stages.map((stage, si) => (
            <li key={stage.id} className="card overflow-hidden">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line-soft bg-mist px-4.5 py-3.5">
                <div className="min-w-0">
                  <p className="mb-1 flex flex-wrap items-center gap-2">
                    <Badge tone="blue">{stage.code}</Badge>
                    <span className="font-mono text-[11px] text-muted">Chặng {stage.position}</span>
                  </p>
                  <h2 className="text-[14px] font-bold text-ink">{stage.name}</h2>
                  <p className={`mt-0.5 max-w-[72ch] ${HINT}`}>{stage.goal}</p>
                </div>
                <span className="flex items-center gap-2">
                  <MoveButtons
                    label={`chặng ${stage.code}`}
                    first={si === 0}
                    last={si === path.stages.length - 1}
                    pending={pending}
                    onMove={(d) => run(() => moveStage(stage.id, d), `Đã đổi thứ tự chặng ${stage.code}.`)}
                  />
                  <button type="button" className={BTN_SECONDARY} onClick={() => setEditing({ kind: "stage", stage })}>
                    Sửa
                  </button>
                </span>
              </div>

              <div className="grid gap-4 p-4.5 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
                <div>
                  <h3 className="mb-2 font-mono text-[12px] font-medium tracking-[0.12em] uppercase text-muted">
                    Bài học ({stage.lessons.length})
                  </h3>
                  {stage.lessons.length === 0 ? (
                    <p className={HINT}>Chưa có bài học.</p>
                  ) : (
                    <ol className="flex list-none flex-col gap-1.5">
                      {stage.lessons.map((lesson, li) => (
                        <li key={lesson.id} className="flex items-center justify-between gap-3 rounded-lg border border-line-soft px-3 py-2">
                          <span className="min-w-0">
                            <span className="block truncate text-[13.5px] font-medium text-ink">
                              {li + 1}. {lesson.title}
                            </span>
                            <span className="block truncate font-mono text-[11px] text-muted">
                              {lesson.document_title ? `Đọc tài liệu: ${lesson.document_title}` : "Sale tự đánh dấu xong"}
                            </span>
                          </span>
                          <span className="flex shrink-0 items-center gap-2">
                            <MoveButtons
                              label={`bài ${lesson.title}`}
                              first={li === 0}
                              last={li === stage.lessons.length - 1}
                              pending={pending}
                              onMove={(d) => run(() => moveLesson(lesson.id, d), `Đã đổi thứ tự bài «${lesson.title}».`)}
                            />
                            <button type="button" className={BTN_SECONDARY} onClick={() => setEditing({ kind: "lesson", stage, lesson })}>
                              Sửa
                            </button>
                          </span>
                        </li>
                      ))}
                    </ol>
                  )}
                  <button
                    type="button"
                    className={`${BTN_SECONDARY} mt-3`}
                    onClick={() => setEditing({ kind: "lesson", stage, lesson: null })}
                  >
                    Thêm bài học
                  </button>
                </div>

                <div className="rounded-lg border border-line-soft bg-mist/40 p-3.5">
                  <h3 className="mb-2 font-mono text-[12px] font-medium tracking-[0.12em] uppercase text-muted">Yêu cầu luyện</h3>
                  {stage.practice_scenario_id ? (
                    <p className="text-[13px] leading-[1.5] text-ink2">
                      Kịch bản <b className="font-semibold text-ink">{stage.practice_scenario_name ?? "đã lưu trữ"}</b>: đủ{" "}
                      <b className="font-semibold text-ink tabular-nums">{stage.required_sessions}</b> phiên đạt từ{" "}
                      <b className="font-semibold text-ink tabular-nums">{stage.min_score}</b> điểm.
                    </p>
                  ) : (
                    <p className={HINT}>Không yêu cầu luyện — chặng xong khi hoàn thành các bài học.</p>
                  )}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}

      {path && editing?.kind === "stage" && (
        <StageDialog stage={editing.stage} path={path} onClose={() => setEditing(null)} onDone={done} />
      )}
      {path && editing?.kind === "lesson" && (
        <LessonDialog stage={editing.stage} lesson={editing.lesson} path={path} onClose={() => setEditing(null)} onDone={done} />
      )}
    </PageShell>
  );
}
