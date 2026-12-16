export const employeeRoles = ["admin", "manager", "accountant", "teacher", "staff"] as const;
export const employeeStatuses = ["active", "inactive"] as const;

export type EmployeeRow = {
  id: number;
  full_name: string;
  email: string | null;
  phone: string | null;
  role: string;
  status: string | null;
  joining_date: string | null;
  login_enabled: boolean;
};

export type EmployeeDetail = EmployeeRow & {
  government_id: string | null;
  address: string | null;
  profile_photo: string | null;
  last_login: string | null;
  created_at: string;
  updated_at: string;
  has_login: boolean;
};

export type SavedEmployee = { employee: EmployeeDetail; temporary_password: string | null };
export const employeeHref = "/finance/employees";

export function employeeError(error: unknown) {
  const detail = (error as {response?: {data?: {detail?: unknown}}}).response?.data?.detail;
  return typeof detail === "string" ? detail : "Check the entered details and try again.";
}
