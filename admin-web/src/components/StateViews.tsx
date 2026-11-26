"use client";
import type { ReactNode } from "react";
import type { AsyncState } from "@/lib/useAsync";

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-10 text-slate-500" role="status">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-calm-500 border-t-transparent" />
      {label}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800" role="alert">
      <p>{message}</p>
      {onRetry && (
        <button className="btn-secondary mt-3" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 p-8 text-center text-slate-500">
      <p className="font-medium text-slate-700">{title}</p>
      {children && <div className="mt-2 text-sm">{children}</div>}
    </div>
  );
}

/** Render loading or error automatically. Calls children only when the data is ready. */
export function AsyncView<T>({
  state,
  onRetry,
  children,
}: {
  state: AsyncState<T>;
  onRetry?: () => void;
  children: (data: T) => ReactNode;
}) {
  if (state.status === "loading") return <Loading />;
  if (state.status === "error") return <ErrorBox message={state.error} onRetry={onRetry} />;
  return <>{children(state.data)}</>;
}

export function DomainBadge({ domain }: { domain: string }) {
  const color: Record<string, string> = {
    motor: "bg-orange-100 text-orange-800",
    sensory: "bg-indigo-100 text-indigo-800",
    language: "bg-emerald-100 text-emerald-800",
    social: "bg-pink-100 text-pink-800",
  };
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${color[domain] ?? ""}`}>{domain}</span>;
}
