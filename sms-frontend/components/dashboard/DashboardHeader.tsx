"use client";

import { useSyncExternalStore } from "react";
import Link from "next/link";
import { BookOpenCheck, CalendarCheck, Plus, Wallet } from "lucide-react";

interface DashboardHeaderProps {
  year: number | string;
  subtitle: string;
  role?: string;
}

function subscribeToLocalClock(onChange: () => void) {
  const timer = window.setInterval(onChange, 60_000);
  return () => window.clearInterval(timer);
}

function getLocalGreeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "Good Morning" : hour < 17 ? "Good Afternoon" : "Good Evening";
}

function getServerGreeting() {
  return "Good day";
}

export default function DashboardHeader({ year, subtitle, role }: DashboardHeaderProps) {
  const greeting = useSyncExternalStore(subscribeToLocalClock, getLocalGreeting, getServerGreeting);
  const audience = role === "teacher" ? "Teacher" : role === "accountant" ? "Team" : "Admin";
  const actions = [
    { label: "Add Student", href: "/students", icon: Plus },
    { label: "Mark Attendance", href: "/students/attendances", icon: CalendarCheck },
    { label: "Collect Fee", href: "/finance/fee-management", icon: Wallet },
    { label: "Create Exam", href: "/exams", icon: BookOpenCheck },
  ].filter(action => action.label === "Mark Attendance" ? role === "admin" || role === "teacher" : action.label === "Collect Fee" ? role === "admin" || role === "accountant" : role === "admin");
  return (
    <div className="mb-6 flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
      <div className="min-w-0">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center rounded-full border border-line bg-surface px-2.5 py-1 text-xs font-semibold tabular-nums text-secondary">
            Reporting year {year}
          </span>
          <span className="text-xs text-subtle">{subtitle}</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-[1.7rem]">
          {greeting}, {audience} 👋
        </h1>
        <p className="mt-1 text-sm text-secondary">A clear view of today’s school operations.</p>
      </div>
      <nav aria-label="Quick actions" className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
        {actions.map(({ label, href, icon: Icon }, index) => {
          const primary = index === 0;
          return <Link key={label} href={href} className={`inline-flex min-h-10 min-w-0 items-center justify-center gap-1.5 rounded-xl border px-2 text-xs font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-focus/60 sm:gap-2 sm:px-3 sm:text-sm ${primary ? "border-brand-action bg-brand-action text-brand-on-action shadow-sm hover:border-brand-action-hover hover:bg-brand-action-hover" : "border-line bg-surface text-secondary hover:border-brand-focus/50 hover:bg-hover hover:text-foreground"}`}>
            <Icon size={16} aria-hidden="true" className="shrink-0" />
            <span className="truncate">{label}</span>
          </Link>;
        })}
      </nav>
    </div>
  );
}
