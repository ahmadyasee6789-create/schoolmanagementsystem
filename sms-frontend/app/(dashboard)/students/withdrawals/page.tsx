"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowLeftRight, ChevronDown } from "lucide-react";
import toast from "react-hot-toast";
import { api } from "@/app/lib/api";
import { studentApiError } from "@/app/lib/studentApi";
import { inputClass } from "@/components/exams/ExamUi";
import { WithdrawalConfirmDialog } from "@/components/students/withdrawals/WithdrawalConfirmDialog";
import { WithdrawalDetailsDialog } from "@/components/students/withdrawals/WithdrawalDetailsDialog";
import { WithdrawalFormDialog } from "@/components/students/withdrawals/WithdrawalFormDialog";
import { WithdrawalRegister } from "@/components/students/withdrawals/WithdrawalRegister";
import { WithdrawalSummary } from "@/components/students/withdrawals/WithdrawalSummary";
import type {
  WithdrawalFormValues,
  WithdrawalRecord,
  WithdrawalSession,
} from "@/components/students/withdrawals/types";

type RegisterResponse = {
  items: WithdrawalRecord[];
  total_pages: number;
  summary: {
    total_withdrawn: number;
    current_session: number;
    pending: number;
    transfers: number;
  };
};
const emptyForm: WithdrawalFormValues = {
  classroomId: "",
  studentId: "",
  enrollmentId: "",
  withdrawalDate: new Date().toISOString().slice(0, 10),
  lastAttendanceDate: "",
  reason: "",
  destination: "",
  remarks: "",
};

