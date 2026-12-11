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

const softTones: Record<StatTone, string> = {
  blue: "border-blue-200 bg-blue-50 text-blue-950 dark:border-blue-900 dark:bg-blue-950/50 dark:text-blue-100",
  green: "border-emerald-200 bg-emerald-50 text-emerald-950 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-100",
  cyan: "border-cyan-200 bg-cyan-50 text-cyan-950 dark:border-cyan-900 dark:bg-cyan-950/50 dark:text-cyan-100",
  amber: "border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-900 dark:bg-amber-950/50 dark:text-amber-100",
  red: "border-red-200 bg-red-50 text-red-950 dark:border-red-900 dark:bg-red-950/50 dark:text-red-100",
  purple: "border-purple-200 bg-purple-50 text-purple-950 dark:border-purple-900 dark:bg-purple-950/50 dark:text-purple-100",
};

const iconTones: Record<StatTone, string> = {
  blue: "bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-200",
  green: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900 dark:text-emerald-200",
  cyan: "bg-cyan-100 text-cyan-800 dark:bg-cyan-900 dark:text-cyan-200",
  amber: "bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-200",
  red: "bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-200",
  purple: "bg-purple-100 text-purple-700 dark:bg-purple-900 dark:text-purple-200",
};

export default function StatCard({ label, value, hint, icon: Icon, tone, variant = "soft" }: StatCardProps) {
  const hero = variant === "hero";

  return (
    <article
      aria-label={`${label}: ${value}`}
      className={`flex ${hero ? "min-h-[132px]" : "min-h-[124px]"} flex-col rounded-2xl border p-4 transition duration-150 hover:-translate-y-0.5 hover:shadow-md ${
        hero
          ? "border-emerald-600 bg-gradient-to-br from-emerald-600 to-teal-700 text-white shadow-sm"
          : `${softTones[tone]} shadow-sm`
      }`}
    >
      <div className="flex items-start justify-between gap-3">
        <p className={`text-sm font-medium ${hero ? "text-white" : "opacity-90"}`}>{label}</p>
        <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${hero ? "bg-white/20 text-white" : iconTones[tone]}`}>
          <Icon size={18} aria-hidden="true" />
        </span>
      </div>
      <p className={`mt-1 text-3xl font-bold tracking-tight ${hero ? "text-white" : ""}`}>{value}</p>
      <p className={`mt-auto pt-0.5 text-xs ${hero ? "text-white/90" : "opacity-80"}`}>{hint}</p>
    </article>
  );
}
