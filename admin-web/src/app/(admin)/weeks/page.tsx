"use client";
import Link from "next/link";
import { useState } from "react";
import { AsyncView } from "@/components/StateViews";
import { api } from "@/lib/api";
import { useAsync } from "@/lib/useAsync";

type Filter = "all" | "published" | "draft";

export default function WeeksPage() {
  const { state, reload } = useAsync(api.listWeeks);
  const [filter, setFilter] = useState<Filter>("all");

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">0–52 week roadmap</h1>
        <div className="flex gap-1 rounded-lg bg-white p-1 shadow-sm">
          {(["all", "published", "draft"] as Filter[]).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`rounded-md px-3 py-1 text-sm capitalize ${filter === f ? "bg-calm-100 text-calm-700" : "text-slate-600"}`}
            >
              {f}
            </button>
          ))}
        </div>
      </div>
      <AsyncView state={state} onRetry={reload}>
        {(weeks) => (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {weeks
              .filter((w) => filter === "all" || (filter === "published") === w.is_published)
              .map((w) => (
                <Link key={w.week_number} href={`/weeks/${w.week_number}`} className="card block transition hover:border-calm-500">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Week {w.week_number}</span>
                    <span className={`rounded-full px-2 py-0.5 text-xs ${w.is_published ? "bg-calm-100 text-calm-700" : "bg-slate-100 text-slate-500"}`}>
                      {w.is_published ? "Published" : "Draft"}
                    </span>
                  </div>
                  <p className="mt-2 line-clamp-2 font-medium">{w.title}</p>
                  <p className="mt-2 text-xs text-slate-500">
                    {w.steps_count} steps · {w.exercises_count} exercises
                  </p>
                </Link>
              ))}
          </div>
        )}
      </AsyncView>
    </>
  );
}
