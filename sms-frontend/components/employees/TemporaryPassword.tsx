"use client";

import toast from "react-hot-toast";
import { Button } from "@/components/ui/button";
import EmployeeDialog from "./EmployeeDialog";

export default function TemporaryPassword({ password, onClose }: { password: string; onClose: () => void }) {
  async function copy() {
    try {
      await navigator.clipboard.writeText(password);
      toast.success("Password copied");
    } catch {
      toast.error("Could not copy. You can select and copy the password manually.");
    }
  }
  return <EmployeeDialog title="Temporary password" onClose={onClose}>
    <p className="text-sm text-secondary">Share this password privately with the employee. It is displayed once.</p>
    <code className="my-4 block select-all break-all rounded-md border border-line bg-input p-3">{password}</code>
    <Button onClick={copy}>Copy password</Button>
  </EmployeeDialog>;
}
