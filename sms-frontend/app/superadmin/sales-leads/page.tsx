"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";

const statuses = ["new", "contacted", "interested", "negotiation", "approved", "rejected", "converted", "closed"] as const;
type Status = typeof statuses[number];

type Lead = {
  id: number;
  school_name: string;
  contact_person: string;
  email: string;
  phone: string | null;
  status: Status;
  notes: string | null;
  tenant_id: number | null;
  city: string | null;
  student_count: number | null;
  message: string | null;
  created_at: string;
};

function LeadRow({ lead }: { lead: Lead }) {
  const [status, setStatus] = useState(lead.status);
  const [notes, setNotes] = useState(lead.notes ?? "");
  const cache = useQueryClient();
  const [invite, setInvite] = useState("");
  const create = useMutation({ mutationFn: async () => {
    const { data } = await api.post<{ invitation_token: string }>(`/superadmin/sales-leads/${lead.id}/create-organization`);
    setInvite(`${window.location.origin}/organization/invitations/accept?token=${encodeURIComponent(data.invitation_token)}`);
  }, onSuccess: () => cache.invalidateQueries({ queryKey: ["sales-leads"] }) });
  const save = useMutation({
    mutationFn: () => api.patch("/superadmin/sales-leads/" + lead.id, { status, notes }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["sales-leads"] }),
  });
  return <tr className="border-t border-line align-top">
    <th scope="row" className="p-3 text-start">{lead.school_name}<p className="font-normal">{lead.city ?? "—"} · {lead.student_count ?? "—"} students</p><p className="text-xs font-normal">{new Date(lead.created_at).toLocaleDateString()}</p>{lead.message && <details className="mt-2 font-normal"><summary>Request message</summary><p className="whitespace-pre-wrap">{lead.message}</p></details>}</th>
    <td className="p-3">
      <p>{lead.contact_person}</p>
      <a className="underline" href={"mailto:" + lead.email}>{lead.email}</a>
      {lead.phone && <p>{lead.phone}</p>}
      {lead.phone && <a target="_blank" rel="noopener noreferrer" className="underline" href={`https://wa.me/${lead.phone.replace(/\D/g, "").replace(/^0/, "92")}`}>WhatsApp</a>}
    </td>
    <td className="p-3"><select aria-label={"Status for " + lead.school_name} value={status} onChange={event => setStatus(event.target.value as Status)} className="rounded border border-line bg-input p-2 capitalize">
      {statuses.map(option => <option key={option}>{option}</option>)}
    </select></td>
    <td className="p-3"><textarea aria-label={"Notes for " + lead.school_name} value={notes} maxLength={5000} onChange={event => setNotes(event.target.value)} className="w-full min-w-48 rounded border border-line bg-input p-2" /></td>
    <td className="p-3">
      <button type="button" disabled={save.isPending || (status === lead.status && notes === (lead.notes ?? ""))} onClick={() => save.mutate()} className="rounded-lg bg-accent-soft px-4 py-2 text-accent disabled:opacity-60">Save</button>
      {save.isError && <p role="alert">Could not save changes.</p>}
      {save.isSuccess && <p role="status">Saved.</p>}
      {lead.status === "approved" && !lead.tenant_id && <button disabled={create.isPending} className="mt-2 rounded border border-line p-2" onClick={() => { if (window.confirm(`Create ${lead.school_name} with a three-day trial and invite ${lead.email} as administrator?`)) create.mutate(); }}>Create school & invite admin</button>}
      {create.isError && <p role="alert">{String((create.error as { response?: { data?: { detail?: string } } }).response?.data?.detail ?? "Could not create organization")}</p>}
      {invite && <label className="mt-2 block">Share this single-use invitation privately<input aria-label="Administrator invitation link" readOnly value={invite} className="w-full rounded border border-line bg-input p-2" onFocus={e => e.target.select()} /></label>}
    </td>
  </tr>;
}

export default function SalesLeadsPage() {
  const isAdmin = useAuthStore(state => state.user?.is_superadmin);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const leads = useQuery({
    queryKey: ["sales-leads", search, status],
    queryFn: async ({ signal }) => (await api.get<Lead[]>("/superadmin/sales-leads", { signal, params: { search, status: status || undefined } })).data,
    enabled: Boolean(isAdmin),
  });
  if (!isAdmin) return <p className="p-6">Super Admin access is required.</p>;

  return <main className="mx-auto max-w-7xl space-y-5 p-6">
    <Link href="/superadmin" className="text-accent underline">Super Admin organizations</Link>
    <h1 className="text-3xl font-bold">Sales Leads</h1>
    <div className="flex flex-wrap gap-4">
      <label className="grid gap-1">Search schools<input value={search} onChange={event => setSearch(event.target.value)} className="rounded border border-line bg-input p-2" /></label>
      <label className="grid gap-1">Filter by status<select value={status} onChange={event => setStatus(event.target.value)} className="rounded border border-line bg-input p-2 capitalize">
        <option value="">All statuses</option>
        {statuses.map(option => <option key={option}>{option}</option>)}
      </select></label>
    </div>
    {leads.isPending ? <p role="status">Loading leads…</p> : leads.isError ? <p role="alert">Could not load sales leads. <button className="underline" onClick={() => void leads.refetch()}>Try again</button></p> : !leads.data.length ? <p>No matching sales leads.</p> :
      <div className="overflow-auto rounded-xl border border-line bg-surface">
        <table className="w-full text-start text-sm">
          <thead className="bg-muted"><tr>{["School", "Contact", "Status", "Notes", "Actions"].map(label => <th key={label} scope="col" className="p-3 text-start">{label}</th>)}</tr></thead>
          <tbody>{leads.data.map(lead => <LeadRow key={lead.id} lead={lead} />)}</tbody>
        </table>
      </div>}
  </main>;
}
