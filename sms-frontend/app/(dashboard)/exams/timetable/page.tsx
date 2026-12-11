"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { CalendarDays, Download, Plus, Search, ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";
import { escapeHtml, printReport } from "@/components/reports/reportExport";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";
import ExamTimetableEntryDialog from "@/components/exams/ExamTimetableEntryDialog";
import ExamTimetableTable from "@/components/exams/ExamTimetableTable";
import type { TeacherOption, TimetableEntry, TimetableForm, TimetableOptions } from "@/components/exams/timetableTypes";

type TeamMember = { member_id: number; full_name: string; role: string };
type ApiError = { response?: { data?: { detail?: string } } };

const inputClass = "w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-[#8B6DF2] dark:border-white/10 dark:bg-[#111827] dark:text-slate-100";
const initialOptions: TimetableOptions = { academic_years: [], selected_academic_year_id: null, exams: [], exam_papers: [] };

function Skeleton() {
  return <div className="space-y-4" aria-label="Loading exam timetable"><div className="grid gap-3 sm:grid-cols-3">{[1, 2, 3].map((item) => <div key={item} className="h-24 animate-pulse rounded-xl border border-slate-200 bg-slate-100 dark:border-white/10 dark:bg-white/5" />)}</div><div className="h-12 animate-pulse rounded-xl bg-slate-100 dark:bg-white/5" /><div className="h-72 animate-pulse rounded-xl bg-slate-100 dark:bg-white/5" /></div>;
}

