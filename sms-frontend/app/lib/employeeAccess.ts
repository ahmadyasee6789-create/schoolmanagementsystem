export const employeeCookie = "schoolix-employee-access";

export async function employeeAccess(token: string) {
  // Server-side route handlers need the Compose service hostname. NEXT_PUBLIC_API_URL
  // may be localhost for browser requests, which points back to the frontend container.
  const origin = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "https://schoolmanagementsystem-production-b1f0.up.railway.app";
  try {
    const response = await fetch(origin.replace(/\/$/, "") + "/employees/access", {
      headers: { Authorization: "Bearer " + token },
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(8000),
    });
    return { allowed: response.status === 204, status: response.status };
  } catch {
    return { allowed: false, status: 502 };
  }
}
