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
    <div className="mb-7 flex flex-col justify-between gap-5 lg:flex-row lg:items-end" style={{ animation: "fadeUp 0.4s ease both" }}>
      <div>
        <p className="text-sm font-medium text-slate-500 dark:text-slate-400">{year} · {subtitle}</p>
        <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50 sm:text-3xl">
          {greeting}, {audience} 👋
        </h1>
        <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Here’s your school overview for today.</p>
      </div>
      <nav aria-label="Quick actions" className="flex flex-wrap gap-2">
        {actions.map(({ label, href, icon: Icon }) => <Link key={label} href={href} className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800">
          <Icon size={16} aria-hidden="true" />{label}
        </Link>)}
      </nav>
    </div>
  );
}
