"use client";

import React, { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useRouter } from "next/navigation";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useAuthStore } from "@/app/store/authStore";
import { api } from "@/app/lib/api";
import { Users, TrendingUp, TrendingDown, Banknote, Receipt, GraduationCap, UserRound, CalendarDays, CircleDashed, CreditCard, CalendarClock, Activity } from "lucide-react";

import StatCard from "@/components/StatCard";
import DashboardHeader from "@/components/dashboard/DashboardHeader";
import DashboardLoading from "@/components/dashboard/DashboardLoading";
import DashboardError from "@/components/dashboard/DashboardError";
import ChartCard from "@/components/dashboard/ChartCard";
import type { AttendanceSummary } from "@/components/dashboard/StudentsStatusChart";
import YearSummaryCard from "@/components/dashboard/YearSummaryCard";
import { fmt } from "@/components/dashboard/CustomTooltip";

const ChartLoading = () => <div role="status" aria-label="Loading chart" className="h-80 animate-pulse rounded-2xl border border-line bg-surface" />;
const AttendanceChart = dynamic(() => import("@/components/dashboard/StudentsStatusChart"), { loading: ChartLoading });
const StudentsPerClassChart = dynamic(() => import("@/components/dashboard/StudentsPerClassChart"), { loading: ChartLoading });
const MonthlyFinancialChart = dynamic(() => import("@/components/dashboard/MonthlyFinancialChart"), { loading: ChartLoading });

type DashboardStats = {
  overview: { students: { total: number; active: number; inactive: number }; faculty: number;
    classes: number; upcomingExams: number; activeAcademicYear: string; studentsPerClass: { class: string; students: number }[] };
  attendance: AttendanceSummary;
  financials: { year: number; revenue: { yearTotal: number };
    expenses: { yearTotal: number; salaryYearTotal: number; pendingSalaryTotal: number; combinedYearTotal: number };
    net: { yearTotal: number };
    monthlyComparison: { month: number; revenue: number; salary: number; expense: number; net: number }[] };
};

