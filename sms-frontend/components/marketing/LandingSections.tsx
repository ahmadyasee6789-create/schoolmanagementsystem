import Link from "next/link";
import { BarChart3, BookOpen, CalendarCheck, Cloud, FileText, GraduationCap, LockKeyhole, MessageSquare, Smartphone, UsersRound, Wallet, Zap } from "lucide-react";
import LandingScreenshots from "./LandingScreenshots";
import PricingSection from "./PricingSection";

const features = [
  [UsersRound, "Student management", "Admissions, enrollment details and student histories in one place."],
  [CalendarCheck, "Attendance tracking", "Record classroom attendance and review school attendance summaries."],
  [Wallet, "Fee management", "Manage fee structures, collections, dues, receipts and payment history."],
  [BookOpen, "Examination management", "Set up terms, exams and subject papers for each class."],
  [FileText, "Results and DMCs", "Enter marks, review results and prepare printable student reports."],
  [CalendarCheck, "Timetable management", "Plan weekly class schedules and examination dates."],
  [GraduationCap, "Teacher management", "Connect school staff with the classes and subjects they support."],
  [UsersRound, "Parent communication", "Keep student information organized for school teams to share appropriately."],
  [MessageSquare, "Notifications", "Keep notification tools ready to connect to your school's communication workflow."],
  [BarChart3, "Reports and analytics", "Review academic, attendance and finance reports from the dashboard."],
] as const;

const strengths = [
  [Zap, "Straightforward workflows", "Clear screens for recurring school tasks."],
  [UsersRound, "Separate school workspaces", "Organization scoped records and staff access."],
  [Cloud, "Cloud ready", "Access the web application from your team's supported devices."],
  [LockKeyhole, "Role based access", "School roles help control access to sensitive operations."],
  [MessageSquare, "A team focused setup", "Use a demo to discuss setup and support for your school."],
  [Smartphone, "Works across screen sizes", "Responsive screens for common desktop and mobile widths."],
] as const;

const faqs = [
  ["What can we manage in Schoolix?", "Student records, classrooms, attendance, fees, examinations, results, staff payroll and reports are available in the application."],
  ["Can different schools use the system?", "Schoolix separates organization data and scopes access to the signed in school's workspace."],
  ["Can staff have different roles?", "Yes. The application uses roles for administrators, teachers and finance staff to scope permitted tasks."],
  ["How do we see the product?", "Choose Book Demo to contact the team or start registration to explore the school setup flow."],
  ["How much does it cost?", "Plans are shown for comparison. Contact the Schoolix team for current pricing and availability."],
];

function SectionTitle({ eyebrow, title, copy }: { eyebrow: string; title: string; copy: string }) {
  return <div className="mx-auto mb-12 max-w-2xl text-center"><p className="mb-3 text-xs font-bold uppercase tracking-[.2em] text-violet-600 dark:text-violet-300">{eyebrow}</p><h2 className="text-3xl font-bold tracking-tight text-slate-950 dark:text-white sm:text-4xl">{title}</h2><p className="mt-4 text-base leading-7 text-slate-600 dark:text-slate-300">{copy}</p></div>;
}

export function TrustSection() {
  const roles = [
    ["Administrators", "Keep student, classroom and school records organized."],
    ["Teachers", "Reach class, attendance and examination workflows."],
    ["Finance teams", "Review fee collections, balances and reports."],
  ];
  return <section className="border-y border-slate-200 bg-white py-12 dark:border-slate-800 dark:bg-slate-950"><div className="mx-auto grid max-w-6xl gap-8 px-5 md:grid-cols-[1.1fr_2fr] md:items-center"><div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">One school workspace, with a place for every team</p><p className="mt-2 text-sm leading-6 text-slate-500 dark:text-slate-400">Connect the daily work that keeps your school moving.</p></div><div className="grid gap-3 sm:grid-cols-3">{roles.map(([label, value]) => <div key={label} className="rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-900"><p className="text-sm font-bold text-violet-800 dark:text-violet-200">{label}</p><p className="mt-2 text-xs leading-5 text-slate-600 dark:text-slate-400">{value}</p></div>)}</div></div></section>;
}

