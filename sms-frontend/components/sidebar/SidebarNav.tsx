"use client";

import { useMemo, useState } from "react";
import { navigation, sectionIcons } from "@/constants/navigation";
import SidebarSection from "./SidebarSection";
import SidebarItem from "./SidebarItem";
import { useAuthStore } from "@/app/store/authStore";

interface SidebarNavProps {
  pathname: string;
  collapsed: boolean;
  badges?: Partial<Record<string, number>>;
}

export default function SidebarNav({ pathname, collapsed, badges }: SidebarNavProps) {
  const role = useAuthStore(state => state.user?.org_role);
  const groups = useMemo(() => {
    const sections = [...new Set(navigation.map((item) => item.section))].filter(
      (section) => section !== "Overview"
    );
    return sections.map((section) => ({
      title: section,
      icon: sectionIcons[section],
      items: navigation
        .filter((item) => item.section === section)
        .filter((item) => {
          if (role === "admin") return true;
          if (role === "manager") return item.section !== "Organization" && item.section !== "Finance";
          if (role === "accountant") return ["/finance/fee-management", "/finance/fee-structure", "/reports/fees"].includes(item.href);
          if (role === "teacher") return ["/academics/classes", "/academics/timetable", "/students", "/students/attendances",
            "/exams/exam_result", "/exams/timetable"].includes(item.href);
          return false;
        })
        .map((item) => ({ ...item, badge: badges?.[item.href] })),
    })).filter(group => group.items.length);
  }, [badges, role]);

  const activeGroup = groups.find(({ items }) =>
    items.some((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))
  )?.title ?? null;
  const [openSectionState, setOpenSectionState] = useState({ pathname, section: activeGroup });
  const openSection = openSectionState.pathname === pathname ? openSectionState.section : activeGroup;
  const toggleSection = (title: string) => setOpenSectionState({
    pathname,
    section: openSection === title ? null : title,
  });

  const dashboardItem = navigation.find((item) => item.section === "Overview");
  const dashboard = dashboardItem ? { ...dashboardItem, badge: badges?.[dashboardItem.href] } : undefined;

  return (
    <nav
      aria-label="Main navigation"
      className={`min-h-0 flex-1 overflow-y-auto py-3 ${collapsed ? "px-0" : "px-2"}`}
      style={{ scrollbarWidth: "thin", scrollbarColor: "var(--border) transparent" }}
    >
      <div className="space-y-1">
        {!collapsed && <p className="px-4 pb-1 pt-2 text-xs font-semibold uppercase tracking-wide text-secondary">Main</p>}
        {dashboard && (role === "admin" || role === "manager") && (
          <SidebarItem
            item={dashboard}
            isActive={pathname === dashboard.href}
            collapsed={collapsed}
          />
        )}

        {groups.map((group) => (
          <div key={group.title}>
            {group.title === "Finance" && !collapsed && <p className="px-4 pb-1 pt-4 text-xs font-semibold uppercase tracking-wide text-secondary">Management</p>}
            <SidebarSection
              title={group.title}
              icon={group.icon}
              items={group.items}
              pathname={pathname}
              collapsed={collapsed}
              isOpen={openSection === group.title}
              onToggle={() => toggleSection(group.title)}
            />
          </div>
        ))}
      </div>
    </nav>
  );
}
