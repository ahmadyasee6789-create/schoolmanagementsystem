import type { NavigationItem } from "@/constants/navigation";
import Link from "next/link";

interface SidebarSubItemProps {
  item: NavigationItem;
  isActive: boolean;
  onClick?: () => void;
}

export default function SidebarSubItem({ item, isActive, onClick }: SidebarSubItemProps) {
  return (
    <Link
      href={item.href}
      aria-current={isActive ? "page" : undefined}
      onClick={onClick}
      className={`relative flex min-h-10 w-full items-center gap-2 rounded-md py-2.5 pl-4 pr-2 text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B6DF2]/60 ${
        isActive
          ? "bg-[#8B6DF2]/10 font-medium text-[#7252D5] dark:bg-[#8B6DF2]/15 dark:text-[#C7B8FF]"
          : "text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:!bg-white/5 dark:hover:!text-slate-200"
      }`}
    >
      {isActive && (
        <span className="absolute left-0 top-1 bottom-1 w-[3px] rounded-full bg-[#8B6DF2]" />
      )}
      <span className="min-w-0 flex-1 truncate">{item.label}</span>
      {item.badge != null && item.badge !== 0 && (
        <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold tabular-nums text-slate-600 dark:bg-white/10 dark:text-slate-300">
          {item.badge}
        </span>
      )}
    </Link>
  );
}
