export const employeeCookie = "schoolix-employee-access";

export async function employeeAccess(token: string) {
  const origin = process.env.NEXT_PUBLIC_API_URL || "https://schoolmanagementsystem-production-b1f0.up.railway.app";
  try {
    const response = await fetch(origin.replace(/\/$/, "") + "/employees/access", {
      headers: { Authorization: "Bearer " + token },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(8000),
    });
    return response.status === 204;
  } catch {
    return false;
  }
}
