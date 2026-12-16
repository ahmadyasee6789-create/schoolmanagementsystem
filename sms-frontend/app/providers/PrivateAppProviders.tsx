"use client";

import { Toaster } from "react-hot-toast";
import AuthHydration from "./AuthHydration";
import { ThemeProvider } from "../context/ThemeContext";
import SubscriptionGate from "@/components/auth/SubscriptionGate";
import QueryProvider from "./QueryProvider";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuthStore } from "@/app/store/authStore";

function PasswordGate({ children }: { children: React.ReactNode }) {
  const mustChange = useAuthStore(state => state.user?.must_change_password);
  const pathname = usePathname();
  const router = useRouter();
  const blocked = mustChange && pathname !== "/change-password";
  useEffect(() => {
    if (blocked) router.replace("/change-password");
  }, [blocked, router]);
  if (blocked) return <p className="p-6" role="status">Opening password setup…</p>;
  if (pathname === "/change-password") return <>{children}</>;
  return <SubscriptionGate>{children}</SubscriptionGate>;
}

export default function PrivateAppProviders({ children }: { children: React.ReactNode }) {
  return <AuthHydration><ThemeProvider><Toaster toastOptions={{ style: { background: "var(--dialog)", color: "var(--foreground)", border: "1px solid var(--border)", boxShadow: "var(--shadow)" } }} /><QueryProvider><PasswordGate>{children}</PasswordGate></QueryProvider></ThemeProvider></AuthHydration>;
}
