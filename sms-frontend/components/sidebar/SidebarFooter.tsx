"use client";

import Link from "next/link";
import { LifeBuoy, Settings } from "lucide-react";
import { contactEmail } from "@/app/lib/publicSite";
import { useAuthStore } from "@/app/store/authStore";

interface SidebarFooterProps {
  collapsed: boolean;
}

export default function SidebarFooter({ collapsed }: SidebarFooterProps) {
  const isAdmin = useAuthStore(state => state.user?.org_role === "admin");
  const supportHref = contactEmail
    ? `mailto:${encodeURIComponent(contactEmail)}?subject=Schoolix%20support%20request`
    : "/#contact";
  const linkClass = `flex min-h-10 items-center rounded-lg py-2.5 text-sm text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-focus/60 dark:text-slate-300 dark:hover:bg-white/5 dark:hover:text-white ${collapsed ? "mx-auto w-10 justify-center" : "gap-2.5 px-3"}`;

  return (
    <footer className="mt-auto shrink-0 border-t border-slate-200 p-2.5 dark:border-white/10 sm:p-3">
      <div className="space-y-1">
        {isAdmin && <Link href="/organization/profile" aria-label="Settings" title="Settings" className={linkClass}>
          <Settings size={18} aria-hidden="true" />
          {!collapsed && <span>Settings</span>}
        </Link>}
        <a href={supportHref} aria-label="Help and support" title="Help & Support" className={linkClass}>
          <LifeBuoy size={18} aria-hidden="true" />
          {!collapsed && <span>Help & Support</span>}
        </a>
      </div>
    </footer>
  );
}
