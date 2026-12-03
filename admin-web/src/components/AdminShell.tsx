"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { tokens } from "@/lib/api";

const NAV = [
  { href: "/dashboard", label: "Overview" },
  { href: "/parents", label: "Parents" },
  { href: "/weeks", label: "Weeks 0–52" },
  { href: "/exercises", label: "Exercises" },
  { href: "/milestones", label: "Milestones" },
];

/** Client-side guard. The API enforces the admin role on every /admin route anyway. */
export function AdminShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!tokens.access) router.replace("/login");
    else setReady(true);
  }, [router]);

  if (!ready) return null;

  return (
    <div className="min-h-screen md:flex">
      <aside className="border-b border-slate-200 bg-white p-4 md:w-56 md:border-b-0 md:border-r">
        <p className="mb-6 text-lg font-semibold text-calm-700">Baby Shark Admin</p>
        <nav className="flex gap-2 md:flex-col">
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              className={`rounded-md px-3 py-2 text-sm ${
                pathname.startsWith(n.href) ? "bg-calm-100 font-medium text-calm-700" : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {n.label}
            </Link>
          ))}
        </nav>
        <button
          className="mt-6 text-sm text-slate-500 hover:text-slate-800"
          onClick={() => {
            tokens.clear();
            router.replace("/login");
          }}
        >
          Sign out
        </button>
      </aside>
      <main className="flex-1 p-6 md:p-10">{children}</main>
    </div>
  );
}
