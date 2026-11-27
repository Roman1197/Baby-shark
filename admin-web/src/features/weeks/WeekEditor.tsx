"use client";
import { useEffect, useState } from "react";
import { AsyncView, DomainBadge, ErrorBox } from "@/components/StateViews";
import { api } from "@/lib/api";
import type { AdminWeekDetail, AdminWeekUpdate, Exercise, Milestone } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";
import { TranslationPanel, type TranslatableField } from "@/components/TranslationPanel";
import { StepsEditor } from "./StepsEditor";
import { WeekExercisesEditor } from "./WeekExercisesEditor";

interface Loaded {
  week: AdminWeekDetail;
  exercises: Exercise[];
  milestones: Milestone[];
}

export function WeekEditor({ weekNumber }: { weekNumber: number }) {
  const { state, reload, set } = useAsync<Loaded>(async () => {
    const [week, exercises, milestones] = await Promise.all([
      api.getWeek(weekNumber),
      api.listExercises(),
      api.listMilestones(),
    ]);
    return { week, exercises, milestones };
  }, [weekNumber]);

  return (
    <AsyncView state={state} onRetry={reload}>
      {(d) => {
        const onWeek = (week: AdminWeekDetail) => set({ ...d, week });
        const onExercises = (exercises: Exercise[]) => set({ ...d, exercises });
        const inRange = d.milestones.filter((m) => d.week.milestone_ids_in_range.includes(m.id));
        return (
          <div className="space-y-6">
            <MetadataForm week={d.week} onSaved={onWeek} />
            <StepsEditor week={d.week} exercises={d.exercises} onSaved={onWeek} />
            <WeekExercisesEditor week={d.week} library={d.exercises} onSaved={onWeek} onLibraryChange={onExercises} />
            <WeekTranslations week={d.week} onSaved={onWeek} />
            <section className="card">
              <h2 className="mb-3 font-semibold">Milestones typical around Week {d.week.week_number}</h2>
              {inRange.length === 0 ? (
                <p className="text-sm text-slate-500">No milestones cover this week. Add or adjust ranges in the Milestones library.</p>
              ) : (
                <ul className="space-y-2">
                  {inRange.map((m) => (
                    <li key={m.id} className="flex items-center gap-2 text-sm">
                      <DomainBadge domain={m.domain} />
                      <span>{m.title}</span>
                      <span className="text-slate-400">weeks {m.typical_week_start}–{m.typical_week_end}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        );
      }}
    </AsyncView>
  );
}

function MetadataForm({ week, onSaved }: { week: AdminWeekDetail; onSaved: (w: AdminWeekDetail) => void }) {
  const toForm = (w: AdminWeekDetail): AdminWeekUpdate => ({
    title: w.title,
    summary: w.summary,
    parent_guidance: w.parent_guidance,
    leap_or_stage_note: w.leap_or_stage_note,
    status: w.status,
  });
  const [form, setForm] = useState<AdminWeekUpdate>(toForm(week));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  useEffect(() => setForm(toForm(week)), [week]);

  const field = (k: keyof AdminWeekUpdate) => ({
    value: form[k],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
      setSaved(false);
      setForm({ ...form, [k]: e.target.value });
    },
  });

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(await api.updateWeek(week.week_number, form));
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Week {week.week_number}</h1>
        <select className="input w-40" {...field("status")} aria-label="Status">
          <option value="draft">Draft</option>
          <option value="published">Published</option>
        </select>
      </div>
      {error && <ErrorBox message={error} />}
      <div>
        <label className="label">Title</label>
        <input className="input" {...field("title")} maxLength={160} />
      </div>
      <div>
        <label className="label">Summary</label>
        <textarea className="input" rows={2} {...field("summary")} />
      </div>
      <div>
        <label className="label">Parent guidance</label>
        <textarea className="input" rows={3} {...field("parent_guidance")} />
      </div>
      <div>
        <label className="label">Developmental stage / leap note</label>
        <textarea className="input" rows={2} {...field("leap_or_stage_note")} />
      </div>
      <div className="flex items-center gap-3">
        <button className="btn-primary" onClick={save} disabled={busy || !form.title.trim()}>
          {busy ? "Saving…" : "Save week"}
        </button>
        {saved && <span className="text-sm text-calm-600">Saved</span>}
      </div>
    </section>
  );
}

const WEEK_FIELDS: TranslatableField[] = [
  { key: "title", label: "Title", kind: "text" },
  { key: "summary", label: "Summary", kind: "textarea" },
  { key: "parent_guidance", label: "Parent guidance", kind: "textarea" },
  { key: "leap_or_stage_note", label: "Stage note", kind: "textarea" },
];

/** Week metadata plus every step, in one translation form per language. */
function WeekTranslations({ week, onSaved }: { week: AdminWeekDetail; onSaved: (w: AdminWeekDetail) => void }) {
  const fields: TranslatableField[] = [
    ...WEEK_FIELDS,
    ...week.steps.flatMap((s, i) => [
      { key: `step:${s.id}:title`, label: `Step ${i + 1} title`, kind: "text" as const },
      { key: `step:${s.id}:description`, label: `Step ${i + 1} description`, kind: "textarea" as const },
    ]),
  ];
  const english: Record<string, unknown> = { ...week };
  week.steps.forEach((s) => {
    english[`step:${s.id}:title`] = s.title;
    english[`step:${s.id}:description`] = s.description;
  });
  const get = (loc: string, key: string): unknown => {
    if (key.startsWith("step:")) {
      const [, id, field] = key.split(":");
      return week.steps.find((s) => s.id === Number(id))?.translations?.[loc as "he"]?.[field];
    }
    return week.translations?.[loc as "he"]?.[key];
  };
  return (
    <TranslationPanel
      fields={fields}
      english={english}
      get={get}
      onSave={async (loc, values) => {
        const body: Record<string, unknown> = {};
        const steps: Record<string, Record<string, unknown>> = {};
        for (const [k, v] of Object.entries(values)) {
          if (k.startsWith("step:")) {
            const [, id, field] = k.split(":");
            (steps[id] ??= {})[field] = v;
          } else body[k] = v;
        }
        body.steps = steps;
        onSaved(await api.translateWeek(week.week_number, loc, body));
      }}
    />
  );
}
