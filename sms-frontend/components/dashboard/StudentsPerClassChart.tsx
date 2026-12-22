"use client";

import { useTheme } from "@/app/context/ThemeContext";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import ChartCard from "./ChartCard";
import CustomTooltip from "./CustomTooltip";

interface StudentsPerClassChartProps {
  data: { class: string; students: number }[];
  fullWidth?: boolean;
}

export default function StudentsPerClassChart({ data }: StudentsPerClassChartProps) {
  const { mode } = useTheme();
  const gridColor = "var(--border)";
  const axisStyle = {
    fill: "var(--text-muted)",
    fontSize: 11,
  };

  return (
    <ChartCard title="Students Per Class" subtitle="Enrolment breakdown by grade">
      {data.length ? (
        <ResponsiveContainer width="100%" height={240}>
          <BarChart key={mode} data={data} barSize={26} margin={{ top: 4, right: 4, left: -8, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
            <XAxis dataKey="class" tick={axisStyle} axisLine={false} tickLine={false} />
            <YAxis tick={axisStyle} axisLine={false} tickLine={false} allowDecimals={false} />
            <Tooltip content={<CustomTooltip />} cursor={{ fill: "rgba(128,128,128,0.06)" }} />
            <Bar
              dataKey="students"
              fill="var(--brand-decor)"
              radius={[5, 5, 0, 0]}
              background={{ fill: "rgba(128,128,128,0.04)", radius: 5 }}
            />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <div role="status" className="flex h-[240px] items-center justify-center rounded-xl bg-muted px-4 text-center text-sm text-secondary">
          No class enrolment data is available.
        </div>
      )}
    </ChartCard>
  );
}
