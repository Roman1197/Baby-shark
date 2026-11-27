"use client";
import { useEffect, useMemo, useState } from "react";
import { ErrorBox } from "@/components/StateViews";
import { TRANSLATION_LOCALES, type LocaleCode, type Translations } from "@/lib/types";

export type FieldKind = "text" | "textarea" | "lines";
export interface TranslatableField {
  /** Flat key. For nested items (week steps) use e.g. "step:12:title". */
  key: string;
  label: string;
  kind: FieldKind;
}

type Values = Record<string, string>; // lines are edited as newline-joined text

function toText(v: unknown): string {
  if (Array.isArray(v)) return v.join("\n");
  return typeof v === "string" ? v : "";
}

/** Read a flat key from the translations object (supports "step:<id>:<field>" via the getter). */
export type Getter = (locale: LocaleCode, key: string) => unknown;

/**
 * Language tabs for translating one content item. English (the main fields) is shown read-only
 * beside each input as the reference. Inputs switch to RTL for Hebrew and Arabic.
 */
export function TranslationPanel({
  fields,
  english,
  get,
  onSave,
}: {
  fields: TranslatableField[];
  english: Record<string, unknown>;
  get: Getter;
  onSave: (locale: LocaleCode, values: Record<string, string | string[]>) => Promise<void>;
}) {
  const [locale, setLocale] = useState<LocaleCode>(TRANSLATION_LOCALES[0].code);
  const load = (loc: LocaleCode): Values => Object.fromEntries(fields.map((f) => [f.key, toText(get(loc, f.key))]));
  const [values, setValues] = useState<Values>(() => load(locale));
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Reload only when switching language. `get` is a new function on every parent render,
  // so depending on it would wipe what the admin is typing.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setValues(load(locale)); setSaved(false); setError(null); }, [locale]);

  const meta = TRANSLATION_LOCALES.find((l) => l.code === locale)!;
  const completeness = useMemo(
    () => Object.fromEntries(TRANSLATION_LOCALES.map((l) => [l.code, fields.filter((f) => toText(get(l.code, f.key)).trim()).length])),
    [fields, get],
  );

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const out: Record<string, string | string[]> = {};
      for (const f of fields) {
        const v = values[f.key] ?? "";
        out[f.key] = f.kind === "lines" ? v.split("\n").map((s) => s.trim()).filter(Boolean) : v.trim();
      }
      await onSave(locale, out);
      setSaved(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card space-y-4">
      <div>
        <h2 className="font-semibold">Translations</h2>
        <p className="text-sm text-slate-500">
          English is the source. Leave a field empty to fall back to English in the app.
        </p>
      </div>
      <div className="flex flex-wrap gap-1">
        {TRANSLATION_LOCALES.map((l) => {
          const done = completeness[l.code];
          return (
            <button
              key={l.code}
              onClick={() => setLocale(l.code)}
              className={`rounded-md px-3 py-1.5 text-sm ${locale === l.code ? "bg-calm-100 font-medium text-calm-700" : "bg-white text-slate-600 hover:bg-slate-50"} border border-slate-200`}
            >
              {l.name}
              <span className={`ml-2 text-xs ${done === fields.length ? "text-calm-600" : "text-slate-400"}`}>
                {done}/{fields.length}
              </span>
            </button>
          );
        })}
      </div>
      {error && <ErrorBox message={error} />}
      <div className="space-y-4">
        {fields.map((f) => (
          <div key={f.key} className="grid gap-2 md:grid-cols-2">
            <div>
              <p className="label">{f.label} <span className="font-normal text-slate-400">(English)</span></p>
              <p className="whitespace-pre-line rounded-md bg-slate-50 p-2 text-sm text-slate-600">{toText(english[f.key]) || "—"}</p>
            </div>
            <div>
              <label className="label" htmlFor={`${locale}-${f.key}`}>{f.label} ({meta.name})</label>
              {f.kind === "text" ? (
                <input
                  id={`${locale}-${f.key}`}
                  dir={meta.rtl ? "rtl" : "ltr"}
                  lang={locale}
                  className="input"
                  value={values[f.key] ?? ""}
                  onChange={(e) => { setSaved(false); setValues({ ...values, [f.key]: e.target.value }); }}
                />
              ) : (
                <textarea
                  id={`${locale}-${f.key}`}
                  dir={meta.rtl ? "rtl" : "ltr"}
                  lang={locale}
                  className="input"
                  rows={f.kind === "lines" ? 4 : 3}
                  placeholder={f.kind === "lines" ? "One item per line" : undefined}
                  value={values[f.key] ?? ""}
                  onChange={(e) => { setSaved(false); setValues({ ...values, [f.key]: e.target.value }); }}
                />
              )}
            </div>
          </div>
        ))}
      </div>
      <div className="flex items-center gap-3">
        <button className="btn-primary" onClick={save} disabled={busy}>{busy ? "Saving…" : `Save ${meta.name}`}</button>
        {saved && <span className="text-sm text-calm-600">Saved</span>}
      </div>
    </section>
  );
}
