import { NextRequest, NextResponse } from "next/server";
import { employeeCookie, employeeAccess } from "@/app/lib/employeeAccess";

const employeePath = "/finance/employees";

export async function POST(request: NextRequest) {
  const token = request.headers.get("authorization")?.match(/^Bearer ([A-Za-z0-9_.-]+)$/)?.[1];
  if (!token || token.length > 3800) {
    return NextResponse.json({ error: "A valid sign-in session is required." }, { status: 401 });
  }
  const access = await employeeAccess(token);
  if (!access.allowed) {
    return NextResponse.json(
      { error: access.status === 502 ? "Could not reach the school service. Try again shortly." : "The school service did not authorize employee management." },
      { status: access.status === 502 ? 502 : access.status === 401 ? 401 : 403 },
    );
  }
  const response = new NextResponse(null, { status: 204 });
  response.cookies.set(employeeCookie, token, {
    httpOnly: true, secure: request.nextUrl.protocol === "https:", sameSite: "lax",
    path: employeePath, maxAge: 900,
  });
  return response;
}

export function DELETE() {
  const response = new NextResponse(null, { status: 204 });
  response.cookies.set(employeeCookie, "", { path: employeePath, maxAge: 0, httpOnly: true });
  return response;
}
