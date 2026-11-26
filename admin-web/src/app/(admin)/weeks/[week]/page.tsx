"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ErrorBox } from "@/components/StateViews";
import { WeekEditor } from "@/features/weeks/WeekEditor";
import { MAX_WEEK, MIN_WEEK } from "@/lib/types";

export default function WeekPage() {
  const { week } = useParams<{ week: string }>();
  const n = Number(week);
  if (!Number.isInteger(n) || n < MIN_WEEK || n > MAX_WEEK) {
    return <ErrorBox message={`Week must be between ${MIN_WEEK} and ${MAX_WEEK}.`} />;
  }
  return (
    <>
      <div className="mb-6 flex items-center justify-between">
        <Link href="/weeks" className="text-sm text-calm-600 hover:underline">← All weeks</Link>
        <div className="flex gap-2">
          {n > MIN_WEEK && <Link className="btn-secondary" href={`/weeks/${n - 1}`}>← Week {n - 1}</Link>}
          {n < MAX_WEEK && <Link className="btn-secondary" href={`/weeks/${n + 1}`}>Week {n + 1} →</Link>}
        </div>
      </div>
      <WeekEditor key={n} weekNumber={n} />
    </>
  );
}
