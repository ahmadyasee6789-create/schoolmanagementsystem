"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import toast from "react-hot-toast";
import AuthPage, { authStyles as styles } from "@/components/auth/AuthPage";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";

export default function ChangePasswordPage() {
  const router = useRouter();
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (form.get("password") !== form.get("confirm")) {
      toast.error("The new passwords do not match");
      return;
    }
    setPending(true);
    try {
      await api.post("/auth/change-password", {
        current_password: form.get("current"),
        new_password: form.get("password"),
      });
      useAuthStore.getState().logout();
      toast.success("Password changed. Sign in with your new password.");
      router.replace("/signin");
    } catch {
      toast.error("Check your current password and use a different new password with at least 15 characters.");
    } finally {
      setPending(false);
    }
  }

  return <AuthPage headingId="change-password-heading">
    <header className={styles.cardHeader}>
      <h1 id="change-password-heading">Change password</h1>
      <p>Use at least 15 characters for your new password.</p>
    </header>
    <form onSubmit={submit} className={styles.form}>
      <label className={styles.field}>Current password
        <input className={styles.input} name="current" type="password" autoComplete="current-password" required />
      </label>
      <label className={styles.field}>New password
        <input className={styles.input} name="password" type="password" autoComplete="new-password" minLength={15} maxLength={128} required />
      </label>
      <label className={styles.field}>Confirm new password
        <input className={styles.input} name="confirm" type="password" autoComplete="new-password" minLength={15} maxLength={128} required />
      </label>
      <button disabled={pending} className={styles.submit}>{pending ? "Saving…" : "Change password"}</button>
    </form>
  </AuthPage>;
}
