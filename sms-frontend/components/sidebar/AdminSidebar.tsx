"use client";

import { usePathname } from "next/navigation";
import SidebarHeader from "./SidebarHeader";
import SidebarNav from "./SidebarNav";
import SidebarFooter from "./SidebarFooter";
const SIDEBAR_WIDTH = 272;
const COLLAPSED_WIDTH = 64;

interface AdminSidebarProps {
  collapsed: boolean;
  setCollapsed: React.Dispatch<React.SetStateAction<boolean>>;
  mobileOpen?: boolean;
  setMobileOpen?: (val: boolean) => void;
  badges?: Partial<Record<string, number>>;
}

export default function AdminSidebar({
  collapsed,
  setCollapsed,
  mobileOpen = false,
  setMobileOpen,
  badges,
}: AdminSidebarProps) {
  const pathname = usePathname();

  const width = collapsed ? COLLAPSED_WIDTH : SIDEBAR_WIDTH;

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/40 md:hidden"
          onClick={() => setMobileOpen?.(false)}
        />
      )}

      <div
        className="fixed left-0 top-0 z-30 hidden h-screen flex-col border-r border-line bg-background text-foreground md:flex"
        style={{ width, transition: "width 200ms cubic-bezier(0.4,0,0.2,1)" }}
      >
        <SidebarHeader collapsed={collapsed} onToggle={() => setCollapsed((v) => !v)} />
        <SidebarNav pathname={pathname} collapsed={collapsed} badges={badges} />
        <SidebarFooter collapsed={collapsed} />
      </div>

      <div
        className="fixed left-0 top-0 z-50 flex h-screen flex-col border-r border-line bg-background text-foreground md:hidden"
        style={{
          width: SIDEBAR_WIDTH,
          transform: mobileOpen ? "translateX(0)" : "translateX(-100%)",
          transition: "transform 300ms cubic-bezier(0.4,0,0.2,1)",
        }}
      >
        <SidebarHeader collapsed={false} onToggle={() => setMobileOpen?.(false)} />
        <SidebarNav pathname={pathname} collapsed={false} badges={badges} />
        <SidebarFooter collapsed={false} />
      </div>
    </>
  );
}
