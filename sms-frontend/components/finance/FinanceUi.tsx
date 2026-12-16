"use client";

import type { LucideIcon } from "lucide-react";
import { ChevronLeft, ChevronRight } from "lucide-react";

export const money = (value: number) =>
  `PKR ${new Intl.NumberFormat("en-PK", { maximumFractionDigits: 0 }).format(value ?? 0)}`;
export const errorMessage = (error: unknown, fallback: string) =>
  (error as { response?: { data?: { detail?: string } } })?.response?.data
    ?.detail ?? fallback;

export const panelClass =
  "rounded-xl border border-line bg-surface";
export const tableHeadClass =
  "px-4 py-3 text-left text-xs font-semibold uppercase tracking-wide text-subtle";
export const tableCellClass =
  "px-4 py-3 text-sm text-secondary";

export function SectionLabel({
  icon: Icon,
  children,
}: {
  icon?: LucideIcon;
  children: React.ReactNode;
}) {
  return (
    <h3 className="mb-3 flex items-center gap-2 border-l-2 border-brand-decor pl-2 text-xs font-bold uppercase tracking-wide text-subtle">
      {Icon && <Icon size={14} className="text-brand-decor" />}
      {children}
    </h3>
  );
}

export function Money({
  value,
  className = "",
  fractionDigits = 0,
}: {
  value: number;
  className?: string;
  fractionDigits?: number;
}) {
  return (
    <span
      className={`font-mono text-sm font-semibold text-slate-800 dark:text-slate-100 ${className}`}
    >
      {fractionDigits === 0 ? money(value) : `PKR ${new Intl.NumberFormat("en-PK", {
        minimumFractionDigits: fractionDigits, maximumFractionDigits: fractionDigits,
      }).format(value ?? 0)}`}
    </span>
  );
}

export function Badge({
  children,
  tone = "purple",
}: {
  children: React.ReactNode;
  tone?: "purple" | "blue" | "green" | "red" | "slate";
}) {
  const tones = {
    purple: "border-brand-decor/25 bg-brand-soft text-brand-link",
    blue: "border-info/25 bg-info-soft text-info",
    green:
      "border-success/25 bg-success-soft text-success",
    red: "border-danger/25 bg-danger-soft text-danger",
    slate:
      "border-slate-200 bg-slate-100 text-slate-600 dark:border-white/10 dark:bg-white/5 dark:text-slate-400",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md border px-2 py-1 text-xs font-semibold ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

export function InitialsAvatar({ name }: { name: string }) {
  const initials =
    name
      .split(" ")
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0])
      .join("")
      .toUpperCase() || "?";
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-soft text-xs font-bold text-brand-link">
      {initials}
    </span>
  );
}

export function DataTable({ children, label, showOnMobile = false }: { children: React.ReactNode; label?: string; showOnMobile?: boolean }) {
  return (
    <div
      className={`${panelClass} overflow-x-auto ${showOnMobile ? "block" : "hidden sm:block"}`}
      role={label ? "region" : undefined}
      aria-label={label}
      tabIndex={label ? 0 : undefined}
    >
      <table className="w-full min-w-max border-collapse">{children}</table>
    </div>
  );
}

export function Pagination({
  page,
  totalPages,
  onChange,
}: {
  page: number;
  totalPages: number;
  onChange: (page: number) => void;
}) {
  if (totalPages < 2) return null;
  return (
    <div className="flex items-center justify-center gap-3 border-t border-slate-100 px-4 py-3 dark:border-white/5">
      <button
        type="button"
        onClick={() => onChange(page - 1)}
        disabled={page === 1}
        className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-30 dark:text-slate-400 dark:hover:bg-white/5"
        aria-label="Previous page"
      >
        <ChevronLeft size={17} />
      </button>
      <span className="text-xs font-semibold text-subtle">
        Page {page} of {totalPages}
      </span>
      <button
        type="button"
        onClick={() => onChange(page + 1)}
        disabled={page === totalPages}
        className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-30 dark:text-slate-400 dark:hover:bg-white/5"
        aria-label="Next page"
      >
        <ChevronRight size={17} />
      </button>
    </div>
  );
}

export function LabeledField({
  label,
  required,
  children,
}: {
  label: string;
  required?: boolean;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-xs font-semibold text-secondary">
      {label}
      {required && <span className="ml-1 text-red-500">*</span>}
      <span className="mt-1.5 block">{children}</span>
    </label>
  );
}