export default function ExamTimetablePage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuthStore();
  const canManage = user?.org_role === "admin";
  const [options, setOptions] = useState<TimetableOptions>(initialOptions);
  const [entries, setEntries] = useState<TimetableEntry[]>([]);
  const [teachers, setTeachers] = useState<TeacherOption[]>([]);
  const [selectedYear, setSelectedYear] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [examFilter, setExamFilter] = useState("");
  const [classFilter, setClassFilter] = useState("");
  const [sectionFilter, setSectionFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [editing, setEditing] = useState<TimetableEntry | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<TimetableEntry | null>(null);
  const [deleting, setDeleting] = useState(false);

  const fetchEntries = useCallback(async (yearId: string) => {
    if (!yearId) { setEntries([]); return; }
    setLoading(true);
    try {
      const { data } = await api.get<TimetableEntry[]>("/exam-timetable", { params: {
        academic_year_id: Number(yearId), exam_id: examFilter || undefined,
        classroom_id: classFilter || undefined, section: sectionFilter || undefined,
        date_from: dateFrom || undefined, date_to: dateTo || undefined,
      } });
      setEntries(Array.isArray(data) ? data : []);
    } finally { setLoading(false); }
  }, [examFilter, classFilter, sectionFilter, dateFrom, dateTo]);

  const loadOptions = useCallback(async (yearId?: string) => {
    const response = await api.get<TimetableOptions>("/exam-timetable/options", { params: { academic_year_id: yearId ? Number(yearId) : undefined } });
    const data = response.data;
    setOptions(data);
    const nextYear = yearId || (data.selected_academic_year_id ? String(data.selected_academic_year_id) : "");
    setSelectedYear(nextYear);
    return { data, nextYear };
  }, []);

  useEffect(() => {
    if (authLoading) return;
    if (!user) { router.replace("/signin"); return; }
    let active = true;
    setLoading(true); setLoadError("");
    Promise.all([
      loadOptions(),
      canManage ? api.get<TeamMember[]>("/organization/team", { params: { role: "teacher" } }) : Promise.resolve({ data: [] as TeamMember[] }),
    ]).then(([, team]) => {
      if (active) setTeachers(team.data.map((member) => ({ member_id: member.member_id, full_name: member.full_name })));
    }).catch((error: unknown) => {
      if (active) { const detail = (error as ApiError).response?.data?.detail; setLoadError(detail || "Could not load the exam timetable. Try again."); }
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [authLoading, user, router, canManage, loadOptions]);

  useEffect(() => {
    if (!selectedYear) return;
    fetchEntries(selectedYear).catch((error: unknown) => toast.error((error as ApiError).response?.data?.detail || "Could not apply timetable filters"));
  }, [selectedYear, fetchEntries]);

  const visibleEntries = useMemo(() => entries.filter((entry) => {
    const needle = query.trim().toLocaleLowerCase();
    return !needle || [entry.subject_name, entry.exam_name, entry.classroom_name, entry.section, entry.room ?? "", entry.invigilator_name ?? ""]
      .some((value) => value.toLocaleLowerCase().includes(needle));
  }), [entries, query]);
  const pageSize = 12;
  const pageCount = Math.max(1, Math.ceil(visibleEntries.length / pageSize));
  const pageEntries = visibleEntries.slice((page - 1) * pageSize, page * pageSize);
  const classOptions = useMemo(() => {
    const seen = new Map<number, string>();
    options.exam_papers.forEach((paper) => seen.set(paper.classroom_id, paper.classroom_name));
    return [...seen].map(([id, name]) => ({ id, name }));
  }, [options.exam_papers]);
  const stats = useMemo(() => ({ total: visibleEntries.length,
    upcoming: visibleEntries.filter((entry) => entry.exam_date >= new Date().toISOString().slice(0, 10)).length,
    published: visibleEntries.filter((entry) => entry.exam_published).length }), [visibleEntries]);

  const changeYear = async (yearId: string) => {
    setSelectedYear(yearId); setLoading(true);
    try { await loadOptions(yearId); setLoadError(""); }
    catch (error) { setLoadError((error as ApiError).response?.data?.detail || "Could not load that academic year"); }
    finally { setLoading(false); }
  };

  const saveEntry = async (form: TimetableForm) => {
    setSaving(true);
    const payload = { ...form, exam_paper_id: Number(form.exam_paper_id),
      invigilator_member_id: form.invigilator_member_id ? Number(form.invigilator_member_id) : null,
      room: form.room.trim() || null, instructions: form.instructions.trim() || null };
    try {
      if (editing) await api.put(`/exam-timetable/${editing.id}`, payload);
      else await api.post("/exam-timetable", payload);
      toast.success(editing ? "Timetable entry updated" : "Timetable entry added");
      setDialogOpen(false); setEditing(null); await fetchEntries(selectedYear);
    } catch (error) { toast.error((error as ApiError).response?.data?.detail || "Could not save timetable entry"); }
    finally { setSaving(false); }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try { await api.delete(`/exam-timetable/${deleteTarget.id}`); toast.success("Timetable entry removed"); setDeleteTarget(null); await fetchEntries(selectedYear); }
    catch (error) { toast.error((error as ApiError).response?.data?.detail || "Could not remove timetable entry"); }
    finally { setDeleting(false); }
  };

  const openAdd = () => { setEditing(null); setDialogOpen(true); };
  const openEdit = (entry: TimetableEntry) => { setEditing(entry); setDialogOpen(true); };
  const resetFilters = () => { setQuery(""); setExamFilter(""); setClassFilter(""); setSectionFilter(""); setDateFrom(""); setDateTo(""); };
  const error = loadError || (dateFrom && dateTo && dateFrom > dateTo ? "Start date must not be after end date." : "");
  const canAdd = options.exam_papers.some((paper) => {
    const exam = options.exams.find((item) => item.id === paper.exam_id);
    return exam && !exam.is_published && !exam.is_locked;
  });

  useEffect(() => { setPage(1); }, [query, examFilter, classFilter, sectionFilter, dateFrom, dateTo, selectedYear]);

  return <main className="min-h-full bg-white p-4 dark:bg-[#0D1117] sm:p-6 md:p-8">
    <header className="mb-6 flex flex-wrap items-start justify-between gap-4"><div><div className="mb-2 inline-flex items-center gap-2 rounded-full border border-[#8B6DF2]/20 bg-[#8B6DF2]/10 px-3 py-1 text-xs font-semibold text-[#7957dc]"><CalendarDays size={14} /> Examination planning</div><h1 className="text-2xl font-bold text-slate-900 dark:text-slate-50">Exam Timetable</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Plan subject papers, rooms, invigilators, and dates for each class.</p></div><div className="flex flex-wrap gap-2"><button type="button" onClick={() => void printReport("Exam Timetable", "<style>body{font-family:Arial;padding:24px}table{width:100%;border-collapse:collapse}th,td{padding:10px;border:1px solid #ddd;text-align:left}</style>", `<h1>Exam Timetable</h1><table><thead><tr><th>Date</th><th>Exam</th><th>Class</th><th>Subject</th><th>Time</th><th>Room</th><th>Instructions</th></tr></thead><tbody>${visibleEntries.map(entry => `<tr><td>${escapeHtml(entry.exam_date)}</td><td>${escapeHtml(entry.exam_name)}</td><td>${escapeHtml(entry.classroom_name)} ${escapeHtml(entry.section)}</td><td>${escapeHtml(entry.subject_name)}</td><td>${escapeHtml(entry.start_time.slice(0,5))}–${escapeHtml(entry.end_time.slice(0,5))}</td><td>${escapeHtml(entry.room)}</td><td>${escapeHtml(entry.instructions)}</td></tr>`).join("")}</tbody></table>`)} disabled={!visibleEntries.length} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-40 dark:border-white/10 dark:text-slate-300 dark:hover:bg-white/5"><Download size={16} />Print / PDF</button>{canManage && <button type="button" onClick={openAdd} disabled={!canAdd} className="inline-flex items-center gap-2 rounded-lg bg-[#8B6DF2] px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-400 disabled:cursor-not-allowed disabled:opacity-50"><Plus size={17} />Add schedule</button>}</div></header>

    {loading ? <Skeleton /> : <>
      <section className="mb-5 grid gap-3 sm:grid-cols-3" aria-label="Timetable summary">
        {[{ label: "Scheduled papers", value: stats.total }, { label: "Upcoming papers", value: stats.upcoming }, { label: "Published papers", value: stats.published }].map((stat) => <article key={stat.label} className="rounded-xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-white/[0.03]"><p className="text-xs font-medium text-slate-500 dark:text-slate-400">{stat.label}</p><p className="mt-2 text-2xl font-bold text-slate-900 dark:text-slate-50">{stat.value}</p></article>)}
      </section>

      <section className="mb-5 rounded-xl border border-slate-200 bg-white p-4 dark:border-white/10 dark:bg-white/[0.03]" aria-label="Timetable filters"><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Academic year<select aria-label="Academic year" value={selectedYear} onChange={(event) => void changeYear(event.target.value)} className={`${inputClass} mt-1.5`}><option value="">Select academic year</option>{options.academic_years.map((year) => <option key={year.id} value={year.id}>{year.name}{year.is_active ? " (Active)" : ""}</option>)}</select></label><label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Exam<select value={examFilter} onChange={(event) => setExamFilter(event.target.value)} className={`${inputClass} mt-1.5`}><option value="">All exams</option>{options.exams.map((exam) => <option key={exam.id} value={exam.id}>{exam.name}</option>)}</select></label><label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Class<select value={classFilter} onChange={(event) => { setClassFilter(event.target.value); setSectionFilter(""); }} className={`${inputClass} mt-1.5`}><option value="">All classes</option>{classOptions.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label><label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Section<select value={sectionFilter} onChange={(event) => setSectionFilter(event.target.value)} className={`${inputClass} mt-1.5`}><option value="">All sections</option>{[...new Set(options.exam_papers.filter((paper) => !classFilter || paper.classroom_id === Number(classFilter)).map((paper) => paper.section))].sort().map((section) => <option key={section} value={section}>{section}</option>)}</select></label><label className="relative text-xs font-semibold text-slate-600 dark:text-slate-300 sm:col-span-2 lg:col-span-2">Search subject, exam, room or invigilator<span className="relative mt-1.5 block"><Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search timetable…" className={`${inputClass} pl-9`} /></span></label><label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Date from<input aria-label="Date from" type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} className={`${inputClass} mt-1.5`} /></label><label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Date to<input aria-label="Date to" type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} className={`${inputClass} mt-1.5`} /></label></div><div className="mt-3 flex justify-end"><button type="button" onClick={resetFilters} className="text-xs font-semibold text-[#7957dc] hover:underline">Clear filters</button></div></section>

      {error ? <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-500/20 dark:bg-red-500/10 dark:text-red-300">{error}<button type="button" onClick={() => { setLoadError(""); void fetchEntries(selectedYear).catch(() => setLoadError("Could not load the timetable.")); }} className="ml-3 font-semibold underline">Retry</button></div>
        : visibleEntries.length ? <><ExamTimetableTable entries={pageEntries} canManage={canManage} onEdit={openEdit} onDelete={setDeleteTarget} /><div className="mt-4 flex items-center justify-between gap-3 print:hidden"><p className="text-xs text-slate-500 dark:text-slate-400">Showing {((page - 1) * pageSize) + 1}–{Math.min(page * pageSize, visibleEntries.length)} of {visibleEntries.length}</p><div className="flex gap-2"><button type="button" disabled={page <= 1} onClick={() => setPage((current) => current - 1)} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 disabled:opacity-40 dark:border-white/10 dark:text-slate-300">Previous</button><span className="px-2 py-1.5 text-xs text-slate-500 dark:text-slate-400">Page {page} of {pageCount}</span><button type="button" disabled={page >= pageCount} onClick={() => setPage((current) => current + 1)} className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 disabled:opacity-40 dark:border-white/10 dark:text-slate-300">Next</button></div></div></>
        : <div className="flex min-h-72 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 px-5 text-center dark:border-white/10"><span className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-[#8B6DF2]/10 text-[#8B6DF2]"><CalendarDays size={23} /></span><h2 className="font-semibold text-slate-900 dark:text-slate-100">{options.academic_years.length ? "No timetable entries found" : "Create an academic year first"}</h2><p className="mt-1 max-w-md text-sm text-slate-500 dark:text-slate-400">{options.exam_papers.length ? "Add exam papers to this academic year, then schedule each subject." : "Create an exam, assign subjects to classes, and add exam papers before scheduling."}</p>{canManage && !options.academic_years.length && <button type="button" onClick={() => router.push("/academics/sessions")} className="mt-4 rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 dark:border-white/10 dark:text-slate-300"><ShieldCheck size={15} className="mr-2 inline" />Academic years</button>}</div>}
    </>}

    {dialogOpen && <ExamTimetableEntryDialog entry={editing} options={options} teachers={teachers} saving={saving} onClose={() => { if (!saving) { setDialogOpen(false); setEditing(null); } }} onSave={(form) => void saveEntry(form)} />}
    {deleteTarget && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4"><section role="alertdialog" aria-modal="true" aria-labelledby="delete-timetable-title" className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl dark:border-white/10 dark:bg-[#151c2b]"><h2 id="delete-timetable-title" className="font-bold text-slate-900 dark:text-slate-50">Remove timetable entry?</h2><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{deleteTarget.subject_name} for {deleteTarget.classroom_name} {deleteTarget.section} will be removed. This can only be done before the exam is published.</p><div className="mt-5 flex justify-end gap-2"><button type="button" disabled={deleting} onClick={() => setDeleteTarget(null)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-600 dark:border-white/10 dark:text-slate-300">Keep entry</button><button type="button" disabled={deleting} onClick={() => void confirmDelete()} className="rounded-lg bg-red-600 px-3 py-2 text-sm font-semibold text-white hover:bg-red-500 disabled:opacity-60">{deleting ? "Removing…" : "Remove entry"}</button></div></section></div>}
  </main>;
}