export function FeatureSection() {
  return <section id="features" className="bg-slate-50 px-5 py-20 dark:bg-slate-900/60 sm:py-24"><div className="mx-auto max-w-6xl"><SectionTitle eyebrow="Powerful school tools" title="The essentials for every school day" copy="From admissions and attendance to fee collection and results, keep your team's core routines connected."/><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{features.map(([Icon,title,copy]) => <article key={title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"><span className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-violet-50 text-violet-700 dark:bg-violet-950 dark:text-violet-300"><Icon size={21}/></span><h3 className="font-semibold text-slate-900 dark:text-white">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-300">{copy}</p></article>)}</div></div></section>;
}

export function WhySection() {
  return <section className="bg-white px-5 py-20 dark:bg-slate-950 sm:py-24"><div className="mx-auto max-w-6xl"><SectionTitle eyebrow="Designed around your team" title="Less friction in the school day" copy="Practical tools and clear access for the people who keep school operations moving."/><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{strengths.map(([Icon,title,copy]) => <article key={title} className="flex gap-4 rounded-2xl border border-slate-200 p-5 dark:border-slate-800"><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300"><Icon size={19}/></span><div><h3 className="font-semibold text-slate-900 dark:text-white">{title}</h3><p className="mt-1 text-sm leading-6 text-slate-600 dark:text-slate-300">{copy}</p></div></article>)}</div></div></section>;
}

export function ScreensSection() {
  return <section id="product" className="overflow-hidden bg-violet-50/70 px-5 py-20 dark:bg-slate-900/60 sm:py-24"><div className="mx-auto max-w-6xl"><SectionTitle eyebrow="Inside Schoolix" title="A closer look at your school workspace" copy="Preview the dashboard and everyday workflows with synthetic sample records—never real student data."/><LandingScreenshots /></div></section>;
}

export { PricingSection };

export function WorkflowSection() {
  const workflows = [
    ["01", "Keep each student record connected", "Follow admission details, class enrollment, attendance and academic history together."],
    ["02", "Make fee activity easier to review", "Manage fee structures, collections, balances and payment history in the finance workflow."],
    ["03", "Carry exams through to results", "Organize exams, enter marks and prepare result sheets and DMCs for your classes."],
  ];
  return <section className="bg-slate-950 px-5 py-20 text-white sm:py-24"><div className="mx-auto max-w-6xl"><div className="mx-auto mb-12 max-w-2xl text-center"><p className="text-xs font-bold uppercase tracking-[.2em] text-violet-300">Connected school workflows</p><h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">From daily records to a clearer overview.</h2><p className="mt-4 text-base leading-7 text-slate-300">Move through the work your school already does, with key information available to the right team.</p></div><div className="grid gap-4 md:grid-cols-3">{workflows.map(([number,title,copy]) => <article key={number} className="rounded-2xl border border-white/10 bg-white/[.04] p-6 sm:p-7"><p className="text-xs font-bold tracking-[.18em] text-violet-300">{number}</p><h3 className="mt-5 text-lg font-semibold">{title}</h3><p className="mt-3 text-sm leading-7 text-slate-300">{copy}</p></article>)}</div></div></section>;
}

export function FaqSection() {
  return <section id="faq" className="bg-slate-50 px-5 py-20 dark:bg-slate-900/60 sm:py-24"><div className="mx-auto grid max-w-6xl gap-10 md:grid-cols-[.8fr_1.2fr]"><div><p className="text-xs font-bold uppercase tracking-[.2em] text-violet-600 dark:text-violet-300">FAQ</p><h2 className="mt-3 text-3xl font-bold text-slate-950 dark:text-white">Good questions.<br/>Clear answers.</h2></div><div className="divide-y divide-slate-200 dark:divide-slate-700">{faqs.map(([question,answer])=><details key={question} className="group py-5"><summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold text-slate-900 dark:text-slate-100">{question}<span className="text-violet-700 transition group-open:rotate-45">+</span></summary><p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600 dark:text-slate-300">{answer}</p></details>)}</div></div></section>;
}

export function FinalCta({ demoHref, demoUrl, contactEmail }: { demoHref?: string; demoUrl?: string; contactEmail?: string }) {
  return <section id="contact" className="px-5 py-16"><div className="mx-auto flex max-w-6xl flex-col gap-6 rounded-3xl bg-gradient-to-br from-violet-800 via-violet-700 to-indigo-700 p-8 text-white sm:p-12 md:flex-row md:items-center md:justify-between"><div><p className="text-xs font-bold uppercase tracking-[.18em] text-violet-200">A simpler school day starts here</p><h2 className="mt-3 text-3xl font-bold sm:text-4xl">Transform Your School<br className="hidden sm:block"/> Management Today</h2><p className="mt-3 max-w-xl text-sm leading-6 text-violet-100">Bring your team together around the work that matters.</p></div><div className="flex flex-wrap gap-3"><Link href="/request-demo" prefetch={false} className="rounded-xl bg-white px-5 py-3 text-sm font-semibold text-violet-800">Request Demo</Link>{demoHref ? <a href={demoHref} target={demoUrl ? "_blank" : undefined} rel={demoUrl ? "noopener noreferrer" : undefined} className="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">Book Demo</a> : <span className="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">Demo booking coming soon</span>}{contactEmail && <a href={`mailto:${contactEmail}?subject=Schoolix%20sales%20enquiry`} className="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">Contact Sales</a>}</div></div></section>;
}
