"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import toast from "react-hot-toast";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";
import { escapeHtml, printReport } from "@/components/reports/reportExport";
import { inputClass, PageHeader } from "@/components/exams/ExamUi";
import type { TimetableOptions, TimetablePaper } from "@/components/exams/timetableTypes";

type Priority = "low" | "medium" | "high";
type Paper = TimetablePaper & { grade_id: number; timetable_priority: Priority };
type Options = Omit<TimetableOptions, "exam_papers"> & { exam_papers: Paper[] };
type Rules = {
  exams_per_day: number;
  start_time: string;
  exam_duration_minutes: number;
  break_minutes: number;
  avoid_friday: boolean;
  avoid_sunday: boolean;
};
type Entry = { subject_id: number; subject: string; date: string; start_time: string; end_time: string };
type Preview = { entries: Entry[]; score: number };
type Request = {
  exam_id: number; class_id: number; section_ids: number[];
  start_date: string; end_date: string; rules: Rules; priorities: Record<number, Priority>;
};
const button = "rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-50 dark:border-white/20";
const primary = button + " bg-violet-700 text-white";

function errorMessage(error: unknown) {
  const detail = isAxiosError(error) ? error.response?.data?.detail : null;
  return typeof detail === "string" ? detail : "Check the dates, subjects and rules, then try again.";
}

