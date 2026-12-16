"use client";

import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import toast from "react-hot-toast";
import { api } from "@/app/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { employeeError, employeeRoles, employeeStatuses, type EmployeeDetail, type SavedEmployee } from "./directoryTypes";

export const selectClass = "h-10 w-full rounded-md border border-line bg-input px-3 text-sm text-foreground focus-visible:outline-brand-focus";
const fields = [
  ["full_name", "Full name", "text", 200],
  ["email", "Email", "email", 254],
  ["phone", "Phone number", "tel", 40],
  ["government_id", "CNIC / ID number", "text", 40],
  ["joining_date", "Date of joining", "date", undefined],
] as const;

export default function EmployeeEditor({ employee, onSaved, onCancel }: {
  employee?: EmployeeDetail;
  onSaved: (saved: SavedEmployee) => void;
  onCancel: () => void;
}) {
  const queries = useQueryClient();
  const [removePhoto, setRemovePhoto] = useState(false);
  const [loginEnabled, setLoginEnabled] = useState(employee?.login_enabled ?? employee?.role !== "staff");
  const save = useMutation({
    gcTime: 0,
    mutationFn: async (data: FormData) => {
      const photo = data.get("photo");
      let profilePhoto = removePhoto ? null : employee?.profile_photo ?? null;
      if (photo instanceof File && photo.size) {
        if (photo.size > 256000 || !["image/jpeg", "image/png"].includes(photo.type)) {
          throw new Error("Choose a JPEG or PNG photo under 250 KB.");
        }
        profilePhoto = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result));
          reader.onerror = () => reject(new Error("Could not read your chosen photo."));
          reader.readAsDataURL(photo);
        });
      }
      const payload = {
        ...Object.fromEntries(fields.map(([field]) => [field, data.get(field) || null])),
        address: data.get("address") || null,
        role: data.get("role"),
        status: data.get("status"),
        temporary_password: data.get("temporary_password") || null,
        profile_photo: profilePhoto,
        login_enabled: loginEnabled,
      };
      const result = employee
        ? await api.put<SavedEmployee>("/employees/" + employee.id, payload)
        : await api.post<SavedEmployee>("/employees", payload);
      return result.data;
    },
    onSuccess: (saved) => {
      queries.setQueryData(["employee", saved.employee.id], saved.employee);
      void queries.invalidateQueries({ queryKey: ["employee-directory"] });
      toast.success(employee ? "Employee updated" : "Employee added");
      onSaved(saved);
      save.reset();
    },
    onError: error => {
      toast.error(error instanceof Error && !("response" in error) ? error.message : employeeError(error));
      save.reset();
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    save.mutate(new FormData(event.currentTarget));
  }

  const currentRole = employee?.role.toLowerCase();

  return <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
    {fields.map(([field, label, type, maxLength]) => <label key={field} className="grid gap-1.5 text-sm font-medium">
      {label}
      <Input name={field} type={type} defaultValue={employee?.[field] ?? ""} maxLength={maxLength} required={field === "email" ? loginEnabled : false} />
    </label>)}
    <label className="grid gap-1.5 text-sm font-medium">Role
      <select required name="role" className={selectClass} defaultValue={employeeRoles.find(role => role === currentRole) ?? (employee ? "" : "teacher")} onChange={event => { if (event.target.value === "staff") setLoginEnabled(false); }}>
        <option value="" disabled>Select a role</option>
        {employeeRoles.map(role => <option key={role} value={role}>{role[0].toUpperCase() + role.slice(1)}</option>)}
      </select>
    </label>
    <label className="grid gap-1.5 text-sm font-medium">Status
      <select name="status" className={selectClass} defaultValue={employee?.status || "active"}>
        {employeeStatuses.map(status => <option key={status} value={status}>{status === "active" ? "Active" : "Inactive"}</option>)}
      </select>
    </label>
    <label className="grid gap-1.5 text-sm font-medium">Address
      <textarea name="address" required={loginEnabled} maxLength={500} defaultValue={employee?.address ?? ""} className="min-h-20 rounded-md border border-line bg-input p-2" />
    </label>
    <label className="grid gap-1.5 text-sm font-medium">Profile photo (optional)
      <Input name="photo" type="file" accept="image/jpeg,image/png" className="py-2" />
      <span className="text-xs text-secondary">JPEG or PNG, up to 250 KB.</span>
    </label>
    {employee?.profile_photo && <label className="flex items-center gap-2 text-sm">
      <input type="checkbox" checked={removePhoto} onChange={event => setRemovePhoto(event.target.checked)} /> Remove current photo
    </label>}
    <label className="flex items-center gap-2 text-sm font-medium sm:col-span-2"><input type="checkbox" name="login_enabled" checked={loginEnabled} onChange={event => setLoginEnabled(event.target.checked)} /> System login access
      <span className="text-xs font-normal text-secondary">Disable for payroll-only staff such as guards and cleaners.</span>
    </label>
    {loginEnabled && !employee?.has_login && <label className="grid gap-1.5 text-sm font-medium sm:col-span-2">Temporary password (optional)
      <Input name="temporary_password" type="password" autoComplete="new-password" minLength={15} maxLength={128} />
      <span className="text-xs text-secondary">Leave blank to generate a password. The employee changes it at first sign-in.</span>
    </label>}
    <div className="flex justify-end gap-2 sm:col-span-2">
      <Button variant="outline" onClick={onCancel} disabled={save.isPending}>Cancel</Button>
      <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save employee"}</Button>
    </div>
  </form>;
}
