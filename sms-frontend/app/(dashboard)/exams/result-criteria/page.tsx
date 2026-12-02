"use client";

import { useEffect, useState, type FormEvent } from "react";
import { isAxiosError } from "axios";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";
import { primaryButtonClass, inputClass } from "@/components/exams/ExamUi";

type Criteria = { pass_percentage: number; promotion_percentage: number | null; allowed_failed_subjects: number; require_compulsory_subjects_pass: boolean };

export default function ResultCriteriaPage() {
  const orgId = useAuthStore((state) => state.user?.org_id);
  return <main className="min-h-full bg-white p-4 dark:bg-[#0D1117] sm:p-6 md:p-8">
    <header className="mb-6"><h1 className="text-2xl font-bold text-slate-900 dark:text-slate-50">Result Criteria</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Configure the passing and promotion rules for your school.</p></header>
    {orgId && <SchoolCriteria key={orgId} />}
  </main>;
}

function SchoolCriteria() {
  const [criteria, setCriteria] = useState<Criteria | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const request = new AbortController();
    api.get<Criteria>("/result-criteria", { signal: request.signal })
      .then(({ data }) => { if (!request.signal.aborted) setCriteria(data); })
      .catch(() => { if (!request.signal.aborted) setLoadFailed(true); });
    return () => request.abort();
  }, [attempt]);

  if (loadFailed) return <p role="alert">Could not load result criteria. <button className="underline" onClick={() => {
    setLoadFailed(false);
    setAttempt(value => value + 1);
  }}>Retry</button></p>;
  if (!criteria) return <p role="status">Loading criteria…</p>;
  return <CriteriaForm initial={criteria} />;
}

function CriteriaForm({ initial }: { initial: Criteria }) {
  const role = useAuthStore((state) => state.user?.org_role);
  const [form, setForm] = useState<Criteria>(initial);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  const save = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); if (saving || role !== "admin") return;
    setSaving(true); setError(""); setSaved(false);
    try { const { data } = await api.put<Criteria>("/result-criteria", form); setForm(data); setSaved(true); }
    catch (cause) {
      const detail = isAxiosError(cause) ? cause.response?.data?.detail : null;
      setError(typeof detail === "string" ? detail : "Could not save result criteria. Please try again.");
    } finally { setSaving(false); }
  };
  const update = <K extends keyof Criteria>(key: K, value: Criteria[K]) => setForm((current) => ({ ...current, [key]: value }));
  const field = (label: string, key: "pass_percentage" | "promotion_percentage" | "allowed_failed_subjects", max = 100) => <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">
    {label}<span className="mt-1.5 block"><input aria-label={label} className={inputClass} type="number" required={key !== "promotion_percentage"} min={0} max={max} step={key === "allowed_failed_subjects" ? 1 : "0.01"}
      value={form[key] ?? ""} onChange={(event) => update(key, event.target.value === "" && key === "promotion_percentage" ? null : Number(event.target.value) as Criteria[typeof key])} /></span>
  </label>;

  return <form onSubmit={(event) => void save(event)} className="max-w-2xl space-y-5 rounded-2xl border border-slate-200 p-5 dark:border-white/10 sm:p-6">
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700 dark:bg-red-500/10 dark:text-red-300">{error}</p>}
      {saved && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300">Result criteria saved.</p>}
      <div className="grid gap-5 sm:grid-cols-2">{field("Pass Percentage (%)", "pass_percentage")}{field("Promotion Percentage (%)", "promotion_percentage")}{field("Allowed Failed Subjects", "allowed_failed_subjects", 1000)}</div>
      <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-4 dark:border-white/10"><input type="checkbox" checked={form.require_compulsory_subjects_pass} onChange={(event) => update("require_compulsory_subjects_pass", event.target.checked)} className="mt-1 h-4 w-4 accent-[#8B6DF2]" />
        <span><span className="block text-sm font-semibold text-slate-800 dark:text-slate-100">Require compulsory subjects to pass</span><span className="mt-1 block text-xs text-slate-500 dark:text-slate-400">A student fails if they do not meet the pass marks in any subject marked compulsory.</span></span>
      </label>
      {role !== "admin" && <p className="text-sm text-slate-500">Only school administrators can update these criteria.</p>}
      <div className="flex justify-end border-t border-slate-100 pt-4 dark:border-white/10"><button className={primaryButtonClass} type="submit" disabled={saving || role !== "admin"}>{saving ? "Saving…" : "Save Criteria"}</button></div>
    </form>;
}
