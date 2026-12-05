"use client";
import { AsyncView } from "@/components/StateViews";
import { api } from "@/lib/api";
import { useState } from "react";
import type { AdminMetrics, AdSettings, LabelCount } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <div className="card">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-semibold text-calm-700">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

/** Horizontal bars for a few labelled counts. */
function Bars({ title, rows, names }: { title: string; rows: LabelCount[]; names?: Record<string, string> }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <div className="card">
      <p className="mb-4 font-medium">{title}</p>
      {rows.length === 0 ? (
        <p className="text-sm text-slate-500">No data yet.</p>
      ) : (
        <div className="space-y-2">
          {rows.map((r) => (
            <div key={r.label} className="flex items-center gap-3 text-sm">
              <span className="w-28 shrink-0 text-slate-600">{names?.[r.label] ?? r.label}</span>
              <div className="h-3 flex-1 rounded-full bg-slate-100">
                <div className="h-3 rounded-full bg-calm-500" style={{ width: `${(r.count / max) * 100}%` }} />
              </div>
              <span className="w-12 text-right tabular-nums">{r.count}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Sign-ups per day for the last 30 days, as columns. */
function Signups({ m }: { m: AdminMetrics }) {
  const max = Math.max(1, ...m.signups_by_day.map((d) => d.count));
  const total = m.signups_by_day.reduce((s, d) => s + d.count, 0);
  return (
    <div className="card">
      <div className="mb-4 flex items-baseline justify-between">
        <p className="font-medium">New parents, last 30 days</p>
        <p className="text-sm text-slate-500">{total} in total</p>
      </div>
      <div className="flex h-32 items-end gap-1">
        {m.signups_by_day.map((d) => (
          <div key={d.date} className="group relative flex-1" title={`${d.date}: ${d.count}`}>
            <div className="rounded-t bg-calm-500" style={{ height: `${Math.max(2, (d.count / max) * 128)}px` }} />
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between text-xs text-slate-500">
        <span>{m.signups_by_day[0]?.date}</span>
        <span>{m.signups_by_day[m.signups_by_day.length - 1]?.date}</span>
      </div>
    </div>
  );
}

/** The ad level: applies to every free parent within a minute, without an app update. */
function Ads() {
  const { state, reload } = useAsync(api.getAdSettings);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const save = async (ad_level: AdSettings["ad_level"]) => {
    setSaving(true);
    setError(null);
    try {
      await api.setAdSettings({ ad_level });
      reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't save the ad level.");
    } finally {
      setSaving(false);
    }
  };
  return (
    <div className="card">
      <p className="font-medium">Ads for free parents</p>
      <p className="mt-1 text-sm text-slate-500">
        Applies to everyone within a minute, without an app update. Premium parents never see ads.
      </p>
      <AsyncView state={state} onRetry={reload}>
        {(s) => (
          <div className="mt-4 space-y-2">
            {([
              ["normal", "Normal", "Weeks 0–10: the first activity is free, each other one opens with an ad. Weeks 11–25: one ad opens the week. Weeks 26–52: two ads open the week, then one per activity."],
              ["strict", "Strict", "No free activities: the first activity in weeks 0–10 also needs an ad. Use it only if ad income falls below the server bill."],
            ] as const).map(([value, label, help]) => (
              <label key={value} className="flex cursor-pointer gap-3 rounded-lg border border-slate-200 p-3">
                <input type="radio" name="ad_level" checked={s.ad_level === value} disabled={saving}
                  onChange={() => save(value)} />
                <span>
                  <span className="font-medium">{label}</span>
                  <span className="block text-sm text-slate-500">{help}</span>
                </span>
              </label>
            ))}
            {error && <p className="text-sm text-red-600">{error}</p>}
          </div>
        )}
      </AsyncView>
    </div>
  );
}

const LANGUAGE = { en: "English", he: "Hebrew", ru: "Russian", es: "Spanish", ar: "Arabic", de: "German", fr: "French", it: "Italian", nl: "Dutch", unknown: "Not known yet" };
const CARE = { feeding: "Feeding", diaper: "Diaper", sleep: "Sleep", play: "Play", mood: "Mood", health: "Health note" };
const STATUS = { trial: "Free trial", active: "Paid", cancelled: "Cancelled (runs to end)", expired: "Ended", none: "None" };

export default function DashboardPage() {
  const { state, reload } = useAsync(api.metrics);
  return (
    <>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Overview</h1>
        <button className="btn-secondary" onClick={reload}>Refresh</button>
      </div>
      <AsyncView state={state} onRetry={reload}>
        {(m) => {
          const pct = (n: number) => (m.registered_parents ? `${Math.round((n / m.registered_parents) * 100)}% of parents` : undefined);
          return (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Registered parents" value={m.registered_parents} />
                <Stat label="Active in the last 7 days" value={m.active_parents_7d} hint={`${m.active_parents_30d} in the last 30 days`} />
                <Stat label="Premium now" value={m.premium_parents} hint={[pct(m.premium_parents), m.admin_grants ? `${m.admin_grants} given by admins` : ""].filter(Boolean).join(" · ")} />
                <Stat label="Babies" value={m.babies_total} hint={`${m.premature_babies} premature`} />
              </div>

              <Signups m={m} />

              <Ads />

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Activities done, last 7 days" value={m.completed_exercises_7d} hint={`${m.completed_exercises} in total`} />
                <Stat label="Care log entries, last 7 days" value={m.care_logs_7d} hint={`${m.care_logs_total} in total`} />
                <Stat label="Signed in with Google" value={m.google_parents} hint={pct(m.google_parents)} />
                <Stat label="Published weeks" value={`${m.published_weeks} / ${m.total_weeks}`} />
              </div>

              <div className="grid gap-4 lg:grid-cols-2">
                <Bars title="Infants by week" rows={m.infants_by_week_bucket} />
                <Bars title="Subscriptions" rows={m.subscriptions_by_status} names={STATUS} />
                <Bars title="App language" rows={m.languages} names={LANGUAGE} />
                <Bars title="Care log by kind" rows={m.care_logs_by_kind} names={CARE} />
              </div>
              <p className="text-xs text-slate-500">
                Active means the parent opened the app (sign-in or the app renewing its session, about every 30 minutes
                of use). Activity and language are recorded from this version on.
              </p>
            </div>
          );
        }}
      </AsyncView>
    </>
  );
}
