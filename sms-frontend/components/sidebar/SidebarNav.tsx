"use client";

import { useEffect, useMemo, useState } from "react";
import { navigation, sectionIcons } from "@/constants/navigation";
import SidebarSection from "./SidebarSection";
import SidebarItem from "./SidebarItem";

interface SidebarNavProps {
  pathname: string;
  collapsed: boolean;
  badges?: Partial<Record<string, number>>;
}

export default function SidebarNav({ pathname, collapsed, badges }: SidebarNavProps) {
  const groups = useMemo(() => {
    const sections = [...new Set(navigation.map((item) => item.section))].filter(
      (section) => section !== "Overview"
    );
    return sections.map((section) => ({
      title: section,
      icon: sectionIcons[section],
      items: navigation
        .filter((item) => item.section === section)
        .map((item) => ({ ...item, badge: badges?.[item.href] })),
    }));
  }, [badges]);

  const activeGroup = groups.find(({ items }) =>
    items.some((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))
  )?.title ?? null;
  const [openSection, setOpenSection] = useState<string | null>(activeGroup);

  // Keep the active route's group open when the user navigates between pages.
  useEffect(() => {
    setOpenSection(activeGroup);
  }, [activeGroup]);

  const dashboardItem = navigation.find((item) => item.section === "Overview");
  const dashboard = dashboardItem ? { ...dashboardItem, badge: badges?.[dashboardItem.href] } : undefined;

  return (
    <nav
      aria-label="Main navigation"
      className={`min-h-0 flex-1 overflow-y-auto py-3 ${collapsed ? "px-0" : "px-2"}`}
      style={{ scrollbarWidth: "thin", scrollbarColor: "#cbd5e1 transparent" }}
    >
      <div className="space-y-1">
        {!collapsed && <p className="px-4 pb-1 pt-2 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">Main</p>}
        {dashboard && (
          <SidebarItem
            item={dashboard}
            isActive={pathname === dashboard.href}
            collapsed={collapsed}
          />
        )}

        {groups.map((group) => (
          <div key={group.title}>
            {group.title === "Finance" && !collapsed && <p className="px-4 pb-1 pt-4 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-400">Management</p>}
            <SidebarSection
              title={group.title}
              icon={group.icon}
              items={group.items}
              pathname={pathname}
              collapsed={collapsed}
              isOpen={openSection === group.title}
              onToggle={() => setOpenSection((current) => current === group.title ? null : group.title)}
            />
          </div>
        ))}
      </div>
    </nav>
  );
}
