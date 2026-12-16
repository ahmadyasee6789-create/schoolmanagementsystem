"use client";

import { useState, type FormEvent } from "react";
import Image from "next/image";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { api } from "@/app/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import EmployeeDialog from "@/components/employees/EmployeeDialog";
import EmployeeEditor from "@/components/employees/EmployeeEditor";
import TemporaryPassword from "@/components/employees/TemporaryPassword";
import { employeeError, employeeHref, type EmployeeDetail } from "@/components/employees/directoryTypes";

export default function EmployeeDetailsPage() {
  const { id } = useParams<{ id: string }>();
  const queries = useQueryClient();
  const [dialog, setDialog] = useState<"edit" | "reset" | "deactivate" | null>(null);
  const [password, setPassword] = useState("");
  const record = useQuery({
    queryKey: ["employee", Number(id)],
    queryFn: async ({ signal }) => (await api.get<EmployeeDetail>("/employees/" + id, { signal })).data,
  });
  const change = useMutation({
    mutationFn: async (action: { reset: true; currentPassword: FormDataEntryValue | null } | { reset: false }) => {
      if (!action.reset) {
        await api.delete("/employees/" + id);
        return;
      }
      const response = await api.post<{ temporary_password: string }>("/employees/" + id + "/reset-password", {
        current_password: action.currentPassword,
      });
      setPassword(response.data.temporary_password);
    },
    gcTime: 0,
    onSuccess: (_result, action) => {
      setDialog(null);
      toast.success(action.reset ? "Temporary password issued" : "Employee deactivated");
      void queries.invalidateQueries({ queryKey: ["employee", Number(id)] });
      void queries.invalidateQueries({ queryKey: ["employee-directory"] });
      change.reset();
    },
    onError: error => { toast.error(employeeError(error)); change.reset(); },
  });

  function reset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    change.mutate({ reset: true, currentPassword: new FormData(event.currentTarget).get("current") });
  }

  if (record.isPending) return <p className="p-8" role="status">Loading employee…</p>;
  if (record.isError) return <section className="space-y-3 p-8">
    <Link href={employeeHref} className="text-brand-link">Back to employees</Link>
    <p role="alert">Could not load this employee.</p>
    <Button variant="outline" onClick={() => void record.refetch()}>Retry</Button>
  </section>;

  const employee = record.data;
  const fields = [
    ["Email", employee.email], ["Phone number", employee.phone], ["CNIC / ID", employee.government_id],
    ["Address", employee.address], ["Date of joining", employee.joining_date],
    ["Login", employee.has_login ? "Configured" : "Requires setup"],
    ["Last sign-in", employee.last_login ? new Date(employee.last_login + "Z").toLocaleString() : "Never"],
  ];

  return <section className="mx-auto max-w-5xl space-y-5 p-4 sm:p-8">
    <Link href={employeeHref} className="text-sm font-medium text-brand-link hover:underline">Back to employees</Link>
    <header className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-line p-5">
      <div className="flex min-w-0 items-center gap-4">
        {employee.profile_photo ? <Image src={employee.profile_photo} width={64} height={64} alt="" unoptimized className="size-16 rounded-full object-cover" />
          : <span aria-hidden="true" className="grid size-16 place-items-center rounded-full bg-brand-soft text-brand-link">{employee.full_name.split(/\s+/).slice(0, 2).map(word => word[0]).join("").toUpperCase()}</span>}
        <div><h1 className="break-words text-2xl font-bold">{employee.full_name}</h1><p className="text-sm capitalize text-secondary">{employee.role} · {employee.status ?? "Unknown"}</p></div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => setDialog("edit")}>{employee.has_login ? "Edit employee" : "Edit and set up login"}</Button>
        {employee.has_login && <Button variant="outline" onClick={() => setDialog("reset")}>Reset password</Button>}
        {employee.status === "active" && <Button variant="destructive" onClick={() => setDialog("deactivate")}>Deactivate</Button>}
      </div>
    </header>
    <dl className="grid gap-5 rounded-xl border border-line p-5 sm:grid-cols-2">
      {fields.map(([label, value]) => <div key={label}>
        <dt className="text-sm font-medium text-secondary">{label}</dt><dd className="mt-1 break-words">{value || "Not provided"}</dd>
      </div>)}
    </dl>
    {dialog === "edit" && <EmployeeDialog title="Edit employee" onClose={() => setDialog(null)}>
      <EmployeeEditor employee={employee} onCancel={() => setDialog(null)} onSaved={saved => {
        setDialog(null);
        setPassword(saved.temporary_password ?? "");
      }} />
    </EmployeeDialog>}
    {dialog === "reset" && <EmployeeDialog title="Reset employee password" onClose={() => setDialog(null)}>
      <form onSubmit={reset} className="space-y-4">
        <p className="text-sm text-secondary">This ends the employee’s existing sessions and issues a temporary password.</p>
        <label className="grid gap-1.5 text-sm font-medium">Your administrator password
          <Input name="current" type="password" autoComplete="current-password" required />
        </label>
        <Button disabled={change.isPending} type="submit">Reset password</Button>
      </form>
    </EmployeeDialog>}
    {dialog === "deactivate" && <EmployeeDialog title="Deactivate employee" onClose={() => setDialog(null)}>
      <p className="mb-4 text-sm text-secondary">Deactivate {employee.full_name} and block their login. Their staff and payroll history is kept.</p>
      <Button variant="destructive" disabled={change.isPending} onClick={() => change.mutate({ reset: false })}>Confirm deactivation</Button>
    </EmployeeDialog>}
    {password && <TemporaryPassword password={password} onClose={() => setPassword("")} />}
  </section>;
}
