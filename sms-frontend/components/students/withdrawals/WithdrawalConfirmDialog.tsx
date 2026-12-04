"use client";

import { AlertTriangle } from "lucide-react";
import { Modal, inputClass } from "@/components/exams/ExamUi";

export function WithdrawalConfirmDialog({
  mode,
  reason,
  onReasonChange,
  onClose,
  onConfirm,
  busy,
}: {
  mode: "withdraw" | "reverse" | null;
  reason: string;
  onReasonChange: (value: string) => void;
  onClose: () => void;
  onConfirm: () => void;
  busy: boolean;
}) {
  if (!mode) return null;
  const reverse = mode === "reverse";
  return <Modal busy={busy} title={reverse ? "Reverse withdrawal" : "Confirm withdrawal"} onClose={onClose}><div className="flex gap-3"><span className="rounded-full bg-amber-100 p-2.5 text-amber-700 dark:bg-amber-400/10 dark:text-amber-300"><AlertTriangle size={19} /></span><div><p className="text-sm font-medium text-slate-800 dark:text-slate-100">{reverse ? "This will restore the student's enrollment." : "This will end the student's enrollment for this session."}</p><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Student history and existing fee balances will remain saved.</p></div></div>{reverse && <label className="mt-4 block text-xs font-semibold text-slate-600 dark:text-slate-300">Reason for reversal<textarea rows={3} value={reason} onChange={(event) => onReasonChange(event.target.value)} className={`${inputClass} mt-1.5`} /></label>}<div className="mt-6 flex justify-end gap-2 border-t border-slate-100 pt-4 dark:border-white/10"><button type="button" disabled={busy} onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-600 dark:border-white/10 dark:text-slate-300">Cancel</button><button type="button" disabled={busy} onClick={onConfirm} className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700">{reverse ? "Confirm reversal" : "Confirm withdrawal"}</button></div></Modal>;
}
