"use client";

import { useDeferredValue, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { UserPlus } from "lucide-react";
import { api } from "@/app/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import EmployeeDialog from "@/components/employees/EmployeeDialog";
import EmployeeEditor, { selectClass } from "@/components/employees/EmployeeEditor";
import TemporaryPassword from "@/components/employees/TemporaryPassword";
import { employeeHref, employeeRoles, employeeStatuses, type EmployeeRow } from "@/components/employees/directoryTypes";

const pageSize = 20;

export default function EmployeesPage() {
  const [search, setSearch] = useState("");
  const term = useDeferredValue(search.trim());
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const [password, setPassword] = useState("");
  const directory = useQuery({
    queryKey: ["employee-directory", term, role, status, page],
    queryFn: async ({ signal }) => (await api.get<{ items: EmployeeRow[]; total: number }>("/employees/directory", {
      signal, params: { search: term, role: role || undefined, status: status || undefined, page, page_size: pageSize },
    })).data,
  });
  const total = directory.data?.total ?? 0;

  return <section className="mx-auto max-w-7xl space-y-5 p-4 sm:p-8">
    <header className="flex flex-wrap items-start justify-between gap-3">
      <div><h1 className="text-2xl font-bold">Employees</h1><p className="mt-1 text-sm text-secondary">Manage staff profiles and school accounts.</p></div>
      <Button onClick={() => setCreating(true)}><UserPlus size={17} aria-hidden="true" />Add employee</Button>
    </header>
    <div className="grid gap-3 sm:grid-cols-[2fr_1fr_1fr]">
      <label className="grid gap-1 text-sm">Search employees
        <Input type="search" placeholder="Name, email or phone" value={search} onChange={event => { setSearch(event.target.value); setPage(1); }} />
      </label>
      <label className="grid gap-1 text-sm">Role
        <select value={role} className={selectClass} onChange={event => { setRole(event.target.value); setPage(1); }}>
          <option value="">All roles</option>
          {employeeRoles.map(value => <option key={value} value={value}>{value[0].toUpperCase() + value.slice(1)}</option>)}
        </select>
      </label>
      <label className="grid gap-1 text-sm">Status
        <select value={status} className={selectClass} onChange={event => { setStatus(event.target.value); setPage(1); }}>
          <option value="">All statuses</option>
          {employeeStatuses.map(value => <option key={value} value={value}>{value === "active" ? "Active" : "Inactive"}</option>)}
        </select>
      </label>
    </div>
    {directory.isPending ? <div role="status" className="space-y-2 rounded-xl border border-line p-5">
      <span className="sr-only">Loading employees</span>
      {[1, 2, 3].map(row => <div key={row} className="h-9 rounded-md bg-input motion-safe:animate-pulse" />)}
    </div> : directory.isError ? <div role="alert" className="rounded-xl border border-line p-5">
      <p className="mb-3">Could not load employees.</p><Button variant="outline" onClick={() => void directory.refetch()}>Retry</Button>
    </div> : <div className="overflow-x-auto rounded-xl border border-line">
      <Table>
        <caption className="sr-only">School employees</caption>
        <TableHeader className="border-b border-line bg-input text-secondary">
          <TableRow>{["Employee", "Role", "Status", "Joined"].map(label => <TableHead key={label}>{label}</TableHead>)}</TableRow>
        </TableHeader>
        <TableBody className="divide-y divide-line">
          {directory.data.items.map(employee => <TableRow key={employee.id}>
            <TableCell>
              <Link prefetch={false} href={employeeHref + "/" + employee.id} className="font-semibold text-brand-link hover:underline">{employee.full_name}</Link>
              <p className="text-xs text-secondary">{employee.email ?? "Email pending"}</p>
            </TableCell>
            <TableCell className="capitalize">{employee.role}</TableCell>
            <TableCell className="capitalize"><span className="rounded-full border border-line px-2 py-1">{employee.status ?? "Unknown"}</span></TableCell>
            <TableCell className="whitespace-nowrap">{employee.joining_date ?? "—"}</TableCell>
          </TableRow>)}
          {!directory.data.items.length && <TableRow><TableCell colSpan={4} className="text-center text-secondary">No employees match these filters.</TableCell></TableRow>}
        </TableBody>
      </Table>
    </div>}
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-sm text-secondary" aria-live="polite">{total} employees · Page {page}</p>
      <div className="flex gap-2">
        <Button variant="outline" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</Button>
        <Button variant="outline" disabled={page * pageSize >= total} onClick={() => setPage(page + 1)}>Next</Button>
      </div>
    </div>
    {creating && <EmployeeDialog title="Add employee" onClose={() => setCreating(false)}>
      <EmployeeEditor onCancel={() => setCreating(false)} onSaved={saved => {
        setCreating(false);
        setPassword(saved.temporary_password ?? "");
      }} />
    </EmployeeDialog>}
    {password && <TemporaryPassword password={password} onClose={() => setPassword("")} />}
  </section>;
}
