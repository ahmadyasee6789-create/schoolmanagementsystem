import { ArrowLeftRight, CalendarDays, Clock3, Users } from "lucide-react";
import DashboardStatCard from "@/components/dashboard/StatCard";

export function WithdrawalSummary({ values }: { values: { total_withdrawn: number; current_session: number; pending: number; transfers: number } }) {
  const cards = [
    { title: "Total withdrawn", value: values.total_withdrawn, icon: Users, colorHex: "#A78BFA", dimBgClass: "bg-violet-50 dark:bg-[#A78BFA]/10", sub: "Across academic sessions" },
    { title: "This academic session", value: values.current_session, icon: CalendarDays, colorHex: "#60A5FA", dimBgClass: "bg-blue-50 dark:bg-[#60A5FA]/10", sub: "Current school session" },
    { title: "Pending requests", value: values.pending, icon: Clock3, colorHex: "#F59E0B", dimBgClass: "bg-amber-50 dark:bg-[#F59E0B]/10", sub: "Awaiting administrative review" },
    { title: "Transfer cases", value: values.transfers, icon: ArrowLeftRight, colorHex: "#34D399", dimBgClass: "bg-green-50 dark:bg-[#34D399]/10", sub: "Recorded as a transfer" },
  ];
  return <div className="mb-6 grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">{cards.map((card) => <DashboardStatCard key={card.title} {...card} />)}</div>;
}
