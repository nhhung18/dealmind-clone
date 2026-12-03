"use client";

import type { CatalogPersona } from "@/lib/trainee";

const AXES = [
  ["behavior_style", "Phong cách"],
  ["buying_intent", "Ý định mua"],
  ["primary_objection", "Mối quan tâm chính"],
] as const;

export default function PersonaPicker({ personas, value, onChange, disabled = false }: {
  personas: CatalogPersona[];
  value: string;
  onChange: (id: string) => void;
  disabled?: boolean;
}) {
  const matrix = personas.filter((p) => p.matrix);
  const others = personas.filter((p) => !p.matrix);
  const selected = personas.find((p) => p.id === value);
  const coordinates = selected?.matrix;
  const styles = [...new Set(matrix.map((p) => p.matrix!.behavior_style))];
  const choose = (id: string) => { if (!disabled) onChange(id); };
  const match = (field: typeof AXES[number][0], option: string) => matrix.find((p) =>
    p.matrix![field] === option && (!coordinates || AXES.every(([key]) => key === field || p.matrix![key] === coordinates[key])));
  const random = () => {
    const pool = matrix.filter((p) => p.id !== value);
    if (pool.length) choose(pool[Math.floor(Math.random() * pool.length)].id);
  };
  const control = "mt-1 block w-full rounded-lg border border-line bg-blue-soft px-3 py-2 text-[14px] text-ink focus:border-blue focus:outline-none disabled:opacity-60";

  return (
    <section className="overflow-hidden rounded-xl border border-blue-edge bg-paper">
      <div className="flex items-center justify-between gap-2 border-b border-blue-edge px-4 py-3">
        <h3 className="text-[14px] font-semibold uppercase tracking-wide text-muted">Chọn vai khách cho AI</h3>
      </div>
      <div className="space-y-3 p-3">
        {matrix.length > 0 && <>
          <p className="text-[14px] font-semibold uppercase tracking-wide text-muted">Chọn nhanh</p>
          <div className="grid gap-2 sm:grid-cols-3">
            {styles.map((style) => {
              const preset = matrix.find((p) => p.matrix!.behavior_style === style)!;
              const active = coordinates?.behavior_style === style;
              return <button key={style} type="button" disabled={disabled} aria-pressed={active} onClick={() => choose(preset.id)}
                className={`rounded-lg border px-3 py-2 text-left text-[14px] disabled:opacity-60 ${active ? "border-gold bg-gold-soft" : "border-blue-edge hover:bg-blue-soft"}`}>
                <span className="block font-semibold text-ink">{style}</span>
                <span className="block text-[14px] text-muted">{preset.matrix!.buying_intent} · {preset.matrix!.primary_objection}</span>
              </button>;
            })}
            <button type="button" disabled={disabled || matrix.length < 2} onClick={random}
              className="rounded-lg border border-blue-edge px-3 py-2 text-left text-[14px] hover:bg-blue-soft disabled:opacity-60">
              <span className="block font-semibold text-ink">Khách ngẫu nhiên</span>
              <span className="block text-[14px] text-muted">{matrix.length} tổ hợp</span>
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-3">
            {AXES.map(([field, label]) => <label key={field} className="min-w-0 text-[14px] text-ink2">{label}
              <select aria-label={label} value={coordinates?.[field] ?? ""} disabled={disabled} className={control}
                onChange={(event) => { const p = match(field, event.target.value); if (p) choose(p.id); }}>
                {!coordinates && <option value="">Chọn {label.toLowerCase()}</option>}
                {[...new Set(matrix.map((p) => p.matrix![field]))].map((option) =>
                  <option key={option} value={option} disabled={!match(field, option)}>{option}</option>)}
              </select>
            </label>)}
          </div>
          
        </>}
        {others.length > 0 && <label className="block text-[14px] text-ink2">{matrix.length ? "Chân dung khác" : "Khách hàng"}
          <select aria-label="Chân dung khác" value={selected && !selected.matrix ? value : ""} disabled={disabled} className={control}
            onChange={(event) => { if (event.target.value) choose(event.target.value); }}>
            <option value="">Chọn chân dung khách</option>
            {others.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </label>}
        {selected ? (
          <div className="space-y-2 rounded-xl border border-gold-edge bg-gold-soft p-3 text-[14px] leading-relaxed">
            <p className="text-[14px] font-semibold uppercase tracking-wide text-gold">AI sẽ đóng vai</p>
            <p className="font-semibold text-ink">{selected.name}</p>
            <p className="text-ink2">{selected.description}</p>
            {selected.traits?.behavior_style && <p className="text-ink2"><b>Cách nói: </b>{selected.traits.behavior_style}</p>}
            <div className="grid gap-2 sm:grid-cols-2 text-muted">
              {selected.traits?.background && <p><b>Hoàn cảnh: </b>{selected.traits.background}</p>}
              {selected.traits?.xung_ho && <p><b>Xưng hô: </b>{selected.traits.xung_ho}</p>}
            </div>
            {selected.primary_objection && <p className="text-ink2"><b>Quan tâm: </b>{selected.primary_objection}</p>}
          </div>
        ) : (
          <div className="space-y-1 rounded-xl border border-dashed border-line bg-mist/60 p-4 text-[14px]">
            <p className="text-[13px] font-semibold uppercase tracking-wide text-muted">AI sẽ đóng vai</p>
            <p className="text-muted">Chọn khách để bắt đầu luyện tập.</p>
          </div>
        )}
      </div>
    </section>
  );
}
