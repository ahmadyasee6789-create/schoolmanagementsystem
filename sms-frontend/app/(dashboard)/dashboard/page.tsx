"use client";

import React, { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import { useRouter } from "next/navigation";
import Link from "next/link";
import dynamic from "next/dynamic";
import { useAuthStore } from "@/app/store/authStore";
import { api } from "@/app/lib/api";
import { Users, TrendingUp, TrendingDown, Banknote, Receipt, GraduationCap, UserRound, CalendarDays, ArrowUpRight, CircleDashed, CreditCard, CalendarClock, Activity } from "lucide-react";

import StatCard from "@/components/StatCard";
import DashboardHeader from "@/components/dashboard/DashboardHeader";
import DashboardLoading from "@/components/dashboard/DashboardLoading";
import DashboardError from "@/components/dashboard/DashboardError";
import type { AttendanceSummary } from "@/components/dashboard/StudentsStatusChart";
import YearSummaryCard from "@/components/dashboard/YearSummaryCard";
import { fmt } from "@/components/dashboard/CustomTooltip";

const ChartLoading = () => <div role="status" aria-label="Loading chart" className="h-80 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-white/10 dark:bg-[#161D2B]" />;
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
    <div className="min-h-full bg-slate-50/70 p-4 dark:bg-[#0D1117] sm:p-6 md:p-8">
      <style>{`@keyframes fadeUp { from { opacity:0; transform:translateY(14px); } to { opacity:1; transform:translateY(0); } }`}</style>

      <DashboardHeader
        year={fin.year}
        role={role}
        subtitle={role === "teacher" ? "Your classes and attendance" : "Students, faculty and financial performance"}
      />

      {/* Row 1 — school overview */}
      <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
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
            value={
              stats.attendance?.marked
                ? `Present:${stats.attendance.present} | Absent:${stats.attendance.absent}`
                : "Not marked"
            }
            hint={stats.attendance?.marked ? `${stats.attendance.percentage}% present` : "Attendance not marked"}
            icon={UserRound}
          />
        )}
      </div>

      {/* Row 2 — financial breakdown */}
      {role === "admin" && (
        <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard
            label="Operational Expenses" icon={Receipt} tone="red"
            value={fmt(fin.expenses.yearTotal)}
            hint="Non-salary costs"
          />
          <StatCard
            label="Salaries Paid" icon={Banknote} tone="purple"
            value={fmt(fin.expenses.salaryYearTotal)}
            hint="Teacher payroll disbursed"
          />
          <StatCard
            label="Pending Payroll" icon={Banknote} tone="amber"
            value={fmt(fin.expenses.pendingSalaryTotal ?? 0)}
            hint="Generated but not yet paid"
          />
          <StatCard
            label="Total Outflow" icon={TrendingDown} tone="red"
            value={fmt(fin.expenses.combinedYearTotal)}
            hint="Expenses + salaries combined"
          />
        </div>
      )}

     
{/* Charts row 1 */}
<div className="mb-6 grid grid-cols-1 gap-5 md:grid-cols-12">
  {can.viewAttendance && (
    <div className="md:col-span-4">
      <AttendanceChart
        summary={stats.attendance}
      />
    </div>
  )}

  {can.viewMyClasses && (
    <div
      className={
        can.viewAttendance
          ? "md:col-span-8"
          : "md:col-span-12"
      }
    >
      <StudentsPerClassChart data={classData} />
    </div>
  )}
</div>

      {role === "admin" && <section className="mb-6 grid gap-5 xl:grid-cols-2" aria-label="School activity widgets">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#161D2B]">
          <div className="mb-4 flex items-center justify-between"><div><h2 className="font-semibold text-slate-900 dark:text-white">Recent Admissions</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Latest student records</p></div><Link href="/students" className="text-sm font-semibold text-blue-600 hover:text-blue-700">View all</Link></div>
          {admissions.isPending ? <div role="status" className="space-y-3">{[0,1,2].map(item => <div key={item} className="h-12 animate-pulse rounded-xl bg-slate-100 dark:bg-slate-800" />)}</div> : admissions.isError ? <div className="rounded-xl bg-red-50 p-4 text-sm text-red-700 dark:bg-red-950/30 dark:text-red-300">Admissions could not be loaded. <button className="font-semibold underline" onClick={() => void admissions.refetch()}>Retry</button></div> : !admissions.data?.length ? <div className="rounded-xl border border-dashed border-slate-300 px-4 py-8 text-center dark:border-slate-700"><Users className="mx-auto mb-2 text-slate-400" size={22}/><p className="text-sm font-medium text-slate-700 dark:text-slate-200">No student records yet</p><Link href="/students" className="mt-3 inline-flex rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white">Add student</Link></div> : <ul className="divide-y divide-slate-100 dark:divide-slate-800">{admissions.data.map(student => <li key={student.id} className="flex items-center justify-between gap-3 py-3"><div className="min-w-0"><p className="truncate text-sm font-medium text-slate-800 dark:text-slate-100">{student.first_name} {student.last_name}</p><p className="text-xs text-slate-500">{student.admission_no}</p></div><span className="shrink-0 rounded-full bg-blue-50 px-2.5 py-1 text-xs font-medium text-blue-700 dark:bg-blue-500/10 dark:text-blue-300">{[student.grade_name, student.section].filter(Boolean).join(" · ") || "Enrolled"}</span></li>)}</ul>}
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-white/10 dark:bg-[#161D2B]">
          <div className="mb-4"><h2 className="font-semibold text-slate-900 dark:text-white">School at a glance</h2><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Today’s activity and upcoming work</p></div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Link href="/exams/timetable" className="rounded-xl border border-slate-200 p-4 transition hover:border-blue-300 hover:bg-blue-50/50 dark:border-slate-700 dark:hover:bg-slate-800"><div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-amber-50 text-amber-600 dark:bg-amber-500/10"><CalendarClock size={18}/></div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Upcoming Exams</p><p className="mt-1 text-xs text-slate-500">{stats.overview.upcomingExams} scheduled</p></Link>
            <Link href="/finance/fee-management" className="rounded-xl border border-slate-200 p-4 transition hover:border-blue-300 hover:bg-blue-50/50 dark:border-slate-700 dark:hover:bg-slate-800"><div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600 dark:bg-emerald-500/10"><CreditCard size={18}/></div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Fee Collection</p><p className="mt-1 text-xs text-slate-500">Open fee management</p></Link>
            <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-700"><div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-violet-50 text-violet-600 dark:bg-violet-500/10"><Activity size={18}/></div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Recent Activity</p><p className="mt-1 text-xs text-slate-500">Activity history is not available yet.</p></div>
            <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-700"><div className="mb-3 flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-600 dark:bg-blue-500/10"><CircleDashed size={18}/></div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Recent Fee Payments</p><p className="mt-1 text-xs text-slate-500">Payment feed is not available yet.</p></div>
          </div>
        </div>
      </section>}


      {/* Charts row 2 — financials */}
      {role === "admin" && (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <MonthlyFinancialChart data={financialData} year={fin.year} />
          </div>
          <div className="lg:col-span-4">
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
        </div>
      )}
    </div>
  );
}
