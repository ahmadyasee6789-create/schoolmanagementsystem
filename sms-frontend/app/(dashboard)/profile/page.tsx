"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Building2, Mail, ShieldCheck, UserRound, ChevronRight, RefreshCw } from "lucide-react";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";

type Profile = {
  id: number;
  full_name: string;
  email: string;
  org_name: string | null;
  org_role: string | null;
  is_superadmin: boolean;
};

const roleLabel = (profile: Profile) => profile.is_superadmin
  ? "Super Administrator"
  : profile.org_role?.replace(/[_-]+/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase()) || "School member";

export default function ProfilePage() {
  const user = useAuthStore((state) => state.user);
  const query = useQuery({
    queryKey: ["my-profile", user?.id, user?.org_id],
    queryFn: async ({ signal }) => (await api.get<Profile>("/auth/me", { signal })).data,
    enabled: Boolean(user),
    retry: false,
  });
  const profile = query.data;
  const initials = profile?.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join("").toUpperCase() || "U";

  return (
    <div className="min-h-full bg-slate-50/70 px-4 py-6 dark:bg-[#0D1117] sm:px-6 md:px-8 md:py-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <header>
          <p className="text-sm font-medium text-[#7252D5] dark:text-[#C7B8FF]">Account</p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">My Profile</h1>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-400">View your account details and school access.</p>
        </header>

        {query.isPending && !query.isError && (
          <div role="status" aria-label="Loading profile" className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 dark:border-white/10 dark:bg-[#161D2B]">
            <div className="h-16 w-16 animate-pulse rounded-2xl bg-slate-100 dark:bg-slate-800" />
            <div className="h-5 w-40 animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
            <div className="h-4 w-56 max-w-full animate-pulse rounded bg-slate-100 dark:bg-slate-800" />
          </div>
        )}

        {query.isError && (
          <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-5 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">
            <p className="font-semibold">Unable to load your profile.</p>
            <p className="mt-1">Please try again.</p>
            <button type="button" onClick={() => void query.refetch()} className="mt-3 inline-flex items-center gap-2 rounded-lg border border-red-300 px-3 py-2 font-semibold hover:bg-red-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-red-500 dark:border-red-800 dark:hover:bg-red-900/40"><RefreshCw size={15} /> Retry</button>
          </div>
        )}

        {profile && (
          <>
            <section aria-label="Profile overview" className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-white/10 dark:bg-[#161D2B]">
              <div className="h-20 bg-gradient-to-r from-violet-100 via-indigo-50 to-blue-50 dark:from-violet-950/60 dark:via-indigo-950/40 dark:to-slate-900" />
              <div className="flex flex-col gap-4 px-5 pb-6 sm:flex-row sm:items-end sm:gap-5 sm:px-7">
                <div aria-hidden="true" className="-mt-8 flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl border-4 border-white bg-[#7252D5] text-2xl font-bold text-white shadow-sm dark:border-[#161D2B]">{initials}</div>
                <div className="min-w-0 flex-1 pt-1">
                  <h2 className="break-words text-xl font-bold text-slate-900 dark:text-white">{profile.full_name}</h2>
                  <p className="mt-1 break-all text-sm text-slate-600 dark:text-slate-400">{profile.email}</p>
                </div>
                <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-violet-50 px-3 py-1.5 text-xs font-semibold text-violet-800 dark:bg-violet-500/15 dark:text-violet-200"><ShieldCheck size={14} />{roleLabel(profile)}</span>
              </div>
            </section>

            <div className="grid gap-5 lg:grid-cols-3">
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#161D2B] sm:p-6 lg:col-span-2">
                <h2 className="text-base font-bold text-slate-900 dark:text-white">Account information</h2>
                <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Details associated with your sign-in.</p>
                <Link href="/change-password" className="mt-3 inline-block text-sm font-semibold text-brand-link hover:underline">Change password</Link>
                <dl className="mt-5 divide-y divide-slate-100 dark:divide-white/10">
                  <ProfileRow icon={UserRound} label="Full name" value={profile.full_name} />
                  <ProfileRow icon={Mail} label="Email address" value={profile.email} />
                  <ProfileRow icon={ShieldCheck} label="Role" value={roleLabel(profile)} />
                </dl>
              </section>
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#161D2B] sm:p-6">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300"><Building2 size={20} aria-hidden="true" /></div>
                <h2 className="mt-4 text-base font-bold text-slate-900 dark:text-white">School access</h2>
                <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Your current organization</p>
                <p className="mt-4 break-words text-sm font-semibold text-slate-800 dark:text-slate-100">{profile.org_name || "No school assigned"}</p>
                {profile.org_role === "admin" && profile.org_name && <Link href="/organization/profile" className="mt-5 inline-flex items-center gap-1 text-sm font-semibold text-[#7252D5] hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#7252D5] dark:text-[#C7B8FF]">View school profile <ChevronRight size={16} aria-hidden="true" /></Link>}
              </section>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function ProfileRow({ icon: Icon, label, value }: { icon: typeof UserRound; label: string; value: string }) {
  return <div className="flex items-start gap-3 py-4"><Icon size={18} aria-hidden="true" className="mt-0.5 shrink-0 text-slate-400" /><div className="min-w-0"><dt className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</dt><dd className="mt-1 break-words text-sm font-semibold text-slate-800 dark:text-slate-100">{value}</dd></div></div>;
}
