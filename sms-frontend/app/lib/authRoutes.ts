type Account = { is_superadmin?: boolean; org_role?: string; must_change_password?: boolean } | null;

export function authenticatedHome(user: Account) {
  if (user?.must_change_password) return "/change-password";
  if (user?.org_role === "accountant") return "/finance/fee-management";
  if (user?.org_role === "teacher") return "/students/attendances";
  return user?.is_superadmin ? "/superadmin" : "/dashboard";
}

export function loginDestination(destination: unknown, user: Account) {
  if (user?.is_superadmin) return authenticatedHome(user);
  // Older API versions return '/' for the school dashboard.
  if (typeof destination !== "string" || destination === "/" || destination === "/signin"
      || !destination.startsWith("/") || destination.startsWith("//") || /[\\\r\n]/.test(destination)) {
    return authenticatedHome(user);
  }
  return destination;
}