export default function StudentWithdrawalsPage() {
  const registerRequest = useRef(0);
  const detailRequest = useRef(0);
  const submitLock = useRef(false);
  const [busy, setBusy] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [classes, setClasses] = useState<{ id: number; name: string }[]>([]);
  const [sessions, setSessions] = useState<WithdrawalSession[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [records, setRecords] = useState<WithdrawalRecord[]>([]);
  const [summary, setSummary] = useState({
    total_withdrawn: 0,
    current_session: 0,
    pending: 0,
    transfers: 0,
  });
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const [detail, setDetail] = useState<WithdrawalRecord | null>(null);
  const [confirm, setConfirm] = useState<"withdraw" | "reverse" | null>(null);
  const [reversalReason, setReversalReason] = useState("");
  const [search, setSearch] = useState("");
  const [classroomId, setClassroomId] = useState("all");
  const [reason, setReason] = useState("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  useEffect(() => {
    let active = true;
    api
      .get("/sessions")
      .then((response) => {
        if (!active) return;
        const data: WithdrawalSession[] = Array.isArray(response.data)
          ? response.data
          : [];
        setSessions(data);
        setSessionId(
          String(
            data.find((session) => session.is_active)?.id ?? data[0]?.id ?? "",
          ),
        );
      })
      .catch(() => toast.error("Could not load academic sessions"));
    return () => {
      active = false;
    };
  }, []);

  const loadWithdrawals = useCallback(async () => {
    if (!sessionId) {
      setLoading(false);
      return;
    }
    const request = ++registerRequest.current;
    setLoading(true);
    setError(false);
    try {
      const response = await api.get<RegisterResponse>(
        "/students/withdrawals",
        {
          params: {
            session_id: sessionId,
            page,
            limit: 20,
            search: search || undefined,
            classroom_id: classroomId === "all" ? undefined : classroomId,
            reason: reason === "all" ? undefined : reason,
            date_from: dateFrom || undefined,
            date_to: dateTo || undefined,
          },
        },
      );
      if (request !== registerRequest.current) return;
      setRecords(response.data.items);
      setSummary(response.data.summary);
      setTotalPages(response.data.total_pages);
    } catch {
      if (request !== registerRequest.current) return;
      setError(true);
      setRecords([]);
      toast.error("Failed to load withdrawal records");
    } finally {
      if (request === registerRequest.current) setLoading(false);
    }
  }, [sessionId, page, search, classroomId, reason, dateFrom, dateTo]);

  useEffect(() => {
    void loadWithdrawals();
  }, [loadWithdrawals]);

  useEffect(() => {
    if (!sessionId) return;
    const controller = new AbortController();
    api
      .get("/classes", {
        params: { session_id: sessionId },
        signal: controller.signal,
        timeout: 15000,
      })
      .then(({ data }) =>
        setClasses(
          data.map(
            (item: { id: number; grade_name: string; section: string }) => ({
              id: item.id,
              name: [item.grade_name, item.section].filter(Boolean).join(" · "),
            }),
          ),
        ),
      )
      .catch(() => {
        if (!controller.signal.aborted)
          toast.error("Could not load class filters");
      });
    return () => controller.abort();
  }, [sessionId]);

  const openForm = () => {
    setForm({ ...emptyForm });
    setFormOpen(true);
  };

  const openDetails = async (record: WithdrawalRecord) => {
    const request = ++detailRequest.current;
    setDetail(record);
    try {
      const response = await api.get(`/students/withdrawals/${record.id}`);
      if (request === detailRequest.current) setDetail(response.data);
    } catch {
      toast.error("Could not load withdrawal details");
    }
  };

  const saveClearance = async (
    field: "fee_cleared" | "library_cleared" | "documents_cleared",
    value: boolean,
  ) => {
    if (!detail || clearing) return;
    setClearing(true);
    const clearance = {
      fee_cleared: detail.clearance.fee_cleared,
      library_cleared: detail.clearance.library_cleared,
      documents_cleared: detail.clearance.documents_cleared,
      administrative_remarks: detail.clearance.administrative_remarks,
      [field]: value,
    };
    setDetail({ ...detail, clearance });
    try {
      const response = await api.patch(
        `/students/withdrawals/${detail.id}/clearance`,
        clearance,
      );
      setDetail((current) =>
        current?.id === detail.id
          ? { ...current, clearance: response.data }
          : current,
      );
    } catch (error) {
      toast.error(studentApiError(error, "Could not update clearance").message);
      void openDetails(detail);
    } finally {
      setClearing(false);
    }
  };

  const confirmAction = async () => {
    if (submitLock.current) return;
    submitLock.current = true;
    setBusy(true);
    try {
      await performAction();
    } finally {
      submitLock.current = false;
      setBusy(false);
    }
  };

  const performAction = async () => {
    if (confirm === "withdraw") {
      if (
        !form.studentId ||
        !form.enrollmentId ||
        !form.withdrawalDate ||
        !form.lastAttendanceDate ||
        !form.reason
      ) {
        toast.error("Complete the required fields before continuing");
        return;
      }
      if (form.lastAttendanceDate > form.withdrawalDate) {
        toast.error("Last attendance must be on or before the withdrawal date");
        return;
      }
      try {
        await api.post(`/students/${form.studentId}/withdrawal`, {
          enrollment_id: Number(form.enrollmentId),
          withdrawal_date: form.withdrawalDate,
          last_attendance_date: form.lastAttendanceDate,
          reason: form.reason,
          destination_school: form.destination || null,
          remarks: form.remarks || null,
        });
        toast.success("Withdrawal recorded");
        setConfirm(null);
        setFormOpen(false);
        void loadWithdrawals();
      } catch (error) {
        toast.error(
          studentApiError(error, "Could not record withdrawal").message,
        );
      }
      return;
    }

    if (confirm === "reverse" && detail) {
      if (reversalReason.trim().length < 3) {
        toast.error("Enter a reason for reversal");
        return;
      }
      try {
        await api.post(`/students/withdrawals/${detail.id}/reverse`, {
          reversal_reason: reversalReason,
        });
        toast.success("Withdrawal reversed");
        setConfirm(null);
        setDetail(null);
        void loadWithdrawals();
      } catch (error) {
        toast.error(
          studentApiError(error, "Could not reverse withdrawal").message,
        );
      }
    }
  };

  const clearFilters = () => {
    setSearch("");
    setClassroomId("all");
    setReason("all");
    setDateFrom("");
    setDateTo("");
    setPage(1);
  };

  return (
    <div className="min-h-full bg-white p-4 dark:bg-[#0D1117] sm:p-6 md:p-8">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="mb-1 flex items-center gap-2 text-xs font-medium text-slate-400">
            <span>Students</span>
            <span>/</span>
            <span className="text-slate-500 dark:text-slate-300">
              Withdrawals
            </span>
          </div>
          <h1 className="text-[1.45rem] font-bold text-slate-900 dark:text-slate-50">
            Student withdrawals
          </h1>
          <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">
            Review enrollment exits, balances and transfer records
          </p>
        </div>
        <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
          <label className="sr-only" htmlFor="withdrawal-session">
            Academic session
          </label>
          <span className="relative min-w-[170px] flex-1 sm:flex-none">
            <select
              id="withdrawal-session"
              value={sessionId}
              onChange={(event) => {
                setSessionId(event.target.value);
                setClassroomId("all");
                setPage(1);
              }}
              className={`${inputClass} appearance-none pr-9`}
            >
              <option value="">Select session</option>
              {sessions.map((session) => (
                <option key={session.id} value={session.id}>
                  {session.name}
                  {session.is_active ? " · Current" : ""}
                </option>
              ))}
            </select>
            <ChevronDown
              size={15}
              className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
          </span>
          <button
            type="button"
            disabled={!sessionId}
            onClick={openForm}
            className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-action px-4 py-2.5 text-sm font-semibold text-on-action hover:bg-action-hover sm:flex-none"
          >
            <ArrowLeftRight size={16} /> Record withdrawal
          </button>
        </div>
      </header>

      <WithdrawalSummary values={summary} />
      <WithdrawalRegister
        rows={records}
        loading={loading}
        error={error}
        search={search}
        classroomId={classroomId}
        reason={reason}
        dateFrom={dateFrom}
        dateTo={dateTo}
        page={page}
        totalPages={totalPages}
        classes={classes}
        onSearch={(value) => {
          setSearch(value);
          setPage(1);
        }}
        onClassroom={(value) => {
          setClassroomId(value);
          setPage(1);
        }}
        onReason={(value) => {
          setReason(value);
          setPage(1);
        }}
        onDateFrom={(value) => {
          setDateFrom(value);
          setPage(1);
        }}
        onDateTo={(value) => {
          setDateTo(value);
          setPage(1);
        }}
        onClear={clearFilters}
        onPage={setPage}
        onRetry={() => void loadWithdrawals()}
        onDetails={(record) => void openDetails(record)}
      />

      {formOpen && (
        <WithdrawalFormDialog
          sessionId={sessionId}
          values={form}
          onChange={setForm}
          onClose={() => setFormOpen(false)}
          onContinue={() => setConfirm("withdraw")}
        />
      )}
      <WithdrawalDetailsDialog
        busy={clearing}
        record={detail}
        onClose={() => {
          detailRequest.current++;
          setDetail(null);
        }}
        onClearance={(field, value) => void saveClearance(field, value)}
        onReverse={() => {
          setReversalReason("");
          setConfirm("reverse");
        }}
      />
      <WithdrawalConfirmDialog
        busy={busy}
        mode={confirm}
        reason={reversalReason}
        onReasonChange={setReversalReason}
        onClose={() => setConfirm(null)}
        onConfirm={() => void confirmAction()}
      />
    </div>
  );
}
