"use client";



import { LabeledField as Field } from "@/components/finance/FinanceUi";
import { FileText } from "lucide-react";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/app/lib/api";

import { Modal, primaryButtonClass, secondaryButtonClass, inputClass } from "@/components/exams/ExamUi";

import type { EligibleWithdrawalStudent, WithdrawalFormValues } from "./types";

import { WITHDRAWAL_REASONS } from "./types";



type Classroom = { id: number; grade_name: string | null; section: string };

type EligiblePage = { items: EligibleWithdrawalStudent[]; total_pages: number };



export function WithdrawalFormDialog({

  sessionId,

  values,

  onChange,

  onClose,

  onContinue,

}: {

  sessionId: string;

  values: WithdrawalFormValues;

  onChange: (values: WithdrawalFormValues) => void;

  onClose: () => void;

  onContinue: () => void;

}) {

  const classes = useQuery({

    queryKey: ["withdrawal-classes", sessionId],

    queryFn: async ({ signal }) => (await api.get<Classroom[]>("/classes", {

      params: { session_id: sessionId }, signal, timeout: 15000,

    })).data,

    staleTime: 60000,

    retry: false,

  });

  const roster = useQuery({

    queryKey: ["withdrawal-eligible-students", sessionId, values.classroomId],

    enabled: Boolean(values.classroomId),

    retry: false,

    gcTime: 0,

    queryFn: async ({ signal }) => {

      const students: EligibleWithdrawalStudent[] = [];

      let page = 1;

      let totalPages: number;

      do {

        const response = await api.get<EligiblePage>("/students/withdrawals/eligible-students", {

          params: { session_id: sessionId, classroom_id: values.classroomId, page, limit: 100 },

          timeout: 15000, signal,

        });

        students.push(...response.data.items.filter(item => String(item.classroom_id) === values.classroomId));

        totalPages = response.data.total_pages;

        page += 1;

      } while (page <= totalPages);

      return students;

    },

  });

  const classStudents = [...(roster.data ?? [])].sort((left, right) => {
    const leftRoll = left.roll_number?.trim();
    const rightRoll = right.roll_number?.trim();

    if (!leftRoll && rightRoll) return 1;
    if (leftRoll && !rightRoll) return -1;

    const rollOrder = (leftRoll ?? "").localeCompare(rightRoll ?? "", undefined, {
      numeric: true,
      sensitivity: "base",
    });

    return rollOrder || left.student_name.localeCompare(right.student_name);
  });

  const selectedStudent = classStudents.find(

    (student) => String(student.student_id) === values.studentId,

  );

  const update = <K extends keyof WithdrawalFormValues>(

    key: K,

    value: WithdrawalFormValues[K],

  ) => onChange({ ...values, [key]: value });



  return (

    <Modal size="md" title="Record student withdrawal" onClose={onClose}>

      <p className="-mt-2 mb-5 text-sm text-slate-500 dark:text-slate-400">

        Choose a class to see its eligible students, then complete the exit details.

      </p>

      <form onSubmit={(event) => { event.preventDefault(); onContinue(); }}><div className="grid gap-4 sm:grid-cols-2">

        <Field label="Class and section" required>

          <select

            required

            value={values.classroomId}

            aria-label="Class and section"

            disabled={!classes.data?.length}

            onChange={(event) =>

              onChange({

                ...values,

                classroomId: event.target.value,

                studentId: "",

                enrollmentId: "",

              })

            }

            className={inputClass}

          >

            <option value="">{classes.isPending ? "Loading classes…" : classes.isError ? "Could not load classes" : classes.data.length ? "Select a class" : "No classes in this session"}</option>

            {classes.data?.map((classroom) => (

              <option key={classroom.id} value={classroom.id}>

                {[classroom.grade_name, classroom.section].filter(Boolean).join(" · ")}

              </option>

            ))}

          </select>

          {classes.isError && <button type="button" className={secondaryButtonClass} onClick={() => void classes.refetch()}>Retry classes</button>}

        </Field>

        <Field label="Student" required>

          <select

            required

            aria-label="Student"

            disabled={!values.classroomId || !classStudents.length}

            value={values.studentId}

            onChange={(event) => {

              const student = classStudents.find(

                (item) => String(item.student_id) === event.target.value,

              );

              onChange({

                ...values,

                studentId: event.target.value,

                enrollmentId: String(student?.enrollment_id ?? ""),

              });

            }}

            className={inputClass}

          >

            <option value="">

              {!values.classroomId ? "Select a class first" : roster.isPending ? "Loading eligible students…" :

                roster.isError ? "Could not load students" : classStudents.length ? "Select a student" : "No eligible students in this class"}

            </option>

            {classStudents.map((student) => (

              <option key={student.enrollment_id} value={student.student_id}>

                {student.student_name} · Roll no. {student.roll_number || "—"} · {student.admission_no}

              </option>

            ))}

          </select>

          {roster.isError && <button type="button" className={secondaryButtonClass} onClick={() => void roster.refetch()}>Retry students</button>}

        </Field>

        <Field label="Withdrawal date" required>

          <input

            type="date" required

            value={values.withdrawalDate}

            onChange={(event) => update("withdrawalDate", event.target.value)}

            className={inputClass}

          />

        </Field>

        <Field label="Last attendance date" required>

          <input

            type="date" required

            max={values.withdrawalDate}

            value={values.lastAttendanceDate}

            onChange={(event) => update("lastAttendanceDate", event.target.value)}

            className={inputClass}

          />

        </Field>

        <Field label="Withdrawal reason" required>

          <select

            required

            value={values.reason}

            onChange={(event) => update("reason", event.target.value)}

            className={inputClass}

          >

            <option value="">Select a reason</option>

            {WITHDRAWAL_REASONS.map((reason) => (

              <option key={reason}>{reason}</option>

            ))}

          </select>

        </Field>

        {values.reason.toLowerCase().includes("transfer") && (

          <Field label="Destination school">

            <input

              value={values.destination}

              onChange={(event) => update("destination", event.target.value)}

              placeholder="School name"

              className={inputClass}

            />

          </Field>

        )}

        <div className="sm:col-span-2">

          <Field label="Remarks">

            <textarea

              rows={3}

              value={values.remarks}

              onChange={(event) => update("remarks", event.target.value)}

              placeholder="Add relevant notes for this student record"

              className={inputClass}

            />

          </Field>

        </div>

        <div className="sm:col-span-2 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-white/10 dark:bg-white/[0.03]">

          <div className="flex items-center gap-2 text-sm font-semibold text-slate-800 dark:text-slate-100">

            <FileText size={16} className="text-violet-500" /> Fee balance

          </div>

          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">

            {selectedStudent

              ? selectedStudent.outstanding_balance > 0

                ? `Outstanding balance: ${selectedStudent.outstanding_balance.toLocaleString()}`

                : "No outstanding balance reported."

              : "Select a student to review the available balance."}

          </p>

        </div>

      </div>

      <div className="mt-6 flex flex-col-reverse justify-end gap-2 border-t border-slate-100 pt-4 dark:border-white/10 sm:flex-row">

        <button type="button" onClick={onClose} className={secondaryButtonClass}>

          Cancel

        </button>

        <button type="submit" className={primaryButtonClass}>

          Review withdrawal

        </button>

      </div></form>

    </Modal>

  );

}


