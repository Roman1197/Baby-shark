"use client";
import { useEffect, useState } from "react";
import { DomainBadge, Empty, ErrorBox } from "@/components/StateViews";
import { api } from "@/lib/api";
import type { AdminWeekDetail, Exercise } from "@/lib/types";

/** Assign or unassign library exercises to the week. These feed the parent's Today plan. */
export function WeekExercisesEditor({
  week,
  library,
  onSaved,
  onLibraryChange,
}: {
  week: AdminWeekDetail;
  library: Exercise[];
  onSaved: (w: AdminWeekDetail) => void;
  onLibraryChange: (ex: Exercise[]) => void;
}) {
  const [ids, setIds] = useState<number[]>(week.exercises.map((e) => e.exercise_id));
  const [pick, setPick] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => setIds(week.exercises.map((e) => e.exercise_id)), [week]);

  const byId = new Map(library.map((e) => [e.id, e]));
  const dirty = ids.join(",") !== week.exercises.map((e) => e.exercise_id).join(",");
  const available = library.filter((e) => !ids.includes(e.id));

  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= ids.length) return;
    const next = [...ids];
    [next[i], next[j]] = [next[j], next[i]];
    setIds(next);
  };

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(await api.replaceWeekExercises(week.week_number, ids));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  async function toggleFree(ex: Exercise) {
    setError(null);
    try {
      const updated = await api.updateExercise(ex.id, { is_free_preview: !ex.is_free_preview });
      onLibraryChange(library.map((e) => (e.id === updated.id ? updated : e)));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Update failed");
    }
  }

  const minutes = ids.reduce((sum, id) => sum + (byId.get(id)?.duration_minutes ?? 0), 0);

  return (
    <section className="card space-y-4">
      <div>
        <h2 className="font-semibold">Exercises for this week</h2>
        <p className="text-sm text-slate-500">
          The Today screen picks 2–3 of these each day, based on the parent&apos;s time budget. Free-preview exercises are visible without a subscription.
        </p>
      </div>
      {error && <ErrorBox message={error} />}
      {ids.length === 0 ? (
        <Empty title="No exercises assigned">Add a few so parents get daily cards this week.</Empty>
      ) : (
        <ul className="divide-y divide-slate-100">
          {ids.map((id, i) => {
            const ex = byId.get(id);
            if (!ex) return null;
            return (
              <li key={id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
                <DomainBadge domain={ex.domain} />
                <span className="font-medium">{ex.title}</span>
                <span className="text-slate-400">{ex.duration_minutes} min</span>
                <label className="ml-auto flex items-center gap-1 text-xs text-slate-600">
                  <input type="checkbox" checked={ex.is_free_preview} onChange={() => toggleFree(ex)} />
                  Free preview
                </label>
                <button className="btn-secondary" onClick={() => move(i, -1)} disabled={i === 0} aria-label="Move up">↑</button>
                <button className="btn-secondary" onClick={() => move(i, 1)} disabled={i === ids.length - 1} aria-label="Move down">↓</button>
                <button className="btn-danger" onClick={() => setIds(ids.filter((x) => x !== id))}>Unassign</button>
              </li>
            );
          })}
        </ul>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <select className="input max-w-sm" value={pick} onChange={(e) => setPick(e.target.value)} aria-label="Exercise to add">
          <option value="">Add an exercise from the library…</option>
          {available.map((e) => <option key={e.id} value={e.id}>{e.title} · {e.domain} · {e.duration_minutes} min</option>)}
        </select>
        <button className="btn-secondary" disabled={!pick} onClick={() => { setIds([...ids, Number(pick)]); setPick(""); }}>
          Assign
        </button>
        <span className="ml-auto text-xs text-slate-500">{ids.length} assigned · {minutes} min total</span>
      </div>
      <button className="btn-primary" onClick={save} disabled={!dirty || busy}>{busy ? "Saving…" : "Save assignments"}</button>
    </section>
  );
}
