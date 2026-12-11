import type { NavigationItem } from "@/constants/navigation";
import Link from "next/link";

interface SidebarItemProps {
  item: NavigationItem;
  isActive: boolean;
  collapsed: boolean;
}

export default function SidebarItem({ item, isActive, collapsed }: SidebarItemProps) {
  const Icon = item.icon;

  return (
    <Link
      href={item.href}
      aria-current={isActive ? "page" : undefined}
      aria-label={collapsed ? `${item.label}${item.badge != null ? `, ${item.badge}` : ""}` : undefined}
      title={collapsed ? `${item.label}${item.badge != null ? ` · ${item.badge}` : ""}` : undefined}
      className={`
        group relative flex items-center rounded-lg transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B6DF2]/60
        ${collapsed ? "justify-center h-10 w-10 mx-auto" : "min-h-10 gap-2.5 px-3 py-2.5"}
        ${
          isActive
            ? "bg-[#8B6DF2]/10 text-[#7252D5] font-medium dark:bg-[#8B6DF2]/15 dark:text-[#C7B8FF]"
            : "text-gray-500 hover:bg-gray-100 hover:text-gray-900 dark:text-slate-400 dark:hover:!bg-white/5 dark:hover:!text-slate-50"
        }
      `}
    >
      {isActive && (
        <span className="absolute left-0 top-1 bottom-1 w-[3px] rounded-full bg-[#8B6DF2]" />
      )}

      <Icon aria-hidden="true" className="h-[18px] w-[18px] shrink-0" />

      {!collapsed && <span className="min-w-0 flex-1 text-sm">{item.label}</span>}
      {!collapsed && item.badge != null && item.badge !== 0 && (
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold tabular-nums text-slate-600 dark:bg-white/10 dark:text-slate-300">
          {item.badge}
        </span>
      )}
    </Link>
  );
}
