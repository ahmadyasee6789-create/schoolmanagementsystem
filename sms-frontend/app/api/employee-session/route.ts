import { NextRequest, NextResponse } from "next/server";
import { employeeCookie, employeeAccess } from "@/app/lib/employeeAccess";

const employeePath = "/finance/employees";

export async function POST(request: NextRequest) {
  const token = request.headers.get("authorization")?.match(/^Bearer ([A-Za-z0-9_.-]+)$/)?.[1];
  if (!token || token.length > 3800 || !(await employeeAccess(token))) {
    return new NextResponse(null, { status: 403 });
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
