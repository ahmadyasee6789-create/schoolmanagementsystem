"use client";

import { useTheme } from "@/app/context/ThemeContext";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import ChartCard from "./ChartCard";
import CustomTooltip, { MONTHS_SHORT } from "./CustomTooltip";

interface MonthlyFinancialChartProps {
  data: { month: number; Revenue: number; Salary: number; Expense: number; Net: number }[];
  year: number | string;
}

export default function MonthlyFinancialChart({ data, year }: MonthlyFinancialChartProps) {
  const { mode } = useTheme();
  const gridColor = "var(--border)";
  const axisStyle = {
    fill: "var(--text-muted)",
    fontSize: 11,
  };

  return (
    <ChartCard title="Monthly financial overview" subtitle={`${year} · Revenue, salaries, expenses and net profit`}>
      {data.length ? (
        <ResponsiveContainer width="100%" height={290}>
          <BarChart key={mode} data={data} barSize={12} barGap={2} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
            <XAxis
              dataKey="month"
              tick={axisStyle}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v) => MONTHS_SHORT[v - 1]}
              interval="preserveStartEnd"
              minTickGap={4}
            />
            <YAxis
              tick={axisStyle}
              axisLine={false}
              tickLine={false}
              width={76}
              tickFormatter={(v) => new Intl.NumberFormat("en-PK", { maximumFractionDigits: 2 }).format(v)}
            />
            <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(128,128,128,0.05)" }} />
            <Legend
              iconType="circle"
              iconSize={7}
              wrapperStyle={{ paddingTop: 8 }}
              formatter={(v) => <span className="text-xs text-secondary">{v}</span>}
            />
            <Bar dataKey="Revenue" fill="var(--success)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="Expense" fill="var(--danger)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="Salary" fill="var(--accent)" radius={[4, 4, 0, 0]} />
            <Bar dataKey="Net" fill="var(--brand-action)" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <div role="status" className="flex h-[290px] items-center justify-center rounded-xl bg-muted px-4 text-center text-sm text-secondary">
          No monthly financial data is available for {year}.
        </div>
      )}
    </ChartCard>
  );
}
