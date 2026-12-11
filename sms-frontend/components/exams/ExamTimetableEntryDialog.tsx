"use client";

import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import type { TimetableEntry, TimetableForm, TimetableOptions, TeacherOption } from "./timetableTypes";
import { emptyTimetableForm } from "./timetableTypes";

const inputClass = "mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none transition-colors focus:border-[#8B6DF2] focus:ring-2 focus:ring-[#8B6DF2]/15 dark:border-white/10 dark:bg-white/5 dark:text-slate-100";

export default function ExamTimetableEntryDialog({
  entry, options, teachers, saving, onClose, onSave,
}: {
  entry: TimetableEntry | null;
  options: TimetableOptions;
  teachers: TeacherOption[];
  saving: boolean;
  onClose: () => void;
  onSave: (form: TimetableForm) => void;
}) {
  const [form, setForm] = useState<TimetableForm>(emptyTimetableForm);
  const [error, setError] = useState("");
  const papers = options.exam_papers.filter((paper) => {
    const exam = options.exams.find((item) => item.id === paper.exam_id);
    return exam && !exam.is_published && !exam.is_locked;
  });
  const selectedPaper = useMemo(() => papers.find((paper) => String(paper.id) === form.exam_paper_id), [papers, form.exam_paper_id]);
  const selectedExam = options.exams.find((exam) => exam.id === selectedPaper?.exam_id);

  useEffect(() => {
    if (!entry) { setForm(emptyTimetableForm); return; }
    setForm({ exam_paper_id: String(entry.exam_paper_id), exam_date: entry.exam_date,
      start_time: entry.start_time.slice(0, 5), end_time: entry.end_time.slice(0, 5),
      room: entry.room ?? "", invigilator_member_id: entry.invigilator_member_id ? String(entry.invigilator_member_id) : "",
      instructions: entry.instructions ?? "" });
  }, [entry]);

  const set = (key: keyof TimetableForm, value: string) => setForm((current) => ({ ...current, [key]: value }));
  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    if (!form.exam_paper_id || !form.exam_date || !form.start_time || !form.end_time) {
      setError("Choose an exam subject, date, and start/end time."); return;
    }
    if (form.end_time <= form.start_time) { setError("End time must be after start time."); return; }
    if (selectedExam && (form.exam_date < selectedExam.start_date || form.exam_date > selectedExam.end_date)) {
      setError("Choose a date within the selected exam schedule."); return;
    }
    onSave(form);
  };

  return <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/45 p-4" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !saving) onClose(); }}>
    <section role="dialog" aria-modal="true" aria-labelledby="timetable-dialog-title" className="my-auto w-full max-w-2xl rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl dark:border-white/10 dark:bg-[#151c2b] sm:p-6">
      <div className="mb-5 flex items-start justify-between gap-4"><div><h2 id="timetable-dialog-title" className="text-lg font-bold text-slate-900 dark:text-slate-50">{entry ? "Edit timetable entry" : "Add timetable entry"}</h2><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Schedule a subject for a class within its exam dates.</p></div><button type="button" aria-label="Close" disabled={saving} onClick={onClose} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-white/5"><X size={18} /></button></div>
      <form onSubmit={submit} className="space-y-4">
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">Exam, class and subject <span className="text-red-500">*</span>
          <select required value={form.exam_paper_id} onChange={(event) => { set("exam_paper_id", event.target.value); set("exam_date", ""); }} className={inputClass}><option value="">Select exam subject</option>{papers.map((paper) => <option key={paper.id} value={paper.id}>{paper.exam_name} · {paper.classroom_name} {paper.section} · {paper.subject_name}</option>)}</select>
        </label>
        {selectedExam && <p className="-mt-2 text-xs text-slate-500 dark:text-slate-400">Exam dates: {selectedExam.start_date} to {selectedExam.end_date}</p>}
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">Exam date <span className="text-red-500">*</span><input required type="date" min={selectedExam?.start_date} max={selectedExam?.end_date} value={form.exam_date} onChange={(event) => set("exam_date", event.target.value)} className={inputClass} /></label>
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">Start time <span className="text-red-500">*</span><input required type="time" value={form.start_time} onChange={(event) => set("start_time", event.target.value)} className={inputClass} /></label>
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">End time <span className="text-red-500">*</span><input required type="time" value={form.end_time} onChange={(event) => set("end_time", event.target.value)} className={inputClass} /></label>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">Room<input maxLength={120} value={form.room} onChange={(event) => set("room", event.target.value)} placeholder="e.g. Hall 2" className={inputClass} /></label>
          <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">Invigilator<select value={form.invigilator_member_id} onChange={(event) => set("invigilator_member_id", event.target.value)} className={inputClass}><option value="">Unassigned</option>{teachers.map((teacher) => <option key={teacher.member_id} value={teacher.member_id}>{teacher.full_name}</option>)}</select></label>
        </div>
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-200">Instructions<textarea maxLength={2000} rows={3} value={form.instructions} onChange={(event) => set("instructions", event.target.value)} placeholder="Optional instructions for students" className={inputClass} /></label>
        {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-500/20 dark:bg-red-500/10 dark:text-red-300">{error}</p>}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 dark:border-white/5"><button type="button" disabled={saving} onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-white/10 dark:text-slate-300 dark:hover:bg-white/5">Cancel</button><button type="submit" disabled={saving} className="rounded-lg bg-[#8B6DF2] px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-400 disabled:cursor-wait disabled:opacity-60">{saving ? "Saving…" : entry ? "Save changes" : "Add to timetable"}</button></div>
      </form>
    </section>
  </div>;
}
