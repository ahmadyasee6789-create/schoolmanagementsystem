import { cookies } from "next/headers";
import EmployeeAccessRequired from "@/components/employees/EmployeeAccessRequired";
import { employeeAccess, employeeCookie } from "@/app/lib/employeeAccess";

export default async function EmployeeLayout({ children }: { children: React.ReactNode }) {
  const token = (await cookies()).get(employeeCookie)?.value;
  if (!token || !(await employeeAccess(token)).allowed) return <EmployeeAccessRequired />;
  return children;
}
