export default function DashboardLoading() {
  return (
    <div role="status" aria-label="Loading dashboard" className="min-h-full bg-background p-3 sm:p-6 md:p-8">
      <span className="sr-only">Loading dashboard content…</span>
      <div className="mb-6 flex flex-col justify-between gap-4 lg:flex-row lg:items-center" aria-hidden="true">
        <div className="space-y-3">
          <div className="h-5 w-32 animate-pulse rounded-full bg-muted" />
          <div className="h-8 w-60 max-w-[80vw] animate-pulse rounded-lg bg-muted" />
          <div className="h-4 w-52 max-w-[70vw] animate-pulse rounded-lg bg-muted" />
        </div>
        <div className="grid grid-cols-2 gap-2 sm:flex">
          {[0, 1, 2, 3].map((item) => <div key={item} className="h-10 w-full animate-pulse rounded-xl bg-muted sm:w-28" />)}
        </div>
      </div>
      <div className="mb-5 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-hidden="true">
        {[0, 1, 2, 3].map((item) => (
          <div key={item} className="min-h-[124px] rounded-2xl border border-line bg-surface p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <div className="h-4 w-28 animate-pulse rounded bg-muted" />
              <div className="h-10 w-10 animate-pulse rounded-xl bg-muted" />
            </div>
            <div className="mt-4 h-8 w-24 animate-pulse rounded bg-muted" />
            <div className="mt-3 h-3 w-36 animate-pulse rounded bg-muted" />
          </div>
        ))}
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2" aria-hidden="true">
        {[0, 1].map((item) => <div key={item} className="h-80 animate-pulse rounded-2xl border border-line bg-surface" />)}
      </div>
    </div>
  );
}
