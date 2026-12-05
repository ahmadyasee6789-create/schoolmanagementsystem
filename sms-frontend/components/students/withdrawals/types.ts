export type WithdrawalSession = { id: number; name: string; is_active?: boolean };

export type EligibleWithdrawalStudent = {
  student_id: number;
  student_name: string;
  admission_no: string;
  roll_number: string | null;
  enrollment_id: number;
  session_id: number;
  session_name: string;
  classroom_id: number;
  class_name: string;
  outstanding_balance: number;
};

export type WithdrawalClearance = {
  fee_cleared: boolean;
  library_cleared: boolean;
  documents_cleared: boolean;
  administrative_remarks?: string | null;
};

export type WithdrawalAudit = { id: number; action: string; created_at: string; details?: string | null };

export type WithdrawalRecord = {
  id: number;
  student_id: number;
  student_name: string;
  admission_no: string;
  enrollment_id: number;
  session_id: number;
  session_name: string;
  classroom_id: number | null;
  class_name: string | null;
  withdrawal_date: string;
  last_attendance_date: string | null;
  reason: string;
  destination_school: string | null;
  remarks: string | null;
  status: "withdrawn" | "reversed";
  outstanding_balance: number;
  approved_by: number;
  approved_at: string;
  reversed_by: number | null;
  reversed_at: string | null;
  reversal_reason: string | null;
  clearance: WithdrawalClearance;
  audit?: WithdrawalAudit[];
};

export type WithdrawalFormValues = {
  classroomId: string;
  studentId: string;
  enrollmentId: string;
  withdrawalDate: string;
  lastAttendanceDate: string;
  reason: string;
  destination: string;
  remarks: string;
};

export const WITHDRAWAL_REASONS = [
  "Transfer to another school",
  "Relocation",
  "Family circumstances",
  "Financial reasons",
  "Other",
];
