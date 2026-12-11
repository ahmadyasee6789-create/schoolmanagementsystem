"use client";

import { useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Bell, Search, X } from "lucide-react";
import { useAuthStore } from "@/app/store/authStore";
import { api } from "@/app/lib/api";
import TopbarMobileToggle from "./TopbarMobileToggle";
import TopbarUserMenu from "./TopbarUserMenu";
import ThemeToggle from "@/components/topbar/ThemeToggle";

const SIDEBAR_WIDTH = 272;
const COLLAPSED_WIDTH = 64;
const EASE = "200ms cubic-bezier(0.4, 0, 0.2, 1)";

interface TopbarProps {
  mobileOpen?: boolean;
  setMobileOpen?: (val: boolean) => void;
  collapsed?: boolean;
}

const titleForPath = (pathname: string) => {
  if (pathname === "/dashboard") return "Dashboard";
  const labels: Record<string, string> = {
    students: "Students", attendances: "Attendance", academics: "Academics", exams: "Examinations",
    finance: "Finance", employees: "Employees", reports: "Reports", organization: "Organization",
    timetable: "Timetable", promotion: "Promotion", sessions: "Academic Sessions", profile: "Profile",
  };
  const segment = pathname.split("/").filter(Boolean)[0] ?? "Dashboard";
  return labels[segment] ?? segment.replaceAll("_", " ").replace(/\b\w/g, char => char.toUpperCase());
};

export default function Topbar({ mobileOpen = false, setMobileOpen, collapsed = false }: TopbarProps) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, logout } = useAuthStore();
  const [mobileSearchOpen, setMobileSearchOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [search, setSearch] = useState("");
  const session = useQuery({
    queryKey: ["topbar", "active-session", user?.org_id],
    queryFn: async ({ signal }) => (await api.get<{ name: string }>("/sessions/active", { signal })).data,
    enabled: Boolean(user?.org_id && !user.is_superadmin),
    staleTime: 5 * 60 * 1000,
    retry: false,
  });

  const handleLogout = () => {
    logout();
    router.push("/signin");
  };

  const searchControl = <label className="relative block w-full md:w-56 lg:w-64">
    <Search size={16} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
    <input type="search" aria-label="Search Schoolix" placeholder="Search students, classes…" value={search}
      onChange={event => setSearch(event.target.value)}
      onKeyDown={event => { if (event.key === "Enter" && search.trim()) router.push(`/students?search=${encodeURIComponent(search.trim())}`); }}
      className="h-9 w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm text-slate-800 outline-none placeholder:text-slate-400 focus:border-blue-400 focus:ring-2 focus:ring-blue-100 dark:border-white/10 dark:bg-white/[0.04] dark:text-slate-100 dark:focus:ring-blue-900" />
  </label>;

  return <header
    className="sticky top-0 z-30 flex h-14 w-full items-center gap-2 border-b border-slate-200 bg-white/80 px-3 backdrop-blur-md dark:border-white/10 dark:bg-[#0D1117]/80 sm:px-5 md:ms-[var(--sidebar-offset)] md:h-16 md:w-[calc(100%-var(--sidebar-offset))] md:gap-4 md:px-6"
    style={{ ["--sidebar-offset" as string]: `${collapsed ? COLLAPSED_WIDTH : SIDEBAR_WIDTH}px`, transition: `margin-left ${EASE}, width ${EASE}` }}
  >
    <TopbarMobileToggle open={mobileOpen} onToggle={() => setMobileOpen?.(!mobileOpen)} />
    <div className="min-w-0 flex-1">
      <h1 className="truncate text-base font-semibold text-slate-900 dark:text-slate-100 md:text-lg">{titleForPath(pathname)}</h1>
      {pathname !== "/dashboard" && <p className="hidden text-xs text-slate-500 dark:text-slate-400 md:block">Dashboard / {titleForPath(pathname)}</p>}
    </div>

    <div className="hidden md:block">{searchControl}</div>
    {!user?.is_superadmin && <div className="hidden rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-600 dark:border-white/10 dark:bg-white/[0.04] dark:text-slate-300 md:block" aria-label={`Academic session ${session.data?.name ?? "not available"}`}>
      {session.isPending ? "Loading session…" : session.data?.name ?? "No active session"}
    </div>}

    <div className="relative md:hidden">
      <button type="button" aria-label={mobileSearchOpen ? "Close search" : "Open search"} title="Search" aria-expanded={mobileSearchOpen} onClick={() => setMobileSearchOpen(open => !open)} className="flex h-9 w-9 items-center justify-center rounded-lg text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-white/10">
        {mobileSearchOpen ? <X size={19} /> : <Search size={19} />}
      </button>
      {mobileSearchOpen && <div className="absolute right-0 top-11 z-50 w-[min(82vw,20rem)] rounded-xl border border-slate-200 bg-white p-2 shadow-lg dark:border-white/10 dark:bg-[#161D2B]">{searchControl}</div>}
    </div>

    <div className="relative">
      <button type="button" aria-label="Notifications" title="Notifications" aria-expanded={notificationsOpen} onClick={() => setNotificationsOpen(open => !open)} className="relative flex h-9 w-9 items-center justify-center rounded-lg text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-white/10">
        <Bell size={19} aria-hidden="true" /><span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-red-500 ring-2 ring-white dark:ring-[#0D1117]" aria-label="Unread notification" />
      </button>
      {notificationsOpen && <div className="absolute right-0 top-11 z-50 w-64 rounded-xl border border-slate-200 bg-white p-4 shadow-lg dark:border-white/10 dark:bg-[#161D2B]"><p className="font-semibold text-slate-900 dark:text-slate-100">Notifications</p><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">You’re all caught up.</p></div>}
    </div>

    <ThemeToggle />
    <TopbarUserMenu fullName={user?.full_name} email={user?.email} role={user?.org_role} onLogout={handleLogout} />
  </header>;
}
