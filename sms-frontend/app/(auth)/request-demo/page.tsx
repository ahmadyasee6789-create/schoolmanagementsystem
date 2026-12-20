"use client";
import { useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { api } from "@/app/lib/api";
import AuthPage, { authStyles as styles } from "@/components/auth/AuthPage";

export default function RequestDemoPage() {
  const lock = useRef(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current) return;
    lock.current = true; setBusy(true); setError("");
    const form = new FormData(event.currentTarget);
    try {
      await api.post("/school-requests", { ...Object.fromEntries(form), student_count: form.get("student_count") ? Number(form.get("student_count")) : null });
      setDone(true);
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: unknown } } }).response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Could not submit your request. Please check the fields and try again.");
    } finally { lock.current = false; setBusy(false); }
  }
  return <AuthPage headingId="request-heading" signup><h1 id="request-heading">Request a Schoolix demo</h1><p>Tell us about your school. Our team will contact you to arrange onboarding.</p>{done ? <p role="status">Thank you! Your request has been received. Our team will contact you.</p> : <form className={styles.form} onSubmit={submit} aria-busy={busy}><fieldset disabled={busy} className="grid gap-4 border-0 p-0 sm:grid-cols-2">{[
    ["school_name", "School name", "text", true, 200], ["contact_person", "Contact person", "text", true, 200], ["email", "Email", "email", true, 254], ["phone", "Phone / WhatsApp", "tel", true, 40], ["city", "City", "text", true, 120], ["student_count", "Approximate students (optional)", "number", false, undefined],
  ].map(([name, label, type, required, max]) => <label key={String(name)} className="grid gap-1 text-sm font-medium">{label}<input name={String(name)} type={String(type)} required={Boolean(required)} maxLength={max as number | undefined} min={type === "number" ? 0 : undefined} max={type === "number" ? 1000000 : undefined} className="rounded-lg border border-line bg-input p-3" /></label>)}<label className="grid gap-1 text-sm font-medium sm:col-span-2">Message (optional)<textarea name="message" maxLength={3000} className="min-h-24 rounded-lg border border-line bg-input p-3" /></label></fieldset>{error && <p role="alert" className="text-red-600">{error}</p>}<button type="submit" disabled={busy} className="rounded-lg bg-action p-3 font-semibold text-on-action disabled:opacity-60">{busy ? "Submitting…" : "Request Demo"}</button></form>}<p className="mt-5 text-sm">Already use Schoolix? <Link className="text-brand-link underline" href="/signin">Log in</Link></p></AuthPage>;
}
