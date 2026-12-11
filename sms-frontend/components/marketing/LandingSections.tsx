import Link from "next/link";
import { BarChart3, BookOpen, CalendarCheck, Cloud, FileText, GraduationCap, LockKeyhole, MessageSquare, Smartphone, UsersRound, Wallet, Zap } from "lucide-react";
import ProductPreview from "./ProductPreview";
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
  return <div className="mx-auto mb-12 max-w-2xl text-center"><p className="mb-3 text-xs font-bold uppercase tracking-[.2em] text-violet-600">{eyebrow}</p><h2 className="text-3xl font-bold tracking-tight text-slate-950 dark:text-white sm:text-4xl">{title}</h2><p className="mt-4 text-base leading-7 text-slate-600 dark:text-slate-300">{copy}</p></div>;
}

export function TrustSection() {
  return <section className="border-y border-slate-200 bg-white py-12 dark:border-slate-800 dark:bg-slate-950"><div className="mx-auto grid max-w-6xl gap-8 px-5 md:grid-cols-[1.1fr_2fr] md:items-center"><div><p className="text-sm font-semibold text-slate-800 dark:text-slate-100">Built for the people behind every school day</p><p className="mt-2 text-sm leading-6 text-slate-500 dark:text-slate-400">One workspace for administrators, teachers and finance teams.</p></div><div className="grid grid-cols-3 gap-3">{[["Schools", "Multi-school workspaces"], ["Students", "Student lifecycle"], ["Teachers", "Role-based access"]].map(([label, value]) => <div key={label} className="rounded-2xl bg-slate-50 p-4 text-center dark:bg-slate-900"><p className="text-lg font-bold text-violet-700 dark:text-violet-300">{label}</p><p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">{value}</p></div>)}</div></div></section>;
}

export function FeatureSection() {
  return <section id="features" className="bg-slate-50 px-5 py-20 dark:bg-slate-900/60 sm:py-24"><div className="mx-auto max-w-6xl"><SectionTitle eyebrow="School operations" title="The essentials, connected" copy="Give your team one place to manage the routines that keep the school moving."/><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{features.map(([Icon,title,copy]) => <article key={title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900"><span className="mb-5 flex h-11 w-11 items-center justify-center rounded-xl bg-violet-50 text-violet-700 dark:bg-violet-950 dark:text-violet-300"><Icon size={21}/></span><h3 className="font-semibold text-slate-900 dark:text-white">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-600 dark:text-slate-300">{copy}</p></article>)}</div></div></section>;
}

export function WhySection() {
  return <section className="bg-white px-5 py-20 dark:bg-slate-950 sm:py-24"><div className="mx-auto max-w-6xl"><SectionTitle eyebrow="Designed around your team" title="Less friction in the school day" copy="Practical tools and clear access for the people who keep school operations moving."/><div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{strengths.map(([Icon,title,copy]) => <article key={title} className="flex gap-4 rounded-2xl border border-slate-200 p-5 dark:border-slate-800"><span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-700 dark:bg-violet-950 dark:text-violet-300"><Icon size={19}/></span><div><h3 className="font-semibold text-slate-900 dark:text-white">{title}</h3><p className="mt-1 text-sm leading-6 text-slate-600 dark:text-slate-300">{copy}</p></div></article>)}</div></div></section>;
}

export function ScreensSection() {
  const screens = [["Dashboard", "See a summary of school operations.", "dashboard"], ["Students and fees", "Review student records and payment workflows.", "fees"], ["Examinations", "Manage papers and saved results.", "exams"], ["Reports", "Explore academic and operational summaries.", "dashboard"]] as const;
  return <section id="product" className="overflow-hidden bg-violet-50/70 px-5 py-20 dark:bg-violet-950/20 sm:py-24"><div className="mx-auto max-w-6xl"><SectionTitle eyebrow="Product preview" title="A clearer view of school operations" copy="Explore interface previews built from synthetic content. No school or student records are shown."/><div className="space-y-8">{screens.map(([title,copy,screen],index) => <article key={title} className="grid items-center gap-8 rounded-3xl border border-violet-100 bg-white p-5 shadow-sm dark:border-violet-900 dark:bg-slate-900 md:grid-cols-2 md:p-8"><div className={index%2 ? "md:order-2" : ""}><p className="text-xs font-bold uppercase tracking-[.18em] text-violet-600">0{index+1} / {title}</p><h3 className="mt-3 text-2xl font-bold text-slate-950 dark:text-white">{title}</h3><p className="mt-3 max-w-md text-sm leading-7 text-slate-600 dark:text-slate-300">{copy}</p></div><div className={index%2 ? "md:order-1" : ""}><ProductPreview screen={screen}/></div></article>)}</div></div></section>;
}

export { PricingSection };

export function TestimonialSection() {
  return <section className="bg-slate-950 px-5 py-16 text-white"><div className="mx-auto max-w-6xl"><p className="text-center text-xs font-bold uppercase tracking-[.2em] text-violet-300">The Schoolix approach</p><h2 className="mx-auto mt-3 max-w-2xl text-center text-2xl font-bold sm:text-3xl">Tools shaped around real school routines.</h2><div className="mt-8 grid gap-4 md:grid-cols-3">{[["Connected day to day", "Bring common academic and administrative workflows into one workspace."], ["Clear school boundaries", "Keep organization records scoped to each school workspace."], ["Room to explore", "See the interface with sample content before deciding what fits your team."]].map(([title, copy]) => <article key={title} className="rounded-2xl border border-white/10 bg-white/5 p-5"><h3 className="font-semibold">{title}</h3><p className="mt-2 text-sm leading-6 text-slate-300">{copy}</p></article>)}</div><p className="mt-6 text-center text-xs text-slate-400">Customer testimonials will be added when approved school stories are available.</p></div></section>;
}

export function FaqSection() {
  return <section id="faq" className="bg-slate-50 px-5 py-20 dark:bg-slate-900/60 sm:py-24"><div className="mx-auto grid max-w-6xl gap-10 md:grid-cols-[.8fr_1.2fr]"><div><p className="text-xs font-bold uppercase tracking-[.2em] text-violet-600">FAQ</p><h2 className="mt-3 text-3xl font-bold text-slate-950 dark:text-white">Good questions.<br/>Clear answers.</h2></div><div className="divide-y divide-slate-200 dark:divide-slate-700">{faqs.map(([question,answer])=><details key={question} className="group py-5"><summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold text-slate-900 dark:text-slate-100">{question}<span className="text-violet-700 transition group-open:rotate-45">+</span></summary><p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600 dark:text-slate-300">{answer}</p></details>)}</div></div></section>;
}

export function FinalCta({ demoHref, demoUrl, contactEmail }: { demoHref?: string; demoUrl?: string; contactEmail?: string }) {
  return <section id="contact" className="px-5 py-16"><div className="mx-auto flex max-w-6xl flex-col gap-6 rounded-3xl bg-gradient-to-br from-violet-800 via-violet-700 to-indigo-700 p-8 text-white sm:p-12 md:flex-row md:items-center md:justify-between"><div><p className="text-xs font-bold uppercase tracking-[.18em] text-violet-200">A simpler school day starts here</p><h2 className="mt-3 text-3xl font-bold sm:text-4xl">Transform Your School<br className="hidden sm:block"/> Management Today</h2><p className="mt-3 max-w-xl text-sm leading-6 text-violet-100">Bring your team together around the work that matters.</p></div><div className="flex flex-wrap gap-3"><Link href="/signup" prefetch={false} className="rounded-xl bg-white px-5 py-3 text-sm font-semibold text-violet-800">Start Free Trial</Link>{demoHref ? <a href={demoHref} target={demoUrl ? "_blank" : undefined} rel={demoUrl ? "noopener noreferrer" : undefined} className="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">Book Demo</a> : <span className="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">Demo booking coming soon</span>}{contactEmail && <a href={`mailto:${contactEmail}?subject=Schoolix%20sales%20enquiry`} className="rounded-xl border border-white/40 px-5 py-3 text-sm font-semibold text-white">Contact Sales</a>}</div></div></section>;
}
