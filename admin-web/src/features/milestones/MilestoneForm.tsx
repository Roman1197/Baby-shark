"use client";
import { useState } from "react";
import { ErrorBox } from "@/components/StateViews";
import { api } from "@/lib/api";
import { DOMAIN_LABEL, DOMAINS, MAX_WEEK, MIN_WEEK, type Domain, type Milestone, type MilestoneInput } from "@/lib/types";

const EMPTY: MilestoneInput = {
  title: "",
  description: "",
  domain: "motor",
  typical_week_start: 0,
  typical_week_end: 4,
  supportive_note: "Every baby has their own timing. If anything worries you, your pediatrician is the best person to ask.",
};

export function MilestoneForm({
  initial,
  onSaved,
  onCancel,
}: {
  initial?: Milestone;
  onSaved: (m: Milestone) => void;
  onCancel: () => void;
}) {
  const [f, setF] = useState<MilestoneInput>(initial ? { ...initial } : EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = <K extends keyof MilestoneInput>(k: K, v: MilestoneInput[K]) => setF({ ...f, [k]: v });

  const inRange = (n: number) => Number.isInteger(n) && n >= MIN_WEEK && n <= MAX_WEEK;
  const rangeOk = inRange(f.typical_week_start) && inRange(f.typical_week_end) && f.typical_week_start <= f.typical_week_end;
  const valid = f.title.trim() && rangeOk;

  async function save() {
    setBusy(true);
    setError(null);
    try {
      onSaved(initial ? await api.updateMilestone(initial.id, f) : await api.createMilestone(f));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card space-y-4">
      <h2 className="font-semibold">{initial ? "Edit milestone" : "New milestone"}</h2>
      {error && <ErrorBox message={error} />}
      <div>
        <label className="label">Title</label>
        <input className="input" value={f.title} maxLength={160} onChange={(e) => set("title", e.target.value)} />
      </div>
      <div>
        <label className="label">Description</label>
        <textarea className="input" rows={2} value={f.description} onChange={(e) => set("description", e.target.value)} />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <label className="label">Domain</label>
          <select className="input" value={f.domain} onChange={(e) => set("domain", e.target.value as Domain)}>
            {DOMAINS.map((d) => <option key={d} value={d}>{DOMAIN_LABEL[d]}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Typical start week (0–52)</label>
          <input type="number" min={MIN_WEEK} max={MAX_WEEK} className="input" value={f.typical_week_start} onChange={(e) => set("typical_week_start", Number(e.target.value))} />
        </div>
        <div>
          <label className="label">Typical end week (0–52)</label>
          <input type="number" min={MIN_WEEK} max={MAX_WEEK} className="input" value={f.typical_week_end} onChange={(e) => set("typical_week_end", Number(e.target.value))} />
        </div>
      </div>
      {!rangeOk && <p className="text-sm text-amber-700">Weeks must be within 0–52, and start ≤ end.</p>}
      <div>
        <label className="label">Supportive note (shown to parents)</label>
        <textarea className="input" rows={2} value={f.supportive_note} onChange={(e) => set("supportive_note", e.target.value)} />
      </div>
      <div className="flex gap-2">
        <button className="btn-primary" disabled={!valid || busy} onClick={save}>{busy ? "Saving…" : "Save"}</button>
        <button className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
