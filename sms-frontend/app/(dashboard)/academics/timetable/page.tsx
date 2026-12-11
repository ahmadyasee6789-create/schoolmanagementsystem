"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { isAxiosError } from "axios";
import toast from "react-hot-toast";
import { api } from "@/app/lib/api";
import { useAuthStore } from "@/app/store/authStore";
import { inputClass, PageHeader } from "@/components/exams/ExamUi";
import { escapeHtml, printReport } from "@/components/reports/reportExport";

type Period = { id?: number; name: string; start_time: string; end_time: string; is_break: boolean };
type Load = { subject_id: number; teacher_id: number | null; periods_per_week: number };
type Lesson = { day_of_week: number; period_id: number; subject_id: number; teacher_id: number };
type Entry = Lesson & { classroom_id: number; subject: string; teacher: string; generated: boolean };
type Named = { id: number; name: string };
type Data = {
  working_days: number[]; periods: Period[]; teachers: Named[]; years: Named[];
  classrooms: (Named & { year: number })[]; entries: Entry[];
  assignments: (Load & { classroom_id: number; subject: string })[];
};
const weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const panel = "rounded-xl border border-slate-200 p-4 dark:border-white/10";
const button = "rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold disabled:opacity-50 dark:border-white/20";
const primary = button + " bg-violet-700 text-white";

export default function TimetablePage() {
  const { user, loading } = useAuthStore();
  const query = useQuery({
    queryKey: ["class-timetable", user?.org_id, user?.id],
    enabled: Boolean(user) && !loading,
    queryFn: async () => (await api.get<Data>("/timetables")).data,
  });
  return <main className="space-y-4 p-4 sm:p-8">
    <PageHeader title="Class Timetable" subtitle="Plan recurring lessons and view weekly schedules." />
    {query.data ? <Workspace data={query.data} admin={user?.org_role === "admin"} reload={async () => { await query.refetch(); }} />
      : query.isError ? <button className={button} onClick={() => void query.refetch()}>Retry loading timetable</button>
      : <p role="status">Loading timetable...</p>}
  </main>;
}