export default function GeneratorPage() {
  const { user, loading } = useAuthStore();
  const [year, setYear] = useState<number>();
  const admin = user?.org_role === "admin";
  const settings = useQuery({
    queryKey: ["generator-settings", user?.org_id],
    enabled: admin,
    queryFn: async () => (await api.get<{ rules: Rules; holidays: string[] }>("/exam-timetable/generator-settings")).data,
  });
  const options = useQuery({
    queryKey: ["generator-options", user?.org_id, year],
    enabled: admin,
    queryFn: async () => (await api.get<Options>("/exam-timetable/options", { params: { academic_year_id: year } })).data,
  });

  if (loading) return <p className="p-6">Loading your account...</p>;
  if (!admin) return <p className="p-6">Only school administrators can generate timetables.</p>;
  return (
    <main className="space-y-6 p-4 sm:p-8">
      <PageHeader title="Smart Timetable Generator" subtitle="Schedule exam papers across one or more sections." />
      <label className="block max-w-sm">Academic year
        <select className={inputClass} value={year ?? options.data?.selected_academic_year_id ?? ""}
          onChange={event => setYear(Number(event.target.value))}>
          <option value="" disabled>Select academic year</option>
          {options.data?.academic_years.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      </label>
      {options.isError || settings.isError ? (
        <button className={button} onClick={() => { void options.refetch(); void settings.refetch(); }}>Retry loading generator</button>
      ) : options.data && settings.data ? (
        <GeneratorForm key={options.data.selected_academic_year_id} options={options.data}
          defaults={settings.data.rules} holidays={settings.data.holidays} refreshHolidays={() => void settings.refetch()} />
      ) : <p role="status">Loading exam options...</p>}
    </main>
  );
}

function GeneratorForm({ options, defaults, holidays, refreshHolidays }: {
  options: Options; defaults: Rules; holidays: string[]; refreshHolidays: () => void;
}) {
  const [examId, setExamId] = useState(0);
  const [grade, setGrade] = useState(0);
  const [sections, setSections] = useState<number[]>([]);
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [rules, setRules] = useState({ ...defaults, start_time: defaults.start_time.slice(0, 5) });
  const [priorities, setPriorities] = useState<Record<number, Priority>>({});
  const [holiday, setHoliday] = useState("");
  const [preview, setPreview] = useState<Preview>();
  const [snapshot, setSnapshot] = useState<Request>();
  const [edited, setEdited] = useState(false);
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState<number>();
  const [error, setError] = useState("");
  const papers = options.exam_papers.filter(paper => paper.exam_id === examId);
  const grades = new Map(papers.map(paper => [paper.grade_id, paper.classroom_name]));
  const rooms = new Map(papers.filter(paper => paper.grade_id === grade).map(paper => [paper.classroom_id, paper.section]));
  const subjects = new Map(papers.filter(paper => sections.includes(paper.classroom_id)).map(paper => [paper.subject_id, paper]));

  function invalidate() {
    setPreview(undefined);
    setSaved(false);
    setError("");
  }

  async function generate(save = false) {
    const payload = save ? snapshot : {
      exam_id: examId, class_id: sections[0], section_ids: sections.slice(1),
      start_date: start, end_date: end, rules, priorities,
    };
    if (!payload || (save && !preview)) return;
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post<Preview>(save ? "/exam-timetable/generate/save" : "/exam-timetable/generate",
        save ? { ...payload, entries: preview?.entries } : payload);
      setSnapshot(payload);
      setPreview(data);
      setEdited(false);
      setSaved(save);
      if (save) toast.success("Timetable saved");
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function updateHoliday(day: string, remove = false) {
    setBusy(true);
    invalidate();
    try {
      if (remove) await api.delete("/exam-timetable/generator-holidays/" + day);
      else await api.put("/exam-timetable/generator-holidays/" + day);
      refreshHolidays();
      setHoliday("");
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  function changeEntry(index: number, patch: Partial<Entry>) {
    setPreview(current => current && {
      ...current, entries: current.entries.map((row, position) => position === index ? { ...row, ...patch } : row),
    });
    setEdited(true);
  }

  function swapSlots(from: number, to: number) {
    if (!preview || from === to) return;
    const entries = [...preview.entries];
    const { subject_id: fromId, subject: fromName } = entries[from];
    const { subject_id: toId, subject: toName } = entries[to];
    entries[from] = { ...entries[from], subject_id: toId, subject: toName };
    entries[to] = { ...entries[to], subject_id: fromId, subject: fromName };
    setPreview({ ...preview, entries });
    setEdited(true);
  }

  function print() {
    if (!preview) return;
    const rows = preview.entries.map(row =>
      "<tr>" + [row.date, row.subject, row.start_time.slice(0, 5), row.end_time.slice(0, 5)]
        .map(value => "<td>" + escapeHtml(value) + "</td>").join("") + "</tr>").join("");
    const title = saved ? "Exam Timetable" : "Draft Exam Timetable";
    const examName = options.exams.find(exam => exam.id === examId)?.name;
    const sectionNames = sections.map(id => rooms.get(id)).join(", ");
    void printReport(title, "<style>body{font-family:Arial}table{width:100%;border-collapse:collapse}td,th{padding:8px;border:1px solid #ccc}</style>",
      "<h1>" + title + "</h1><p>" + escapeHtml(examName) + " &middot; " + escapeHtml(grades.get(grade)) +
      " &middot; " + escapeHtml(sectionNames) + "</p><table><thead><tr><th>Date</th><th>Subject</th><th>Starts</th><th>Ends</th></tr></thead><tbody>" +
      rows + "</tbody></table>");
  }

  return (
    <div className="space-y-6">
      <form onChange={invalidate} onSubmit={event => { event.preventDefault(); void generate(); }}>
        <fieldset disabled={busy} className="grid gap-4 rounded-xl border border-slate-200 p-5 dark:border-white/10 sm:grid-cols-2 lg:grid-cols-3">
          <label>Exam<select className={inputClass} required value={examId || ""} onChange={event => {
            const id = Number(event.target.value);
            const exam = options.exams.find(item => item.id === id);
            setExamId(id); setGrade(0); setSections([]); setPriorities({});
            setStart(exam?.start_date ?? ""); setEnd(exam?.end_date ?? "");
          }}>
            <option value="">Select draft exam</option>
            {options.exams.filter(exam => !exam.is_locked && !exam.is_published).map(exam => (
              <option key={exam.id} value={exam.id}>{exam.name}</option>
            ))}
          </select></label>
          <label>Class<select className={inputClass} required value={grade || ""} onChange={event => {
            setGrade(Number(event.target.value)); setSections([]); setPriorities({});
          }}>
            <option value="">Select class</option>
            {[...grades].map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </select></label>
          <fieldset><legend>Sections</legend>
            {[...rooms].map(([id, name]) => <label className="mr-3 inline-flex gap-1" key={id}>
              <input type="checkbox" checked={sections.includes(id)} onChange={event => {
                setSections(current => event.target.checked ? [...current, id] : current.filter(value => value !== id));
                setPriorities({});
              }} />{name}
            </label>)}
          </fieldset>
          <label>Start date<input className={inputClass} type="date" required value={start} onChange={event => setStart(event.target.value)} /></label>
          <label>End date<input className={inputClass} type="date" required min={start} value={end} onChange={event => setEnd(event.target.value)} /></label>
          <label>Start time<input className={inputClass} type="time" required value={rules.start_time} onChange={event => setRules({ ...rules, start_time: event.target.value })} /></label>
          {([
            ["Exams per day", "exams_per_day", 1, 8],
            ["Duration (minutes)", "exam_duration_minutes", 1, 720],
            ["Break (minutes)", "break_minutes", 0, 240],
          ] as const).map(([label, key, min, max]) => <label key={key}>{label}
            <input className={inputClass} required type="number" min={min} max={max}
              value={rules[key]} onChange={event => setRules({ ...rules, [key]: Number(event.target.value) })} />
          </label>)}
          {(["avoid_friday", "avoid_sunday"] as const).map(key => <label key={key} className="flex items-center gap-2">
            <input type="checkbox" checked={rules[key]} onChange={event => setRules({ ...rules, [key]: event.target.checked })} />
            {key === "avoid_friday" ? "Avoid Fridays" : "Avoid Sundays"}
          </label>)}
          {subjects.size > 0 && <fieldset className="grid gap-3 sm:col-span-2 lg:col-span-3 sm:grid-cols-3">
            <legend className="mb-2 font-semibold">Subject priorities</legend>
            {[...subjects.values()].map(paper => <label key={paper.subject_id}>{paper.subject_name}
              <select className={inputClass} value={priorities[paper.subject_id] ?? paper.timetable_priority}
                onChange={event => setPriorities({ ...priorities, [paper.subject_id]: event.target.value as Priority })}>
                <option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option>
              </select>
            </label>)}
          </fieldset>}
          <div><button className={primary} disabled={!sections.length || !subjects.size}>
            {busy ? "Working..." : preview && !saved ? "Regenerate" : "Generate Timetable"}
          </button></div>
        </fieldset>
      </form>

      <details className="rounded-xl border border-slate-200 p-4 dark:border-white/10">
        <summary className="cursor-pointer font-semibold">School holidays</summary>
        <p className="my-2 text-sm">The generator skips school holidays automatically.</p>
        <div className="flex flex-wrap gap-2">
          <input aria-label="Holiday date" className={inputClass} type="date" value={holiday} onChange={event => setHoliday(event.target.value)} />
          <button className={button} disabled={!holiday || busy} onClick={() => void updateHoliday(holiday)}>Add holiday</button>
        </div>
        <ul className="mt-3 flex flex-wrap gap-2">{holidays.map(day => <li key={day} className={button}>
          {day} <button disabled={busy} className="ml-2 underline" onClick={() => {
            if (window.confirm("Remove " + day + " from school holidays?")) void updateHoliday(day, true);
          }}>Remove</button>
        </li>)}</ul>
      </details>

      {error && <p role="alert" className="rounded-lg bg-red-100 p-3 text-red-900">{error}</p>}
      {preview && <section className="space-y-4">
        <h2 className="text-lg font-semibold">{saved ? "Saved timetable" : "Timetable preview"}</h2>
        <p>{edited ? "Quality score will be recalculated on save." : "Timetable quality " + preview.score + "/100"}</p>
        {!saved && <p className="text-sm">Drag a subject onto another row to swap its time slot, or edit the dates and times directly.</p>}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr>{["Subject", "Date", "Start time", "End time"].map(label => <th className="p-2" key={label}>{label}</th>)}</tr></thead>
            <tbody>{preview.entries.map((entry, index) => (
              <tr key={entry.subject_id} className="border-t border-slate-200 dark:border-white/10"
                onDragOver={event => { if (!saved && !busy) event.preventDefault(); }}
                onDrop={event => {
                  event.preventDefault();
                  if (!saved && !busy && dragging !== undefined) swapSlots(dragging, index);
                  setDragging(undefined);
                }}>
                <th className="p-2" draggable={!saved && !busy} onDragStart={event => {
                  event.dataTransfer.setData("text/plain", String(index));
                  setDragging(index);
                }} onDragEnd={() => setDragging(undefined)}>{entry.subject}</th>
                {(["date", "start_time", "end_time"] as const).map(key => <td className="p-2" key={key}>
                  <input aria-label={entry.subject + " " + key.replaceAll("_", " ")} className={inputClass}
                    type={key === "date" ? "date" : "time"} disabled={saved || busy}
                    value={key === "date" ? entry[key] : entry[key].slice(0, 5)}
                    onChange={event => changeEntry(index, { [key]: event.target.value })} />
                </td>)}
              </tr>
            ))}</tbody>
          </table>
        </div>
        <div className="flex flex-wrap gap-3">
          {!saved && <button className={primary} disabled={busy} onClick={() => void generate(true)}>Save timetable</button>}
          <button className={button} onClick={print}>Print / Save as PDF</button>
        </div>
      </section>}
    </div>
  );
}
