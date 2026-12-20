import { redirect } from "next/navigation";
export default async function SignupPage({ searchParams }: { searchParams: Promise<{ invite?: string }> }) {
  const { invite } = await searchParams;
  redirect(invite ? `/organization/invitations/accept?token=${encodeURIComponent(invite)}` : "/request-demo");
}
