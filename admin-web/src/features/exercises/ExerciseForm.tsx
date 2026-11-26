"use client";
import { useState } from "react";
import { ErrorBox } from "@/components/StateViews";
import { api } from "@/lib/api";
import { ANIMATION_LABEL, DOMAIN_LABEL, DOMAINS, type AnimationKey, type Domain, type Exercise, type ExerciseInput } from "@/lib/types";

const EMPTY: ExerciseInput = {
  title: "",
  short_summary: "",
  instructions_json: [""],
  what_to_watch_for: "",
  duration_minutes: 3,
  domain: "motor",
  materials: [],
  media_url: null,
  is_free_preview: false,
  animation_key: null,
};

export function ExerciseForm({
  initial,
  onSaved,
  onCancel,
}: {
  initial?: Exercise;
  onSaved: (e: Exercise) => void;
  onCancel: () => void;
}) {
  const [f, setF] = useState<ExerciseInput>(initial ? { ...initial } : EMPTY);
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = <K extends keyof ExerciseInput>(k: K, v: ExerciseInput[K]) => setF({ ...f, [k]: v });

  const steps = f.instructions_json;
  const valid = f.title.trim() && steps.some((s) => s.trim()) && f.duration_minutes >= 1 && f.duration_minutes <= 15;

  async function upload(file: File) {
    setUploading(true);
    setError(null);
    try {
      const { upload_url, public_url } = await api.uploadUrl(file.name, file.type);
      const res = await fetch(upload_url, { method: "PUT", headers: { "Content-Type": file.type }, body: file });
      if (!res.ok) throw new Error(`Upload failed (${res.status})`);
      set("media_url", public_url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function save() {
    setBusy(true);
    setError(null);
    const body: ExerciseInput = {
      ...f,
      instructions_json: steps.map((s) => s.trim()).filter(Boolean),
      materials: f.materials.map((m) => m.trim()).filter(Boolean),
    };
    try {
      onSaved(initial ? await api.updateExercise(initial.id, body) : await api.createExercise(body));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card space-y-4">
      <h2 className="font-semibold">{initial ? "Edit exercise" : "New exercise"}</h2>
      {error && <ErrorBox message={error} />}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="md:col-span-2">
          <label className="label">Title</label>
          <input className="input" value={f.title} maxLength={160} onChange={(e) => set("title", e.target.value)} />
        </div>
        <div className="md:col-span-2">
          <label className="label">Short summary</label>
          <input className="input" value={f.short_summary} maxLength={300} onChange={(e) => set("short_summary", e.target.value)} />
        </div>
        <div>
          <label className="label">Domain</label>
          <select className="input" value={f.domain} onChange={(e) => set("domain", e.target.value as Domain)}>
            {DOMAINS.map((d) => <option key={d} value={d}>{DOMAIN_LABEL[d]}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Duration (minutes, 1–15)</label>
          <input type="number" min={1} max={15} className="input" value={f.duration_minutes} onChange={(e) => set("duration_minutes", Number(e.target.value))} />
        </div>
      </div>

      <div>
        <label className="label">Numbered steps</label>
        <ol className="space-y-2">
          {steps.map((s, i) => (
            <li key={i} className="flex gap-2">
              <span className="w-6 pt-2 text-right text-sm text-slate-500">{i + 1}.</span>
              <input className="input" value={s} onChange={(e) => set("instructions_json", steps.map((x, j) => (j === i ? e.target.value : x)))} />
              <button className="btn-secondary" onClick={() => set("instructions_json", steps.filter((_, j) => j !== i))} disabled={steps.length === 1}>✕</button>
            </li>
          ))}
        </ol>
        <button className="btn-secondary mt-2" onClick={() => set("instructions_json", [...steps, ""])}>+ Add step</button>
      </div>

      <div>
        <label className="label">What to watch for</label>
        <textarea className="input" rows={2} value={f.what_to_watch_for} onChange={(e) => set("what_to_watch_for", e.target.value)} />
      </div>
      <div>
        <label className="label">Materials (comma-separated)</label>
        <input className="input" value={f.materials.join(", ")} onChange={(e) => set("materials", e.target.value.split(","))} />
      </div>
      <div>
        <label className="label">Media (15–30s video or illustration)</label>
        <div className="flex flex-wrap items-center gap-3">
          <input type="file" accept="video/mp4,video/quicktime,video/webm,image/png,image/jpeg,image/webp,image/gif" onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} disabled={uploading} />
          {uploading && <span className="text-sm text-slate-500">Uploading…</span>}
          {f.media_url && (
            <>
              <a className="truncate text-sm text-calm-600 underline" href={f.media_url} target="_blank" rel="noreferrer">{f.media_url}</a>
              <button className="btn-secondary" onClick={() => set("media_url", null)}>Remove</button>
            </>
          )}
        </div>
      </div>
      <div>
        <label className="label">App animation</label>
        <select
          className="input"
          value={f.animation_key ?? ""}
          onChange={(e) => set("animation_key", (e.target.value || null) as AnimationKey | null)}
        >
          <option value="">Automatic (based on domain)</option>
          {(Object.keys(ANIMATION_LABEL) as AnimationKey[]).map((k) => (
            <option key={k} value={k}>{ANIMATION_LABEL[k]}</option>
          ))}
        </select>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={f.is_free_preview} onChange={(e) => set("is_free_preview", e.target.checked)} />
        Free preview (visible without a subscription)
      </label>
      <div className="flex gap-2">
        <button className="btn-primary" disabled={!valid || busy || uploading} onClick={save}>{busy ? "Saving…" : "Save"}</button>
        <button className="btn-secondary" onClick={onCancel}>Cancel</button>
      </div>
    </div>
  );
}
