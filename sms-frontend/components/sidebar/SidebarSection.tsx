"use client";

import { useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import type { NavigationItem } from "@/constants/navigation";
import type { LucideIcon } from "lucide-react";
import SidebarSubItem from "./SidebarSubItem";

interface SidebarSectionProps {
  title: string;
  icon: LucideIcon;
  items: NavigationItem[];
  pathname: string;
  collapsed: boolean;
  isOpen: boolean;
  onToggle: () => void;
}

export default function SidebarSection({
  title,
  icon: Icon,
  items,
  pathname,
  collapsed,
  isOpen,
  onToggle,
}: SidebarSectionProps) {
  const sectionActive = items.some(
    (item) => pathname === item.href || pathname.startsWith(`${item.href}/`)
  );
  const buttonRef = useRef<HTMLButtonElement>(null);
  const [flyoutTop, setFlyoutTop] = useState(0);
  const [flyoutOpen, setFlyoutOpen] = useState(false);
  const panelId = `sidebar-group-${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`;
  const activeHref = items
    .filter((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))
    .sort((left, right) => right.href.length - left.href.length)[0]?.href;

  const toggle = () => {
    if (collapsed) {
      const opening = !flyoutOpen;
      if (opening && buttonRef.current) {
        setFlyoutTop(buttonRef.current.getBoundingClientRect().top);
      }
      setFlyoutOpen(opening);
      if (opening && !isOpen) onToggle();
      return;
    }
    onToggle();
  };

  return (
    <div className="relative">
      <button
        ref={buttonRef}
        type="button"
        onClick={toggle}
        onKeyDown={(event) => {
          if (event.key === "Escape" && isOpen) {
            event.stopPropagation();
            onToggle();
            buttonRef.current?.focus();
          }
        }}
        aria-expanded={collapsed ? flyoutOpen && isOpen : isOpen}
        aria-controls={panelId}
        aria-label={collapsed ? title : undefined}
        title={collapsed ? title : undefined}
        className={`group flex h-10 items-center rounded-lg transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B6DF2]/60 ${
          collapsed ? "mx-auto w-10 justify-center" : "mx-1 w-[calc(100%-0.5rem)] justify-between px-3"
        } ${sectionActive || isOpen
          ? "bg-[#8B6DF2]/10 text-[#7252D5] dark:bg-[#8B6DF2]/15 dark:text-[#C7B8FF]"
          : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-white/5 dark:hover:text-slate-50"
        }`}
      >
        <span className="flex min-w-0 items-center gap-2.5">
          <Icon size={18} aria-hidden="true" className="shrink-0" />
          {!collapsed && <span className="truncate text-sm font-medium">{title}</span>}
        </span>
        {!collapsed && (
          <ChevronDown
            size={16}
            aria-hidden="true"
            className={`shrink-0 text-slate-400 transition-transform duration-200 ${isOpen ? "rotate-180" : ""}`}
          />
        )}
      </button>

      {!collapsed && (
        <div
          id={panelId}
          aria-hidden={!isOpen}
          inert={!isOpen}
          className={`grid transition-[grid-template-rows,opacity] duration-200 ease-in-out ${isOpen ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"}`}
        >
          <div className="min-h-0 overflow-hidden">
            <div className="relative ml-[1.4rem] mt-1 space-y-0.5 border-l border-slate-200 py-0.5 pl-2 dark:border-white/10">
              {items.map((item) => (
                <SidebarSubItem
                  key={item.href}
                  item={item}
                  isActive={item.href === activeHref}
                />
              ))}
            </div>
          </div>
        </div>
      )}

      {collapsed && (
        <div
          id={panelId}
          role="group"
          aria-label={`${title} links`}
          hidden={!flyoutOpen || !isOpen}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.stopPropagation();
              setFlyoutOpen(false);
              if (isOpen) onToggle();
              buttonRef.current?.focus();
            }
          }}
          className="fixed z-[60] ml-1 max-h-[calc(100vh-1rem)] w-56 overflow-y-auto rounded-xl border border-slate-200 bg-white p-2 shadow-xl shadow-slate-900/10 dark:border-white/10 dark:bg-[#151B24] dark:shadow-black/30"
          style={{ left: 64, top: Math.max(8, flyoutTop) }}
        >
          <p className="px-3 pb-1 pt-2 text-xs font-semibold text-slate-500 dark:text-slate-400">{title}</p>
          <div className="space-y-0.5">
            {items.map((item) => (
              <SidebarSubItem
                key={item.href}
                item={item}
                isActive={item.href === activeHref}
                onClick={() => setFlyoutOpen(false)}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
