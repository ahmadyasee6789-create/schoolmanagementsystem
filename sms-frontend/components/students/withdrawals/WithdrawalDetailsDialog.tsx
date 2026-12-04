"use client";

import { ArrowLeftRight, UserRound } from "lucide-react";
import { Modal } from "@/components/exams/ExamUi";
import type { WithdrawalRecord } from "./types";

export function WithdrawalDetailsDialog({
  record,
  busy,
  onClose,
  onReverse,
  onClearance,
}: {
  record: WithdrawalRecord | null;
  busy: boolean;
  onClose: () => void;
  onReverse: () => void;
  onClearance: (field: "fee_cleared" | "library_cleared" | "documents_cleared", checked: boolean) => void;
}) {
  if (!record) return null;
  return <Modal size="md" title="Withdrawal details" onClose={onClose}>
    <div className="mb-5 flex items-center gap-3 rounded-xl bg-slate-50 p-4 dark:bg-white/[0.03]">
      <span className="rounded-full bg-violet-100 p-3 text-violet-600 dark:bg-violet-400/10 dark:text-violet-300"><UserRound size={20} /></span>
      <div><h3 className="font-semibold text-slate-900 dark:text-white">{record.student_name}</h3><p className="text-sm text-slate-500">Admission no. {record.admission_no}</p></div>
    </div>
    <div className="grid gap-5 sm:grid-cols-2">
      <Section title="Student information" icon={UserRound} rows={[["Admission number", record.admission_no], ["Student name", record.student_name], ["Class / section", record.class_name ?? "—"]]} />
      <Section title="Withdrawal information" icon={ArrowLeftRight} rows={[["Academic session", record.session_name], ["Withdrawal date", formatDate(record.withdrawal_date)], ["Last attendance", formatDate(record.last_attendance_date)], ["Reason", record.reason], ["Destination", record.destination_school ?? "—"], ["Remarks", record.remarks ?? "—"]]} />
      <section className="sm:col-span-2 rounded-xl border border-slate-200 p-4 dark:border-white/10">
        <h4 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Administrative clearance</h4>
        <div className="mt-3 flex flex-wrap gap-4 text-sm text-slate-600 dark:text-slate-300">
          {([["fee_cleared", "Fees"], ["library_cleared", "Library"], ["documents_cleared", "Documents"]] as const).map(([key, label]) => <label key={key} className="flex items-center gap-2"><input type="checkbox" disabled={busy} checked={record.clearance?.[key] ?? false} onChange={(event) => onClearance(key, event.target.checked)} className="rounded border-slate-300 text-violet-600" />{label}</label>)}
        </div>
        <p className="mt-2 text-xs text-slate-500">Outstanding balances remain due unless settled through the fee ledger.</p>
      </section>
      <section className="sm:col-span-2 rounded-xl border border-slate-200 p-4 dark:border-white/10"><h4 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Outstanding fees</h4><p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{record.outstanding_balance > 0 ? `${record.outstanding_balance.toLocaleString()} outstanding` : "No outstanding balance reported."}</p></section>
      <section className="sm:col-span-2 rounded-xl border border-slate-200 p-4 dark:border-white/10"><h4 className="text-sm font-semibold text-slate-800 dark:text-slate-100">Audit history</h4><ul className="mt-2 space-y-2 text-sm text-slate-500 dark:text-slate-400">{record.audit?.length ? record.audit.map((event) => <li key={event.id}>{event.action.replaceAll("_", " ")} · {formatDate(event.created_at)}{event.details ? ` — ${event.details}` : ""}</li>) : <li>Loading audit history…</li>}</ul></section>
    </div>
    {record.status === "withdrawn" && <div className="mt-6 flex justify-end border-t border-slate-100 pt-4 dark:border-white/10"><button type="button" onClick={onReverse} className="rounded-lg border border-amber-200 px-4 py-2 text-sm font-semibold text-amber-700 hover:bg-amber-50 dark:border-amber-400/20 dark:text-amber-300">Reverse withdrawal</button></div>}
  </Modal>;
}

function Section({ title, icon: Icon, rows }: { title: string; icon: typeof UserRound; rows: [string, string][] }) {
  return <section className="rounded-xl border border-slate-200 p-4 dark:border-white/10"><h4 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100"><Icon size={15} className="text-violet-500" />{title}</h4><dl className="space-y-3">{rows.map(([label, value]) => <div key={label}><dt className="text-xs text-slate-500">{label}</dt><dd className="mt-0.5 text-sm font-medium text-slate-800 dark:text-slate-200">{value}</dd></div>)}</dl></section>;
}

function formatDate(value: string | null) { return value ? new Date(value).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "—"; }