export default function HomePage() {
  const { user, loading: authLoading } = useAuthStore();
  const role = user?.org_role;
  const router = useRouter();
  const query = useQuery({
    queryKey: ["dashboard", "stats", user?.org_id, user?.id, role],
    enabled: !authLoading && Boolean(user),
    refetchOnWindowFocus: false,
    queryFn: async ({ signal }) => (await api.get<DashboardStats>("/dashboard/stats", { signal })).data,
  });
  const stats = query.data;
  const admissions = useQuery({
    queryKey: ["dashboard", "recent-admissions", user?.org_id, user?.id],
    enabled: !authLoading && Boolean(user && role === "admin"),
    queryFn: async ({ signal }) => (await api.get<{ items: { id: number; first_name: string; last_name?: string; admission_no: string; grade_name?: string | null; section?: string | null }[] }>("/students", { params: { page: 1, limit: 5 }, signal })).data.items,
  });
  const loading = query.isPending;
  let error: string | null = null;
  if (query.isError) {
    const cause = query.error;
    const detail = isAxiosError(cause) ? cause.response?.data?.detail : undefined;
    error = detail === "No active academic session found"
      ? role === "admin"
        ? "No active academic session found. Please go to Settings → Academic Sessions and activate or create a session for the current term."
        : "No active academic session found. Please contact your school administrator to activate the current academic session."
      : typeof detail === "string" ? detail : "Unable to load dashboard data. Please try again later.";
  }

  const can = {
    viewStudents: role === "admin",
    viewTeachers: role === "admin",
    viewFees: role === "admin" || role === "accountant",
    viewMyClasses: role === "teacher" || role === "admin",
    viewAttendance: role === "teacher" || role === "admin",
  };

  useEffect(() => {
    if (authLoading) return;
    if (!user || (isAxiosError(query.error) && query.error.response?.status === 401)) router.replace("/signin");
  }, [user, router, authLoading, query.error]);

  if (loading && !stats) return <DashboardLoading />;

  if (error) {
    return (
      <DashboardError
        error={error}
        role={role}
        onGoToSessions={() => router.push("/academics/sessions")}
        onRetry={() => window.location.reload()}
      />
    );
  }

  if (!stats) return null;

  const fin = stats.financials;
  const classData = stats.overview.studentsPerClass.map((item) => ({
    class: item.class, students: item.students,
  }));
  const financialData = fin.monthlyComparison.map((item) => ({
    month: item.month,
    Revenue: item.revenue,
    Salary: item.salary ?? 0,
    Expense: item.expense ?? 0,
    Net: item.net,
  }));

  return (
    <div className="min-h-full bg-background p-3 sm:p-6 md:p-8">
      <DashboardHeader
        year={fin.year}
        role={role}
        subtitle={role === "teacher" ? "Your classes and attendance" : "Students, faculty and financial performance"}
      />

      <section aria-label="School overview" className="mb-5">
        <div className="mb-3 flex items-end justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold tracking-tight text-foreground">School at a glance</h2>
            <p className="mt-0.5 text-xs text-subtle">Key operational indicators</p>
          </div>
        </div>
        <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {can.viewStudents && (
            <StatCard
              label="Total Students" icon={Users} tone="blue"
              value={stats.overview.students.total}
              hint={`${stats.overview.students.active} active · ${stats.overview.classes} classes`}
            />
          )}
          {(can.viewStudents || can.viewMyClasses) && (
            <StatCard
              label="Upcoming Exams" icon={CalendarDays} tone="amber"
              value={stats.overview.upcomingExams}
              hint={`Published · ${stats.overview.activeAcademicYear}`}
            />
          )}
          {can.viewTeachers && (
            <StatCard
              label="Teachers" icon={GraduationCap} tone="cyan"
              value={stats.overview.faculty}
              hint="Active teaching staff"
            />
          )}
          {can.viewFees && (
            <StatCard
              label="Year Revenue" icon={TrendingUp} tone="green" variant="hero"
              value={fmt(fin.revenue.yearTotal)}
              hint="Total fee collections"
            />
          )}
          {can.viewMyClasses && role === "teacher" && (
            <StatCard
              label="My Classes" icon={GraduationCap} tone="blue"
              value={stats.overview.classes}
              hint="Assigned to you"
            />
          )}
          {can.viewAttendance && role === "teacher" && (
            <StatCard
              label="Today Attendance" tone="purple"
              value={stats.attendance?.marked
                ? `Present: ${stats.attendance.present} · Absent: ${stats.attendance.absent}`
                : "Not marked"}
              hint={stats.attendance?.marked ? `${stats.attendance.percentage}% present` : "Attendance not marked"}
              icon={UserRound}
            />
          )}
        </div>
      </section>

      {role === "admin" && (
        <section aria-label={`Financial overview for ${fin.year}`} className="mb-6">
          <div className="mb-3 flex items-end justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold tracking-tight text-foreground">Financial overview</h2>
              <p className="mt-0.5 text-xs text-subtle">Revenue, costs and payroll · {fin.year}</p>
            </div>
          </div>
          <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard label="Operational Expenses" icon={Receipt} tone="red" value={fmt(fin.expenses.yearTotal)} hint="Non-salary costs" />
            <StatCard label="Salaries Paid" icon={Banknote} tone="purple" value={fmt(fin.expenses.salaryYearTotal)} hint="Teacher payroll disbursed" />
            <StatCard label="Pending Payroll" icon={Banknote} tone="amber" value={fmt(fin.expenses.pendingSalaryTotal ?? 0)} hint="Generated but not yet paid" />
            <StatCard label="Total Outflow" icon={TrendingDown} tone="red" value={fmt(fin.expenses.combinedYearTotal)} hint="Expenses + salaries combined" />
          </div>
        </section>
      )}

      {(can.viewAttendance || can.viewMyClasses) && (
        <section aria-label="Attendance and class enrolment" className="mb-6 grid min-w-0 grid-cols-1 gap-4 md:grid-cols-12">
          {can.viewAttendance && (
            <div className="min-w-0 md:col-span-4">
              <AttendanceChart summary={stats.attendance} />
            </div>
          )}
          {can.viewMyClasses && (
            <div className={`min-w-0 ${can.viewAttendance ? "md:col-span-8" : "md:col-span-12"}`}>
              <StudentsPerClassChart data={classData} />
            </div>
          )}
        </section>
      )}

      {role === "admin" && (
        <section className="mb-6 grid min-w-0 gap-4 xl:grid-cols-2" aria-label="School activity widgets">
          <ChartCard
            title="Recent admissions"
            subtitle="Latest student records"
            action={<Link href="/students" className="rounded-lg px-2 py-1 text-xs font-semibold text-brand-link transition-colors hover:bg-brand-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-focus/60 sm:text-sm">View all</Link>}
          >
            {admissions.isPending ? (
              <div role="status" aria-label="Loading recent admissions" className="space-y-3">
                {[0, 1, 2].map((item) => <div key={item} className="h-12 animate-pulse rounded-xl bg-muted" />)}
              </div>
            ) : admissions.isError ? (
              <div className="rounded-xl bg-danger-soft p-4 text-sm text-danger">
                Admissions could not be loaded. <button className="font-semibold underline underline-offset-2" onClick={() => void admissions.refetch()}>Retry</button>
              </div>
            ) : !admissions.data?.length ? (
              <div className="rounded-xl border border-dashed border-line px-4 py-8 text-center">
                <Users className="mx-auto mb-2 text-subtle" size={22} aria-hidden="true" />
                <p className="text-sm font-medium text-secondary">No student records yet</p>
                <Link href="/students" className="mt-3 inline-flex min-h-9 items-center rounded-lg bg-brand-action px-3 text-xs font-semibold text-brand-on-action hover:bg-brand-action-hover">Add student</Link>
              </div>
            ) : (
              <ul className="divide-y divide-line">
                {admissions.data.map((student) => (
                  <li key={student.id} className="flex min-w-0 items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-foreground">{student.first_name} {student.last_name}</p>
                      <p className="mt-0.5 text-xs text-subtle">{student.admission_no}</p>
                    </div>
                    <span className="max-w-[45%] shrink-0 truncate rounded-full border border-line bg-muted px-2.5 py-1 text-xs font-medium text-secondary">
                      {[student.grade_name, student.section].filter(Boolean).join(" · ") || "Enrolled"}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </ChartCard>

          <ChartCard title="School at a glance" subtitle="Today’s activity and upcoming work">
            <div className="grid gap-2.5 sm:grid-cols-2">
              <Link href="/exams/timetable" className="group rounded-xl border border-line p-3.5 transition-colors duration-150 hover:border-warning/50 hover:bg-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-focus/60">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-warning-soft text-warning"><CalendarClock size={18} aria-hidden="true" /></div>
                <p className="text-sm font-semibold text-foreground">Upcoming exams</p>
                <p className="mt-1 text-xs text-subtle">{stats.overview.upcomingExams} scheduled</p>
              </Link>
              <Link href="/finance/fee-management" className="group rounded-xl border border-line p-3.5 transition-colors duration-150 hover:border-success/50 hover:bg-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-focus/60">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-success-soft text-success"><CreditCard size={18} aria-hidden="true" /></div>
                <p className="text-sm font-semibold text-foreground">Fee collection</p>
                <p className="mt-1 text-xs text-subtle">Open fee management</p>
              </Link>
              <div className="rounded-xl border border-line p-3.5">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-muted text-secondary"><Activity size={18} aria-hidden="true" /></div>
                <p className="text-sm font-semibold text-foreground">Recent activity</p>
                <p className="mt-1 text-xs text-subtle">Activity history is not available yet.</p>
              </div>
              <div className="rounded-xl border border-line p-3.5">
                <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-muted text-secondary"><CircleDashed size={18} aria-hidden="true" /></div>
                <p className="text-sm font-semibold text-foreground">Recent fee payments</p>
                <p className="mt-1 text-xs text-subtle">Payment feed is not available yet.</p>
              </div>
            </div>
          </ChartCard>
        </section>
      )}

      {role === "admin" && (
        <section aria-label={`Financial charts for ${fin.year}`} className="grid min-w-0 grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="min-w-0 lg:col-span-8">
            <MonthlyFinancialChart data={financialData} year={fin.year} />
          </div>
          <div className="min-w-0 lg:col-span-4">
            <YearSummaryCard
              year={fin.year}
              revenue={fin.revenue.yearTotal}
              expenses={fin.expenses.yearTotal}
              salaries={fin.expenses.salaryYearTotal}
              totalOutflow={fin.expenses.combinedYearTotal}
              netProfit={fin.net.yearTotal}
              pendingPayroll={fin.expenses.pendingSalaryTotal ?? 0}
            />
          </div>
        </section>
      )}
    </div>
  );
}
