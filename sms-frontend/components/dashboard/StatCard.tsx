interface StatCardProps {
  title: string;
  value: string | number;
  icon: React.ElementType;
  colorHex: string;
  dimBgClass: string;
  sub?: string;
  change?: string;
  delay?: number;
}

export default function StatCard({
  title, value, icon: Icon, colorHex, dimBgClass, sub, change, delay = 0,
}: StatCardProps) {
  const positive = change?.startsWith("▲");

  return (
    <div
      className="group relative flex min-h-[132px] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white p-4 shadow-[0_2px_10px_rgba(15,23,42,0.04)] transition-all duration-200 hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-md dark:border-white/10 dark:bg-[#161D2B] dark:shadow-none dark:hover:shadow-black/30 sm:p-5"
      style={{ animation: "fadeUp 0.5s ease both", animationDelay: `${delay}ms` }}
    >
      <div
        className="absolute left-0 right-0 top-0 h-[2px]"
        style={{ background: `linear-gradient(90deg, ${colorHex}, transparent)` }}
      />

      <div className="mb-2.5 flex items-start justify-between">
        <div
        className={`flex h-10 w-10 items-center justify-center rounded-xl border ${dimBgClass}`}
          style={{ borderColor: `${colorHex}25` }}
        >
          <Icon size={19} style={{ color: colorHex }} aria-hidden="true" />
        </div>
      </div>

      <p className="mb-1 text-xs font-medium text-slate-500 dark:text-slate-400">
        {title}
      </p>
      <h2 className="text-xl font-bold leading-tight tracking-tight text-slate-900 dark:text-slate-50 sm:text-2xl">
        {value}
      </h2>

      {sub && (
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{sub}</p>
      )}
      {change && <p className={`mt-auto pt-2 text-xs font-semibold ${positive ? "text-emerald-600 dark:text-emerald-400" : "text-red-600 dark:text-red-400"}`}>{change}</p>}

     
    </div>
  );
}
