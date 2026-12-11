"use client";
import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";
import { Modal, inputClass, secondaryButtonClass } from "@/components/exams/ExamUi";

type Audit = { id: number; action: string; actor_id: number; created_at: string; details: string };
export function PayrollPaymentDetails({paymentId, onClose, onChanged}: {paymentId: number; onClose: () => void; onChanged: () => void}) {
  const [events, setEvents] = useState<Audit[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [revision, setRevision] = useState(0);
  const admin = useAuthStore(state => state.user?.org_role === "admin");
  useEffect(() => {
    let active = true;
    setLoading(true); setError(false);
    api.get<Audit[]>(`/payroll/payments/${paymentId}/audit`).then(r => {if(active) setEvents(r.data);}).catch(() => {if(active) setError(true);}).finally(() => {if(active) setLoading(false);});
    return () => {active = false;};
  }, [paymentId, revision]);
  async function reverse() {
    setBusy(true);
    try { await api.post(`/payroll/payments/${paymentId}/reverse`, {reason}); toast.success("Payment record reversed; no funds were moved"); onChanged(); onClose(); }
    catch {toast.error("Could not reverse this payment record. Reload its current status.");}
    finally {setBusy(false);}
  }
  return <Modal title="Payment audit history" onClose={() => !busy && onClose()}>
    {loading ? <p role="status">Loading payment history…</p> : error ? <p role="alert">Could not load history. <button onClick={() => setRevision(value => value + 1)}>Retry</button></p> : events.length === 0 ? <p>Legacy payment: audit details were not recorded. Use existing payment history for its original amount and date.</p> : <ol className="space-y-4">{events.map(event => <li key={event.id} className="rounded-lg border border-slate-200 p-3 dark:border-white/10"><p className="font-semibold">{event.action} · User {event.actor_id}</p><p className="text-xs text-slate-500">{new Date(event.created_at).toLocaleString()}</p><pre className="mt-2 whitespace-pre-wrap break-words text-xs">{JSON.stringify(JSON.parse(event.details), null, 2)}</pre></li>)}</ol>}
    {admin && !loading && !error && <div className="mt-5 border-t border-slate-200 pt-4"><p className="text-sm">Correcting a paid record returns it to pending and preserves the audit trail. It does not reverse a bank transfer.</p><label className="mt-3 block text-sm">Correction reason<textarea value={reason} onChange={event => {setReason(event.target.value); setConfirm(false);}} className={inputClass} /></label><button disabled={busy || reason.trim().length < 3} onClick={() => confirm ? void reverse() : setConfirm(true)} className={`${secondaryButtonClass} mt-3`}>{busy ? "Saving…" : confirm ? "Confirm reversal of payment record" : "Reverse payment record"}</button></div>}
  </Modal>;
}
