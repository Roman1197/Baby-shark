"use client";
import { AsyncView } from "@/components/StateViews";
import { api } from "@/lib/api";
import { useAsync } from "@/lib/useAsync";

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="card">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-semibold text-calm-700">{value}</p>
    </div>
  );
}

export default function DashboardPage() {
  const { state, reload } = useAsync(api.metrics);
  return (
    <>
      <h1 className="h1">Overview</h1>
      <AsyncView state={state} onRetry={reload}>
        {(m) => {
          const max = Math.max(1, ...m.infants_by_week_bucket.map((b) => b.count));
          return (
            <div className="space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <Stat label="Registered parents" value={m.registered_parents} />
                <Stat label="Babies" value={m.babies_total} />
                <Stat label="Published weeks" value={`${m.published_weeks} / ${m.total_weeks}`} />
                <Stat label="Completed exercises" value={m.completed_exercises} />
              </div>
              <div className="card">
                <p className="mb-4 font-medium">Infants by week</p>
                <div className="space-y-2">
                  {m.infants_by_week_bucket.map((b) => (
                    <div key={b.label} className="flex items-center gap-3 text-sm">
                      <span className="w-28 shrink-0 text-slate-600">{b.label}</span>
                      <div className="h-3 flex-1 rounded-full bg-slate-100">
                        <div className="h-3 rounded-full bg-calm-500" style={{ width: `${(b.count / max) * 100}%` }} />
                      </div>
                      <span className="w-10 text-right tabular-nums">{b.count}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          );
        }}
      </AsyncView>
    </>
  );
}
