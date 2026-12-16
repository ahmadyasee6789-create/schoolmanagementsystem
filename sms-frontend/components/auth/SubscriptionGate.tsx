"use client";

import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/app/lib/api";
import { contactEmail, demoHref } from "@/app/lib/publicSite";
import { useAuthStore, type WorkspaceSubscription } from "@/app/store/authStore";

export default function SubscriptionGate({ children }: { children: React.ReactNode }) {
  const user = useAuthStore(state => state.user);
  const restored = useAuthStore(state => state.restoredSubscription);
  const initial = restored?.userId === user?.id && restored?.orgId === user?.org_id ? restored : null;
  const subscription = useQuery({
    queryKey: ["workspace-subscription", user?.id, user?.org_id],
    queryFn: async () => (await api.get<{ subscription: WorkspaceSubscription | null }>("/auth/me")).data.subscription,
    enabled: Boolean(user?.org_id && !user.is_superadmin),
    initialData: initial ? initial.value : undefined,
    initialDataUpdatedAt: initial?.fetchedAt,
    refetchInterval: 15000,
    staleTime: 15000,
  });
  const refetch = subscription.refetch;
  useEffect(() => {
    if (!user?.org_id || user.is_superadmin) return;
    const refresh = () => void refetch();
    window.addEventListener("schoolix:subscription-restricted", refresh);
    return () => window.removeEventListener("schoolix:subscription-restricted", refresh);
  }, [refetch, user?.org_id, user?.is_superadmin]);

  if (!user?.org_id || user.is_superadmin) return children;
  if (subscription.isPending) return <p role="status" className="p-6">Checking workspace access…</p>;
  if (subscription.isError) return <div className="p-6"><p>Could not check workspace access.</p><button type="button" onClick={() => void subscription.refetch()} className="underline">Try again</button></div>;

  const state = subscription.data;
  if (!state) return children;
  const days = state.trial_end_at ? Math.ceil((Date.parse(state.trial_end_at) - Date.now()) / 86400000) : null;
  const restricted = state.status === "expired" || state.status === "suspended" || (state.status === "trial" && days !== null && days <= 0);
  const trial = state.plan === "trial";
  const phone = process.env.NEXT_PUBLIC_SALES_WHATSAPP?.replace(/^\+/, "");
  const message = [
    "Hello Schoolix Team,",
    restricted && trial ? "My trial has expired." : "",
    "School Name: " + state.school_name,
    "I would like to continue using Schoolix.",
  ].filter(Boolean).join("\n\n");
  const whatsapp = phone && /^[1-9]\d{7,14}$/.test(phone) ? "https://wa.me/" + phone + "?text=" + encodeURIComponent(message) : null;
  const sales = contactEmail ? "mailto:" + contactEmail + "?subject=" + encodeURIComponent("Schoolix subscription") : null;
  const links = <div className="mt-4 flex flex-wrap gap-3">
    {whatsapp && <a className="rounded-lg border border-line px-4 py-2 font-medium" href={whatsapp}>Chat on WhatsApp</a>}
    {restricted && demoHref && <a className="rounded-lg border border-line px-4 py-2 font-medium" href={demoHref}>Request Demo</a>}
    {sales && <a className="rounded-lg bg-accent-soft px-4 py-2 font-medium text-accent" href={sales}>Contact Sales</a>}
    {!sales && !whatsapp && !(restricted && demoHref) && <p>Sales contact details are currently unavailable.</p>}
  </div>;

  if (restricted) return <main className="grid min-h-screen place-items-center bg-background p-6 text-foreground">
    <section className="w-full max-w-2xl rounded-2xl border border-line bg-surface p-8 shadow-sm">
      <p className="mb-3 font-semibold text-accent">Schoolix</p>
      <h1 className="text-3xl font-bold">{state.status === "suspended" ? "Workspace Suspended" : trial ? "Your Trial Has Expired" : "Your Subscription Has Expired"}</h1>
      <p className="mt-3 text-secondary">{trial && "Thank you for trying Schoolix. "}To continue using the platform, please contact our team.</p>
      <dl className="my-6 grid gap-2 rounded-xl bg-muted p-4">
        <div><dt className="font-medium">School Name</dt><dd>{state.school_name}</dd></div>
        <div><dt className="font-medium">Email</dt><dd>{state.email}</dd></div>
        <div><dt className="font-medium">Phone</dt><dd>{state.phone || "Not provided"}</dd></div>
      </dl>
      {links}
      <div className="mt-5 flex gap-4 text-sm">
        <button type="button" className="underline" onClick={() => void subscription.refetch()}>Check access again</button>
        <button type="button" className="underline" onClick={() => useAuthStore.getState().logout()}>Sign out</button>
      </div>
    </section>
  </main>;

  return <>
    {state.status === "trial" && days !== null && <aside className="mx-4 mt-20 mb-4 rounded-xl md:ms-72 border border-line bg-surface p-4 text-foreground" aria-label="Trial status">
      <p className="font-semibold">Your free trial expires {days === 1 ? "tomorrow" : "in " + days + " days"}.</p>
      {links}
    </aside>}
    {children}
  </>;
}
