"use client";
import { useEffect, useState } from "react";
import { Empty, ErrorBox } from "@/components/StateViews";
import { api } from "@/lib/api";
import { STEP_TYPE_LABEL, STEP_TYPES, type AdminStepIn, type AdminWeekDetail, type Exercise, type StepType } from "@/lib/types";

type Draft = AdminStepIn & { key: string };
let seq = 0;
const newKey = () => `new-${++seq}`;

/** Ordered step-by-step path for a week. Saving replaces the full list
 *  (PUT /admin/weeks/{n}/steps). Existing ids are kept so parents' progress survives reorders. */
export function StepsEditor({
  week,
  exercises,
  onSaved,
}: {
  week: AdminWeekDetail;
  exercises: Exercise[];
  onSaved: (w: AdminWeekDetail) => void;
}) {
  const fromWeek = (w: AdminWeekDetail): Draft[] =>
    w.steps.map((s) => ({ key: `id-${s.id}`, id: s.id, title: s.title, description: s.description, step_type: s.step_type, exercise_id: s.exercise_id }));
  const [steps, setSteps] = useState<Draft[]>(fromWeek(week));
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    setSteps(fromWeek(week));
    setDirty(false);
  }, [week]);

  const update = (next: Draft[]) => {
    setSteps(next);
    setDirty(true);
  };
  const patch = (i: number, p: Partial<Draft>) => update(steps.map((s, j) => (j === i ? { ...s, ...p } : s)));
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= steps.length) return;
    const next = [...steps];
    [next[i], next[j]] = [next[j], next[i]];
    update(next);
  };
  const add = () =>
    update([...steps, { key: newKey(), id: null, title: "", description: "", step_type: "activity", exercise_id: null }]);
  const remove = (i: number) => update(steps.filter((_, j) => j !== i));

  const invalid = steps.some((s) => !s.title.trim());

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(
        await api.replaceSteps(
          week.week_number,
          steps.map(({ key: _key, ...s }) => ({ ...s, exercise_id: s.step_type === "activity" ? s.exercise_id : null })),
        ),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Step-by-step path</h2>
        <button className="btn-secondary" onClick={add}>+ Add step</button>
      </div>
      {error && <ErrorBox message={error} />}
      {steps.length === 0 && <Empty title="No steps yet">Add the ordered steps parents will follow this week.</Empty>}
      <ol className="space-y-3">
        {steps.map((s, i) => (
          <li key={s.key} className="rounded-lg border border-slate-200 p-4">
            <div className="mb-3 flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-calm-100 text-sm font-semibold text-calm-700">{i + 1}</span>
              <select
                className="input w-44"
                value={s.step_type}
                onChange={(e) => patch(i, { step_type: e.target.value as StepType })}
                aria-label="Step type"
              >
                {STEP_TYPES.map((t) => <option key={t} value={t}>{STEP_TYPE_LABEL[t]}</option>)}
              </select>
              <div className="ml-auto flex gap-1">
                <button className="btn-secondary" onClick={() => move(i, -1)} disabled={i === 0} aria-label="Move up">↑</button>
                <button className="btn-secondary" onClick={() => move(i, 1)} disabled={i === steps.length - 1} aria-label="Move down">↓</button>
                <button className="btn-danger" onClick={() => remove(i)}>Remove</button>
              </div>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              <input className="input" placeholder="Step title" value={s.title} maxLength={160} onChange={(e) => patch(i, { title: e.target.value })} />
              {s.step_type === "activity" ? (
                <select
                  className="input"
                  value={s.exercise_id ?? ""}
                  onChange={(e) => patch(i, { exercise_id: e.target.value ? Number(e.target.value) : null })}
                  aria-label="Linked exercise"
                >
                  <option value="">No linked exercise</option>
                  {exercises.map((ex) => <option key={ex.id} value={ex.id}>{ex.title} ({ex.duration_minutes} min)</option>)}
                </select>
              ) : (
                <p className="self-center text-xs text-slate-500">Parents tick this step off themselves.</p>
              )}
              <textarea className="input md:col-span-2" rows={2} placeholder="Description" value={s.description} onChange={(e) => patch(i, { description: e.target.value })} />
            </div>
          </li>
        ))}
      </ol>
      <div className="flex items-center gap-3">
        <button className="btn-primary" onClick={save} disabled={!dirty || busy || invalid}>
          {busy ? "Saving…" : "Save steps"}
        </button>
        {invalid && <span className="text-sm text-amber-700">Every step needs a title.</span>}
        {dirty && !invalid && <span className="text-sm text-slate-500">Unsaved changes</span>}
      </div>
    </section>
  );
}
