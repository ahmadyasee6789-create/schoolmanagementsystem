import { CircleAlert } from "lucide-react";

interface DashboardErrorProps {
  error: string;
  role?: string;
  onGoToSessions: () => void;
  onRetry: () => void;
}

export default function DashboardError({ error, role, onGoToSessions, onRetry }: DashboardErrorProps) {
  return (
    <div className="flex min-h-[60vh] items-center justify-center bg-background p-6">
      <div className="w-full max-w-lg rounded-2xl border border-line bg-surface p-6 text-center shadow-sm sm:p-8">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-danger-soft text-danger">
          <CircleAlert size={23} aria-hidden="true" />
        </div>

        <h2 className="mb-2 text-xl font-bold tracking-tight text-foreground">
          Unable to Load Dashboard
        </h2>

        <p className="mb-6 text-sm leading-6 text-secondary">{error}</p>

        {role === "admin" ? (
          <button
            type="button"
            onClick={onGoToSessions}
            className="min-h-10 rounded-xl bg-brand-action px-4 text-sm font-semibold text-brand-on-action transition-colors hover:bg-brand-action-hover"
          >
            Go to Academic Sessions
          </button>
        ) : (
          <button
            type="button"
            onClick={onRetry}
            className="min-h-10 rounded-xl border border-line bg-surface px-4 text-sm font-semibold text-foreground transition-colors hover:bg-hover"
          >
            Try Again
          </button>
        )}
      </div>
    </div>
  );
}

