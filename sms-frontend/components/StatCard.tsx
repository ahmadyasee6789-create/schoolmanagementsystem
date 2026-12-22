import type { LucideIcon } from "lucide-react";

type StatTone = "blue" | "green" | "cyan" | "amber" | "red" | "purple";
type StatVariant = "soft" | "hero";

interface StatCardProps {
  label: string;
  value: string | number;
  hint: string;
  icon: LucideIcon;
  tone: StatTone;
  variant?: StatVariant;
}

const iconTones: Record<StatTone, string> = {
  blue: "text-blue-700 dark:text-blue-300",
  green: "text-emerald-700 dark:text-emerald-300",
  cyan: "text-cyan-800 dark:text-cyan-300",
  amber: "text-amber-800 dark:text-amber-300",
  red: "text-red-700 dark:text-red-300",
  purple: "text-brand-link",
};

const valueTones: Record<StatTone, string> = {
  blue: "text-foreground",
  green: "text-emerald-700 dark:text-emerald-300",
  cyan: "text-foreground",
  amber: "text-amber-800 dark:text-amber-300",
  red: "text-red-700 dark:text-red-300",
  purple: "text-brand-link",
};

export default function StatCard({ label, value, hint, icon: Icon, tone, variant = "soft" }: StatCardProps) {
  const hero = variant === "hero";

  return (
    <article
      aria-label={`${label}: ${value}`}
      className={`relative flex ${hero ? "min-h-[132px]" : "min-h-[124px]"} flex-col overflow-hidden rounded-2xl border bg-surface p-4 shadow-sm transition-[border-color,box-shadow,transform] duration-150 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md dark:hover:border-slate-600 motion-reduce:transform-none ${
        hero
          ? "border-emerald-200 dark:border-emerald-900"
          : "border-line"
      }`}
    >
      {hero && <span aria-hidden="true" className="absolute inset-x-0 top-0 h-0.5 bg-emerald-600 dark:bg-emerald-400" />}
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-secondary">{label}</p>
        <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-muted ${iconTones[tone]}`}>
          <Icon size={18} aria-hidden="true" />
        </span>
      </div>
      <p className={`mt-1 min-w-0 break-words text-2xl font-bold tracking-tight tabular-nums sm:text-3xl ${valueTones[tone]}`}>{value}</p>
      <p className="mt-auto pt-0.5 text-xs text-subtle">{hint}</p>
    </article>
  );
}
