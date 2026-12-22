"use client";

import { useState } from "react";
import Link from "next/link";
import { Check } from "lucide-react";

const plans = [
  { name: "Starter", description: "A clear foundation for your school", features: ["Student and classroom records", "Attendance workflows", "Core school reports"] },
  { name: "Professional", description: "Connected tools for daily operations", features: ["Everything in Starter", "Fees and examinations", "Results and printable DMCs", "Staff and payroll workflows"] },
  { name: "Enterprise", description: "A tailored setup for broader needs", features: ["Everything in Professional", "Organization setup guidance", "Discuss rollout and support"] },
] as const;

export default function PricingSection() {
  const [billing, setBilling] = useState<"monthly" | "yearly">("monthly");
  return <section id="pricing" className="bg-white px-5 py-20 dark:bg-slate-950 sm:py-24">
    <div className="mx-auto max-w-6xl">
      <div className="mx-auto mb-10 max-w-2xl text-center">
        <p className="mb-3 text-xs font-bold uppercase tracking-[.2em] text-violet-600 dark:text-violet-300">Plans</p>
        <h2 className="text-3xl font-bold tracking-tight text-slate-950 dark:text-white sm:text-4xl">Choose a starting point</h2>
        <p className="mt-4 text-base leading-7 text-slate-600 dark:text-slate-300">Compare options and ask us for current pricing and availability for your school.</p>
        <div className="mt-6 inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 dark:border-slate-700 dark:bg-slate-900" aria-label="Preferred billing period">
          {(["monthly", "yearly"] as const).map((period) => <button key={period} type="button" aria-pressed={billing === period} onClick={() => setBilling(period)} className={`rounded-lg px-4 py-2 text-sm font-semibold capitalize focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-600 ${billing === period ? "bg-white text-violet-800 shadow-sm dark:bg-slate-800 dark:text-violet-200" : "text-slate-600 dark:text-slate-300"}`}>{period}{period === "yearly" && <span className="ml-2 text-xs font-medium text-violet-600 dark:text-violet-300">Ask about annual plans</span>}</button>)}
        </div>
        <p className="mt-2 text-xs text-slate-500 dark:text-slate-400" aria-live="polite">Selected billing preference: {billing} · final pricing confirmed with our team</p>
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        {plans.map(({ name, description, features }, index) => <article key={name} className={`relative rounded-3xl border p-7 ${index === 1 ? "border-violet-400 bg-violet-50 shadow-lg shadow-violet-100 dark:border-violet-500 dark:bg-violet-950/40 dark:shadow-none" : "border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"}`}>
          {index === 1 && <span className="absolute right-5 top-5 rounded-full bg-violet-700 px-3 py-1 text-xs font-semibold text-white">Popular</span>}
          <h3 className="text-xl font-bold text-slate-950 dark:text-white">{name}</h3><p className="mt-2 min-h-12 text-sm leading-6 text-slate-600 dark:text-slate-300">{description}</p>
          <p className="my-6 text-2xl font-bold text-slate-950 dark:text-white">Contact for pricing</p>
          <Link href="/request-demo" prefetch={false} className={`block rounded-xl px-4 py-3 text-center text-sm font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet-600 ${index === 1 ? "bg-violet-700 text-white hover:bg-violet-800" : "border border-slate-300 text-slate-800 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-100 dark:hover:bg-slate-800"}`}>Get started</Link>
          <ul className="mt-6 space-y-3">{features.map((feature) => <li key={feature} className="flex gap-2 text-sm text-slate-700 dark:text-slate-200"><Check size={17} className="shrink-0 text-violet-700 dark:text-violet-300" aria-hidden="true" />{feature}</li>)}</ul>
        </article>)}
      </div>
    </div>
  </section>;
}
