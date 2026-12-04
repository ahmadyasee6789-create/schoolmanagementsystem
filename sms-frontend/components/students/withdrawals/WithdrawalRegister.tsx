"use client";

import { Check, Eye, FileText, Filter, Search } from "lucide-react";
import { DataTable } from "@/components/finance/FinanceUi";
import { inputClass } from "@/components/exams/ExamUi";
import type { WithdrawalRecord } from "./types";

export function WithdrawalRegister({
  rows,
  loading,
  error,
  search,
  classroomId,
  reason,
  dateFrom,
  dateTo,
  page,
  totalPages,
  classes,
  onSearch,
  onClassroom,
  onReason,
  onDateFrom,
  onDateTo,
  onClear,
  onPage,
  onRetry,
  onDetails,
}: {
  rows: WithdrawalRecord[];
  loading: boolean;
  error: boolean;
  search: string;
  classroomId: string;
  reason: string;
  dateFrom: string;
  dateTo: string;
  page: number;
  totalPages: number;
  classes: { id: number; name: string }[];
  onSearch: (value: string) => void;
  onClassroom: (value: string) => void;
  onReason: (value: string) => void;
  onDateFrom: (value: string) => void;
  onDateTo: (value: string) => void;
  onClear: () => void;
  onPage: (value: number) => void;
  onRetry: () => void;
  onDetails: (row: WithdrawalRecord) => void;
}) {
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm dark:border-white/10 dark:bg-[#111827]">
      <div className="border-b border-slate-100 px-4 py-4 dark:border-white/10 sm:px-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h2 className="text-sm font-semibold text-slate-900 dark:text-white">Withdrawal register</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Search and filter withdrawal history</p></div>
          <div className="relative w-full sm:max-w-xs"><Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><label className="sr-only" htmlFor="withdrawal-search">Search name or admission number</label><input id="withdrawal-search" value={search} onChange={(event) => onSearch(event.target.value)} placeholder="Search student or admission no." className={`${inputClass} pl-9`} /></div>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
          <label className="sr-only" htmlFor="withdrawal-class">Class and section</label><select id="withdrawal-class" value={classroomId} onChange={(event) => onClassroom(event.target.value)} className={inputClass}><option value="all">All classes</option>{classes.map((classroom) => <option key={classroom.id} value={classroom.id}>{classroom.name}</option>)}</select>
          <label className="sr-only" htmlFor="withdrawal-reason">Withdrawal reason</label><select id="withdrawal-reason" value={reason} onChange={(event) => onReason(event.target.value)} className={inputClass}><option value="all">All reasons</option>{["Transfer to another school", "Relocation", "Family circumstances", "Financial reasons", "Other"].map((item) => <option key={item}>{item}</option>)}</select>
          <label className="sr-only" htmlFor="withdrawal-from">From date</label><input id="withdrawal-from" type="date" aria-label="Withdrawal date from" value={dateFrom} onChange={(event) => onDateFrom(event.target.value)} className={inputClass} />
          <label className="sr-only" htmlFor="withdrawal-to">To date</label><input id="withdrawal-to" type="date" aria-label="Withdrawal date to" value={dateTo} onChange={(event) => onDateTo(event.target.value)} className={inputClass} />
          <button type="button" onClick={onClear} className="flex items-center justify-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 dark:border-white/10 dark:text-slate-300 dark:hover:bg-white/5"><Filter size={15} /> Clear filters</button>
        </div>
      </div>

      {loading ? <LoadingRows /> : error ? <div role="alert" className="m-5 rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700 dark:border-red-400/20 dark:bg-red-400/5 dark:text-red-300"><p className="font-semibold">We couldn’t load withdrawal records.</p><button type="button" onClick={onRetry} className="mt-3 rounded-lg border border-red-200 px-3 py-1.5 font-medium">Retry</button></div> : rows.length === 0 ? <div className="flex flex-col items-center px-6 py-14 text-center"><FileText size={24} className="mb-3 text-slate-400" /><h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">No withdrawal records found</h3><p className="mt-1 text-sm text-slate-500">Try changing the filters or record a withdrawal.</p></div> : <>
        <div className="grid gap-3 p-3 sm:hidden">{rows.map((row) => <article key={row.id} className="rounded-xl border border-slate-200 p-4 dark:border-white/10"><div className="flex items-start justify-between gap-2"><div><p className="font-semibold text-slate-900 dark:text-white">{row.student_name}</p><p className="mt-0.5 text-xs text-slate-500">{row.admission_no} · {row.class_name ?? "—"}</p></div><Status status={row.status} /></div><dl className="mt-3 grid grid-cols-2 gap-2 text-xs"><Data label="Session" value={row.session_name} /><Data label="Withdrawal date" value={formatDate(row.withdrawal_date)} /><Data label="Reason" value={row.reason} /></dl><button type="button" onClick={() => onDetails(row)} className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-violet-600 dark:text-violet-300"><Eye size={14} /> View details</button></article>)}</div>
        <div className="hidden sm:block"><DataTable label="Withdrawal register"><thead className="bg-slate-50 dark:bg-white/[0.03]"><tr>{["Student", "Class / Section", "Academic session", "Withdrawal date", "Reason", "Status", ""].map((heading) => <th key={heading} className="px-4 py-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{heading}</th>)}</tr></thead><tbody>{rows.map((row) => <tr key={row.id} className="border-t border-slate-100 hover:bg-slate-50/70 dark:border-white/5 dark:hover:bg-white/[0.02]"><td className="px-4 py-3"><p className="text-sm font-semibold text-slate-900 dark:text-slate-100">{row.student_name}</p><p className="mt-0.5 text-xs text-slate-500">{row.admission_no}</p></td><td className="px-4 py-3 text-sm text-slate-600 dark:text-slate-300">{row.class_name ?? "—"}</td><td className="px-4 py-3 text-sm text-slate-600 dark:text-slate-300">{row.session_name}</td><td className="px-4 py-3 text-sm text-slate-600 dark:text-slate-300">{formatDate(row.withdrawal_date)}</td><td className="px-4 py-3 text-sm text-slate-600 dark:text-slate-300">{row.reason}</td><td className="px-4 py-3"><Status status={row.status} /></td><td className="px-4 py-3"><button type="button" aria-label={`View ${row.student_name}`} onClick={() => onDetails(row)} className="rounded-lg p-2 text-slate-400 hover:bg-violet-50 hover:text-violet-600"><Eye size={16} /></button></td></tr>)}</tbody></DataTable></div>
      </>}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-4 py-3 text-xs text-slate-500 dark:border-white/10 dark:text-slate-400"><span>{rows.length} records on this page</span><div className="flex items-center gap-2"><button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)} className="rounded-md border border-slate-200 px-2 py-1 disabled:opacity-40 dark:border-white/10">Previous</button><span>Page {page} of {totalPages}</span><button type="button" disabled={page >= totalPages} onClick={() => onPage(page + 1)} className="rounded-md border border-slate-200 px-2 py-1 disabled:opacity-40 dark:border-white/10">Next</button></div></div>
    </section>
  );
}

function LoadingRows() { return <div className="space-y-3 p-5" role="status" aria-label="Loading withdrawal records">{[0, 1, 2, 3].map((value) => <div key={value} className="h-12 animate-pulse rounded-lg bg-slate-100 dark:bg-white/5" />)}</div>; }
function Status({ status }: { status: WithdrawalRecord["status"] }) { return <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-600 dark:bg-white/10 dark:text-slate-300"><Check size={12} />{status === "reversed" ? "Reversed" : "Withdrawn"}</span>; }
function Data({ label, value }: { label: string; value: string }) { return <div><dt className="text-slate-400">{label}</dt><dd className="mt-0.5 font-medium text-slate-700 dark:text-slate-200">{value}</dd></div>; }
function formatDate(value: string | null) { return value ? new Date(`${value.slice(0, 10)}T00:00:00`).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" }) : "—"; }
