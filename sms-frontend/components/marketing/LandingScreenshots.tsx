"use client";

import Image from "next/image";
import { useState } from "react";

type Screenshot = { title: string; description: string; file: string; alt: string; mobile?: boolean };

const screenshots: Screenshot[] = [
  { title: "School dashboard", description: "A quick view of enrolment, attendance and school finances.", file: "dashboard.webp", alt: "Schoolix dashboard with sample school statistics, attendance and revenue charts" },
  { title: "Student profile", description: "Student details, class information and academic history together.", file: "student-profile.webp", alt: "Schoolix student profile showing fictional student details and academic history" },
  { title: "Fee collection", description: "Review fee periods, payment history and outstanding balances.", file: "fee-collection.webp", alt: "Schoolix fee collection screen with fictional student payment rows and balances" },
  { title: "Attendance", description: "Follow daily class attendance with clear status summaries.", file: "attendance.webp", alt: "Schoolix attendance register with sample present, late and absent statuses" },
  { title: "Exams and report cards", description: "Manage examination results and printable student reports.", file: "exams-report-cards.webp", alt: "Schoolix examination results and report card view with synthetic marks" },
  { title: "Schoolix on mobile", description: "Common school tasks in a compact responsive layout.", file: "mobile-dashboard.webp", alt: "Schoolix mobile dashboard displayed on a narrow phone sized screen", mobile: true },
];

function ScreenshotCard({ screenshot, index }: { screenshot: Screenshot; index: number }) {
  const [missing, setMissing] = useState(false);
  const path = `/landing/${screenshot.file}`;
  return (
    <article className={`overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900 ${screenshot.mobile ? "md:col-span-2" : ""}`}>
      <div className={`relative ${screenshot.mobile ? "mx-auto aspect-[9/16] w-full max-w-[280px]" : "aspect-[16/10] w-full"} bg-slate-100 dark:bg-slate-950`}>
        {!missing ? <Image src={path} alt={screenshot.alt} width={screenshot.mobile ? 900 : 1440} height={screenshot.mobile ? 1600 : 900} sizes={screenshot.mobile ? "(max-width: 768px) 75vw, 280px" : "(max-width: 768px) 100vw, 50vw"} loading="lazy" className="h-full w-full object-cover object-top" onError={() => setMissing(true)} /> : null}
        {missing ? <div role="img" aria-label={screenshot.alt} className="absolute inset-0 flex flex-col items-center justify-center gap-2 border-b border-slate-200 bg-gradient-to-br from-slate-50 to-violet-50 dark:from-slate-900 dark:to-slate-950 dark:border-slate-800 p-5 text-center"><span className="text-xs font-semibold uppercase tracking-[.15em] text-violet-700 dark:text-violet-300">Screenshot placeholder</span><span className="text-sm text-slate-600 dark:text-slate-300">Add <code className="rounded bg-white px-1.5 py-0.5 text-slate-800 dark:bg-slate-800 dark:text-slate-200">{screenshot.file}</code> to <code className="rounded bg-white px-1.5 py-0.5 text-slate-800 dark:bg-slate-800 dark:text-slate-200">public/landing/</code></span></div> : null}
      </div>
      <div className="p-5"><p className="text-xs font-bold uppercase tracking-[.16em] text-violet-700 dark:text-violet-300">0{index + 1}</p><h3 className="mt-2 text-lg font-bold text-slate-900 dark:text-slate-100">{screenshot.title}</h3><p className="mt-1 text-sm leading-6 text-slate-600 dark:text-slate-300">{screenshot.description}</p></div>
    </article>
  );
}

export default function LandingScreenshots() {
  return <div className="grid items-start gap-5 md:grid-cols-2 xl:grid-cols-3">{screenshots.map((screenshot, index) => <ScreenshotCard key={screenshot.file} screenshot={screenshot} index={index} />)}</div>;
}
