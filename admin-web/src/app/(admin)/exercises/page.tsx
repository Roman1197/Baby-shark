"use client";
import { useState } from "react";
import { AsyncView, DomainBadge, Empty, ErrorBox } from "@/components/StateViews";
import { ExerciseForm } from "@/features/exercises/ExerciseForm";
import { api } from "@/lib/api";
import { DOMAIN_LABEL, DOMAINS, type Domain, type Exercise } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

export default function ExercisesPage() {
  const { state, reload, set } = useAsync(api.listExercises);
  const [editing, setEditing] = useState<Exercise | "new" | null>(null);
  const [domain, setDomain] = useState<Domain | "">("");
  const [q, setQ] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function remove(list: Exercise[], ex: Exercise) {
    if (!window.confirm(`Delete "${ex.title}"? It will be removed from every week it's assigned to.`)) return;
    setError(null);
    try {
      await api.deleteExercise(ex.id);
      set(list.filter((e) => e.id !== ex.id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Delete failed");
    }
  }

  return (
    <>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Exercise library (0–12 months)</h1>
        <button className="btn-primary" onClick={() => setEditing("new")}>+ New exercise</button>
      </div>
      {error && <div className="mb-4"><ErrorBox message={error} /></div>}
      <AsyncView state={state} onRetry={reload}>
        {(list) => {
          if (editing) {
            return (
              <ExerciseForm
                initial={editing === "new" ? undefined : editing}
                onCancel={() => setEditing(null)}
                onSaved={(ex) => {
                  set(editing === "new" ? [...list, ex] : list.map((e) => (e.id === ex.id ? ex : e)));
                  setEditing(null);
                }}
              />
            );
          }
          const shown = list.filter((e) => (!domain || e.domain === domain) && e.title.toLowerCase().includes(q.toLowerCase()));
          return (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2">
                <input className="input max-w-xs" placeholder="Search titles" value={q} onChange={(e) => setQ(e.target.value)} />
                <select className="input w-52" value={domain} onChange={(e) => setDomain(e.target.value as Domain | "")}>
                  <option value="">All domains</option>
                  {DOMAINS.map((d) => <option key={d} value={d}>{DOMAIN_LABEL[d]}</option>)}
                </select>
              </div>
              {shown.length === 0 ? (
                <Empty title={list.length ? "No exercises match" : "No exercises yet"} />
              ) : (
                <div className="card overflow-x-auto p-0">
                  <table className="w-full text-sm">
                    <thead className="bg-slate-50 text-left text-slate-500">
                      <tr><th className="p-3">Title</th><th className="p-3">Domain</th><th className="p-3">Min</th><th className="p-3">Free</th><th className="p-3" /></tr>
                    </thead>
                    <tbody>
                      {shown.map((e) => (
                        <tr key={e.id} className="border-t border-slate-100">
                          <td className="p-3"><p className="font-medium">{e.title}</p><p className="text-xs text-slate-500">{e.short_summary}</p></td>
                          <td className="p-3"><DomainBadge domain={e.domain} /></td>
                          <td className="p-3 tabular-nums">{e.duration_minutes}</td>
                          <td className="p-3">{e.is_free_preview ? "✓" : ""}</td>
                          <td className="space-x-2 whitespace-nowrap p-3 text-right">
                            <button className="btn-secondary" onClick={() => setEditing(e)}>Edit</button>
                            <button className="btn-danger" onClick={() => remove(list, e)}>Delete</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          );
        }}
      </AsyncView>
    </>
  );
}
