"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuthStore } from "@/app/store/authStore";

export default function EmployeeAccessRequired() {
  const { token, user, refreshTokenRequest } = useAuthStore();
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);

  async function verify() {
    setPending(true);
    setError(false);
    try {
      const authorize = (access: string | null) => fetch("/api/employee-session", {
        method: "POST",
        headers: { Authorization: "Bearer " + access },
      });
      let response = await authorize(token);
      if (!response.ok && await refreshTokenRequest()) {
        response = await authorize(useAuthStore.getState().token);
      }
      if (!response.ok) throw new Error();
      router.refresh();
    } catch {
      setError(true);
    } finally {
      setPending(false);
    }
  }

  return <section className="mx-auto max-w-lg p-8">
    <h1 className="text-2xl font-semibold">Employee access</h1>
    <p className="mt-2 text-secondary">A school administrator account is required.</p>
    {user?.org_role === "admin" && token && <button type="button" disabled={pending}
      className="mt-4 rounded-lg bg-action px-4 py-2 text-on-action" onClick={verify}>
      {pending ? "Verifying…" : "Verify session"}
    </button>}
    {error && <p role="alert" className="mt-2 text-secondary">Unable to verify your session.</p>}
    {!user && <Link href="/signin" className="mt-4 inline-block text-brand-link">Sign in</Link>}
  </section>;
}