function Workspace({ data, admin, reload }: { data: Data; admin: boolean; reload: () => Promise<void> }) {
  const [year, setYear] = useState(0);
  const [room, setRoom] = useState(0);
  const [teacher, setTeacher] = useState(0);
  const [settings, setSettings] = useState<{ working_days: number[]; periods: Period[] }>();
  const [loads, setLoads] = useState<Load[]>();
  const [draft, setDraft] = useState<Lesson[]>();
  const [generated, setGenerated] = useState(false);
  const [consecutive, setConsecutive] = useState(false);
  const [drag, setDrag] = useState<Lesson>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const rooms = data.classrooms.filter(item => !year || item.year === year);
  const assignments = data.assignments.filter(item => item.classroom_id === room);
  const activeLoads = loads ?? assignments;
  const stored = data.entries.filter(entry => (!room || entry.classroom_id === room)
    && (!teacher || entry.teacher_id === teacher) && rooms.some(item => item.id === entry.classroom_id));
  const rows = draft ?? stored;
  const roomName = (id: number) => data.classrooms.find(item => item.id === id)?.name ?? "";
  const subjectName = (entry: Lesson) => "subject" in entry ? String(entry.subject)
    : assignments.find(item => item.subject_id === entry.subject_id)?.subject ?? "";
  const teacherName = (entry: Lesson) => "teacher" in entry ? String(entry.teacher ?? "")
    : data.teachers.find(item => item.id === entry.teacher_id)?.name ?? "";
  const slot = (entry: Lesson, day: number, period: number) => entry.day_of_week === day && entry.period_id === period;

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try { await action(); }
    catch (cause) {
      const detail = isAxiosError(cause) ? cause.response?.data?.detail : null;
      setError(typeof detail === "string" ? detail : "Check the timetable fields and try again.");
    } finally { setBusy(false); }
  }

  function selectRoom(id: number) {
    setRoom(id); setDraft(undefined); setLoads(undefined); setGenerated(false);
  }

  function setLesson(day: number, period: number, subject: number) {
    const load = activeLoads.find(item => item.subject_id === subject);
    const updated = rows.filter(entry => !slot(entry, day, period));
    if (load?.teacher_id) updated.push({ day_of_week: day, period_id: period, subject_id: subject, teacher_id: load.teacher_id });
    setDraft(updated);
  }

  function moveLesson(day: number, period: number) {
    if (!drag || !draft) return;
    setDraft(draft.map(entry => entry === drag ? { ...entry, day_of_week: day, period_id: period }
      : slot(entry, day, period) ? { ...entry, day_of_week: drag.day_of_week, period_id: drag.period_id } : entry));
    setDrag(undefined);
  }

  function print() {
    const ordered = [...rows].sort((a, b) => a.day_of_week - b.day_of_week ||
      data.periods.findIndex(p => p.id === a.period_id) - data.periods.findIndex(p => p.id === b.period_id));
    const body = ordered.map(entry => {
      const period = data.periods.find(item => item.id === entry.period_id);
      const values = [weekdays[entry.day_of_week], period?.name, period && period.start_time.slice(0, 5) + " - " + period.end_time.slice(0, 5),
        "classroom_id" in entry ? roomName(Number(entry.classroom_id)) : roomName(room), subjectName(entry), teacherName(entry)];
      return "<tr>" + values.map(value => "<td>" + escapeHtml(value) + "</td>").join("") + "</tr>";
    }).join("");
    void printReport("Weekly Timetable", "<style>body{font-family:Arial}table{width:100%;border-collapse:collapse}td,th{border:1px solid #ccc;padding:8px}</style>",
      "<h1>Weekly Timetable</h1><table><thead><tr><th>Day</th><th>Period</th><th>Time</th><th>Class</th><th>Subject</th><th>Teacher</th></tr></thead><tbody>" + body + "</tbody></table>");
  }

  const roomCount = new Set(data.entries.map(entry => entry.classroom_id)).size;
  const generatedCount = new Set(data.entries.filter(entry => entry.generated).map(entry => entry.classroom_id)).size;
  const openSlots = room ? data.working_days.length * data.periods.filter(period => !period.is_break).length - rows.length : null;
  const conflicts = draft?.filter(entry => data.entries.some(saved => saved.classroom_id !== room &&
    data.classrooms.find(item => item.id === saved.classroom_id)?.year === data.classrooms.find(item => item.id === room)?.year &&
    saved.teacher_id === entry.teacher_id && slot(saved, entry.day_of_week, entry.period_id))).length ?? 0;
  return <div className="space-y-4">
    <fieldset disabled={busy} className="space-y-4">
      {admin && <div className="grid gap-2 sm:grid-cols-5">
        {[["Classes", data.classrooms.length], ["Timetables", roomCount], ["Free slots in class", openSlots ?? "-"],
          ["Teacher conflicts in draft", conflicts], ["Generated timetables", generatedCount]].map(([label, value]) =>
          <div key={label} className={panel}><p className="text-sm">{label}</p><strong className="text-xl">{value}</strong></div>)}
      </div>}
      {admin && <button className={button} onClick={() => setSettings(settings ? undefined :
        { working_days: data.working_days, periods: data.periods })}>{settings ? "Close settings" : "Period and working day settings"}</button>}
      {settings && <section className={panel + " space-y-3"}>
        <fieldset><legend>Working days</legend>{weekdays.map((name, day) => <label key={name} className="mr-3 inline-flex gap-1">
          <input type="checkbox" checked={settings.working_days.includes(day)} onChange={event => setSettings({ ...settings,
            working_days: event.target.checked ? [...settings.working_days, day] : settings.working_days.filter(value => value !== day) })} />{name}
        </label>)}</fieldset>
        {settings.periods.map((period, index) => {
          function update(patch: Partial<Period>) {
            if (settings) setSettings({ ...settings, periods: settings.periods.map((item, i) => i === index ? { ...item, ...patch } : item) });
          }
          return <div key={index} className="grid items-end gap-2 sm:grid-cols-5">
            <label>Name<input className={inputClass} value={period.name} onChange={event => update({ name: event.target.value })} /></label>
            <label>Starts<input className={inputClass} type="time" value={period.start_time.slice(0, 5)} onChange={event => update({ start_time: event.target.value })} /></label>
            <label>Ends<input className={inputClass} type="time" value={period.end_time.slice(0, 5)} onChange={event => update({ end_time: event.target.value })} /></label>
            <label><input type="checkbox" checked={period.is_break} onChange={event => update({ is_break: event.target.checked })} /> Break</label>
            <div className="flex gap-2"><button className={button} disabled={index === 0} onClick={() => {
              const periods = [...settings.periods];
              [periods[index - 1], periods[index]] = [periods[index], periods[index - 1]];
              setSettings({ ...settings, periods });
            }}>Move up</button><button className={button} onClick={() => setSettings({ ...settings,
              periods: settings.periods.filter((_, i) => i !== index) })}>Remove</button></div>
          </div>;
        })}
        <div className="flex gap-2">
          <button className={button} onClick={() => setSettings({ ...settings, periods: [...settings.periods,
            { name: "", start_time: "08:00", end_time: "08:40", is_break: false }] })}>Add period</button>
          <button className={primary} onClick={() => void run(async () => {
            await api.put("/timetables/settings", settings); setSettings(undefined); setDraft(undefined); await reload();
            toast.success("Settings saved");
          })}>Save settings</button>
        </div>
      </section>}
      <div className="grid gap-3 sm:grid-cols-3">
        <label>Academic year<select className={inputClass} value={year} onChange={event => {
          setYear(Number(event.target.value)); selectRoom(0);
        }}><option value={0}>All years</option>{data.years.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
        <label>Class and section<select className={inputClass} value={room} onChange={event => {
          selectRoom(Number(event.target.value)); setTeacher(0);
        }}><option value={0}>All classes</option>{rooms.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
        {admin && <label>Teacher view<select className={inputClass} value={teacher} onChange={event => {
          setTeacher(Number(event.target.value)); selectRoom(0);
        }}><option value={0}>All teachers</option>{data.teachers.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>}
      </div>

      {admin && room > 0 && <section className={panel + " space-y-3"}>
        <h2 className="font-semibold">Weekly subject loads</h2>
        {!assignments.length && <p>Assign subjects to this classroom in Academics first.</p>}
        {activeLoads.map(load => {
          function update(patch: Partial<Load>) {
            const next = activeLoads.map(item => item.subject_id === load.subject_id ? { ...item, ...patch } : item);
            setLoads(next);
            if (draft && patch.teacher_id) setDraft(draft.map(entry => entry.subject_id === load.subject_id
              ? { ...entry, teacher_id: patch.teacher_id! } : entry));
          }
          return <div key={load.subject_id} className="grid gap-2 sm:grid-cols-3">
            <span>{assignments.find(item => item.subject_id === load.subject_id)?.subject}</span>
            <input aria-label="Periods per week" type="number" min={1} max={168} className={inputClass}
              value={load.periods_per_week} onChange={event => update({ periods_per_week: Number(event.target.value) })} />
            <select aria-label="Teacher" className={inputClass} value={load.teacher_id ?? ""} onChange={event => update({ teacher_id: Number(event.target.value) || null })}>
              <option value="">Select teacher</option>{data.teachers.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </div>;
        })}
        <label className="block"><input type="checkbox" checked={consecutive} onChange={event => setConsecutive(event.target.checked)} /> Allow consecutive lessons in the same subject</label>
        <div className="flex flex-wrap gap-2">
          <button className={primary} disabled={!activeLoads.length || !data.periods.length} onClick={() => void run(async () => {
            const { data: result } = await api.post<{ entries: Lesson[] }>("/timetables/generate",
              { classroom_id: room, loads: activeLoads, allow_consecutive: consecutive });
            setDraft(result.entries); setGenerated(true);
          })}>Generate preview</button>
          <button className={button} disabled={!activeLoads.length || !data.periods.length} onClick={() => {
            setDraft(stored.map(entry => ({ ...entry, teacher_id: activeLoads.find(load => load.subject_id === entry.subject_id)?.teacher_id ?? entry.teacher_id })));
            setGenerated(false);
          }}>Edit manually</button>
          {draft && <button className={primary} disabled={conflicts > 0} onClick={() => void run(async () => {
            await api.put("/timetables", { classroom_id: room, loads: activeLoads, entries: draft, allow_consecutive: consecutive, generated });
            setDraft(undefined); await reload(); toast.success("Timetable saved");
          })}>Save timetable</button>}
          {stored.length > 0 && <button className={button} onClick={() => {
            if (window.confirm("Clear the saved timetable for this classroom?")) void run(async () => {
              await api.delete("/timetables/" + room); setDraft(undefined); await reload();
            });
          }}>Clear timetable</button>}
        </div>
      </section>}
      {error && <p role="alert" className="rounded-lg bg-red-100 p-3 text-red-900">{error}</p>}
      {draft && <p className="text-sm">Unsaved preview. Drag a lesson to another slot or choose its subject in the table.</p>}
      <button className={button} disabled={!rows.length} onClick={print}>Print / Save as PDF</button>
      {!data.periods.length ? <p>No periods have been configured.</p> : <div className="overflow-x-auto">
        <table className="w-full min-w-[680px] text-left text-sm">
          <thead><tr><th className="p-2">Period</th>{data.working_days.map(day => <th className="p-2" key={day}>{weekdays[day]}</th>)}</tr></thead>
          <tbody>{data.periods.map(period => <tr className="border-t border-slate-200 dark:border-white/10" key={period.id}>
            <th className="p-2">{period.name}<small className="block">{period.start_time.slice(0, 5)} - {period.end_time.slice(0, 5)}</small></th>
            {data.working_days.map(day => {
              const lessons = rows.filter(entry => slot(entry, day, period.id!));
              return <td key={day} className="p-2 align-top" onDragOver={event => {
                if (draft && !period.is_break && !busy) event.preventDefault();
              }} onDrop={event => {
                if (draft && !period.is_break && !busy) { event.preventDefault(); moveLesson(day, period.id!); }
              }}>
                {period.is_break ? "Break" : draft ? <>
                  {lessons[0] && <span draggable={!busy} onDragStart={event => {
                    event.dataTransfer.setData("text/plain", "lesson"); setDrag(lessons[0]);
                  }} onDragEnd={() => setDrag(undefined)} className="block cursor-grab pb-1">{subjectName(lessons[0])}</span>}
                  <select aria-label={weekdays[day] + " " + period.name} className={inputClass} value={lessons[0]?.subject_id ?? 0}
                    onChange={event => setLesson(day, period.id!, Number(event.target.value))}>
                    <option value={0}>Free</option>{assignments.map(item => <option key={item.subject_id} value={item.subject_id}>{item.subject}</option>)}
                  </select>
                </> : lessons.length ? lessons.map(entry => <div className="mb-2" key={"classroom_id" in entry ? Number(entry.classroom_id) : entry.subject_id}>
                  <strong>{subjectName(entry)}</strong><small className="block">{teacherName(entry)}</small>
                  {"classroom_id" in entry && !room && <small className="block">{roomName(Number(entry.classroom_id))}</small>}
                </div>) : "-"}
              </td>;
            })}
          </tr>)}</tbody>
        </table>
      </div>}
    </fieldset>
  </div>;
}
