"use client";
import { useEffect, useState } from "react";
import { AsyncView, Empty, ErrorBox } from "@/components/StateViews";
import { api } from "@/lib/api";
import type { AdminParentDetail } from "@/lib/types";
import { useAsync } from "@/lib/useAsync";

const PAGE = 50;
const STATUS: Record<string, string> = { trial: "Free trial", active: "Paid", cancelled: "Cancelled", expired: "Ended", none: "Free" };

function when(iso: string | null) {
  if (!iso) return "–";
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function ParentsPage() {
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [openId, setOpenId] = useState<number | null>(null);
  const { state, reload } = useAsync(() => api.listParents(query, offset, PAGE), [query, offset]);

  // Search as you type, after a short pause.
  useEffect(() => {
    const t = setTimeout(() => {
      setOffset(0);
      setQuery(q);
    }, 300);
    return () => clearTimeout(t);
  }, [q]);

  return (
    <>
      <h1 className="h1">Parents</h1>
      <input className="input mb-4 max-w-md" placeholder="Search by e-mail" value={q} onChange={(e) => setQ(e.target.value)} />
      <AsyncView state={state} onRetry={reload}>
        {(page) =>
          page.items.length === 0 ? (
            <Empty title={query ? "No parent matches this e-mail" : "No parents yet"} />
          ) : (
            <div className="space-y-3">
              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 text-left text-slate-500">
                    <tr>
                      <th className="px-4 py-2 font-medium">E-mail</th>
                      <th className="px-4 py-2 font-medium">Joined</th>
                      <th className="px-4 py-2 font-medium">Last active</th>
                      <th className="px-4 py-2 font-medium">Babies</th>
                      <th className="px-4 py-2 font-medium">Plan</th>
                      <th className="px-4 py-2 font-medium">Language</th>
                    </tr>
                  </thead>
                  <tbody>
                    {page.items.map((p) => (
                      <tr key={p.id} className="cursor-pointer border-t border-slate-100 hover:bg-calm-50" onClick={() => setOpenId(p.id)}>
                        <td className="px-4 py-2">
                          {p.email}
                          {p.google && <span className="ml-2 rounded bg-slate-100 px-1.5 text-xs text-slate-600">Google</span>}
                        </td>
                        <td className="px-4 py-2 text-slate-600">{when(p.created_at)}</td>
                        <td className="px-4 py-2 text-slate-600">{when(p.last_active_at)}</td>
                        <td className="px-4 py-2 tabular-nums">{p.babies}</td>
                        <td className="px-4 py-2">
                          <span className={p.has_premium ? "font-medium text-calm-700" : "text-slate-600"}>
                            {p.has_premium ? "Premium" : STATUS[p.subscription_status] ?? p.subscription_status}
                          </span>
                        </td>
                        <td className="px-4 py-2 text-slate-600">{p.locale ?? "–"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex items-center justify-between text-sm text-slate-600">
                <span>
                  {offset + 1}–{offset + page.items.length} of {page.total}
                </span>
                <div className="flex gap-2">
                  <button className="btn-secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
                    Previous
                  </button>
                  <button className="btn-secondary" disabled={offset + PAGE >= page.total} onClick={() => setOffset(offset + PAGE)}>
                    Next
                  </button>
                </div>
              </div>
            </div>
          )
        }
      </AsyncView>
      {openId !== null && (
        <ParentPanel
          id={openId}
          onClose={() => setOpenId(null)}
          onChanged={() => void reload()}
          onDeleted={() => {
            setOpenId(null);
            void reload();
          }}
        />
      )}
    </>
  );
}

function ParentPanel({ id, onClose, onChanged, onDeleted }: { id: number; onClose: () => void; onChanged: () => void; onDeleted: () => void }) {
  const { state, reload, set } = useAsync(() => api.getParent(id), [id]);
  const [days, setDays] = useState(30);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<AdminParentDetail | void>) {
    setBusy(true);
    setError(null);
    try {
      const out = await action();
      if (out) set(out);
      onChanged();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-20 flex justify-end bg-black/30" onClick={onClose}>
      <aside className="h-full w-full max-w-lg overflow-y-auto bg-white p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-xl font-semibold">Parent</h2>
          <button className="btn-secondary" onClick={onClose}>Close</button>
        </div>
        {error && <div className="mb-4"><ErrorBox message={error} /></div>}
        <AsyncView state={state} onRetry={reload}>
          {(p) => (
            <div className="space-y-5 text-sm">
              <div className="space-y-1">
                <p className="text-base font-medium">{p.email}</p>
                <p className="text-slate-600">Joined {when(p.created_at)} · last active {when(p.last_active_at)}</p>
                <p className="text-slate-600">
                  Signs in with {[p.has_password && "password", p.google && "Google"].filter(Boolean).join(" and ") || "–"}
                  {" · "}language {p.locale ?? "–"} · {p.devices} device{p.devices === 1 ? "" : "s"} for notifications
                </p>
              </div>

              <div className="card">
                <p className="mb-2 font-medium">Babies</p>
                {p.babies.length === 0 ? (
                  <p className="text-slate-500">No baby yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {p.babies.map((b) => (
                      <li key={b.id}>
                        <span className="font-medium">{b.name}</span>, born {b.birth_date}
                        {b.is_premature && " (premature)"} · week {b.active_week ?? "–"} · {b.exercises_done} activities done ·{" "}
                        {b.care_logs} care entries
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="card space-y-3">
                <p className="font-medium">Plan</p>
                <p>
                  {p.has_premium ? "Premium" : "Free"}
                  {p.subscription_status !== "none" && ` · ${STATUS[p.subscription_status] ?? p.subscription_status}`}
                  {p.subscription_provider && ` · ${p.subscription_provider === "admin" ? "given by an admin" : "store purchase"}`}
                  {p.expires_at && ` · until ${when(p.expires_at)}`}
                </p>
                {p.subscription_provider === "revenuecat" && p.has_premium ? (
                  <p className="text-slate-500">A store subscription is managed in Google Play or the App Store.</p>
                ) : (
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="number" min={1} max={3650} className="input w-24" value={days}
                      onChange={(e) => setDays(Number(e.target.value))}
                    />
                    <span>days</span>
                    <button className="btn-primary" disabled={busy || days < 1 || days > 3650}
                      onClick={() => run(() => api.grantPremium(p.id, { days }))}>
                      {p.has_premium && p.subscription_provider === "admin" ? "Change free premium" : "Give free premium"}
                    </button>
                    {p.has_premium && p.subscription_provider === "admin" && (
                      <button className="btn-secondary" disabled={busy} onClick={() => run(() => api.revokePremium(p.id))}>
                        End it now
                      </button>
                    )}
                  </div>
                )}
              </div>

              <div className="card space-y-2 border-red-200">
                <p className="font-medium text-red-800">Delete account</p>
                <p className="text-slate-600">
                  Deletes the account and all its data: babies, progress, calendar and care log. It can&apos;t be undone. A store
                  subscription isn&apos;t cancelled by this.
                </p>
                <button
                  className="btn-danger" disabled={busy}
                  onClick={() => {
                    if (window.confirm(`Delete ${p.email} and all its data for good?`)) void run(async () => {
                      await api.deleteParent(p.id);
                      onDeleted();
                    });
                  }}
                >
                  Delete this account
                </button>
              </div>
            </div>
          )}
        </AsyncView>
      </aside>
    </div>
  );
}
