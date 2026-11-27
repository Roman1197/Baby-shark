"use client";
import { useState } from "react";
import { AsyncView, DomainBadge, Empty } from "@/components/StateViews";
import { TranslationPanel, type TranslatableField } from "@/components/TranslationPanel";
import { MilestoneForm } from "@/features/milestones/MilestoneForm";
import { api } from "@/lib/api";
import { MAX_WEEK, type Milestone } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const MILESTONE_FIELDS: TranslatableField[] = [
  { key: "title", label: "Title", kind: "text" },
  { key: "description", label: "Description", kind: "textarea" },
  { key: "supportive_note", label: "Supportive note", kind: "textarea" },
];

export default function MilestonesPage() {
  const { state, reload, set } = useAsync(api.listMilestones);
  const [editing, setEditing] = useState<Milestone | "new" | null>(null);

  return (
    <>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Milestones (Weeks 0–52)</h1>
        <button className="btn-primary" onClick={() => setEditing("new")}>+ New milestone</button>
      </div>
      <AsyncView state={state} onRetry={reload}>
        {(list) => {
          if (editing) {
            const current = editing === "new" ? null : editing;
            return (
              <div className="space-y-6">
                <MilestoneForm
                  initial={current ?? undefined}
                  onCancel={() => setEditing(null)}
                  onSaved={(m) => {
                    const next = editing === "new" ? [...list, m] : list.map((x) => (x.id === m.id ? m : x));
                    set(next.sort((a, b) => a.typical_week_start - b.typical_week_start));
                    setEditing(null);
                  }}
                />
                {current && (
                  <TranslationPanel
                    fields={MILESTONE_FIELDS}
                    english={current as unknown as Record<string, unknown>}
                    get={(loc, key) => current.translations?.[loc]?.[key]}
                    onSave={async (loc, values) => {
                      const updated = await api.translateMilestone(current.id, loc, values);
                      set(list.map((x) => (x.id === updated.id ? updated : x)));
                      setEditing(updated);
                    }}
                  />
                )}
              </div>
            );
          }
          if (list.length === 0) return <Empty title="No milestones yet" />;
          return (
            <div className="card space-y-3">
              {list.map((m) => (
                <button key={m.id} onClick={() => setEditing(m)} className="block w-full rounded-lg p-2 text-left hover:bg-slate-50">
                  <div className="flex items-center gap-2 text-sm">
                    <DomainBadge domain={m.domain} />
                    <span className="font-medium">{m.title}</span>
                    <span className="ml-auto text-xs text-slate-500">Weeks {m.typical_week_start}–{m.typical_week_end}</span>
                  </div>
                  {/* Range bar across the 0–52 timeline */}
                  <div className="relative mt-2 h-2 rounded-full bg-slate-100">
                    <div
                      className="absolute h-2 rounded-full bg-calm-500"
                      style={{
                        left: `${(m.typical_week_start / MAX_WEEK) * 100}%`,
                        width: `${Math.max(1.5, ((m.typical_week_end - m.typical_week_start) / MAX_WEEK) * 100)}%`,
                      }}
                    />
                  </div>
                </button>
              ))}
            </div>
          );
        }}
      </AsyncView>
    </>
  );
}
