import { useQuery } from "@tanstack/react-query";
import { fetchHealth } from "../api/health";

export function OverviewPage() {
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ["health"],
    queryFn: fetchHealth,
    retry: false,
  });

  return (
    <section className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">
            System Overview
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Phase 0 scaffold — API, database, worker, and safety defaults.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
        >
          {isFetching ? "Checking..." : "Refresh"}
        </button>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-medium uppercase tracking-wider text-slate-400">
            Backend Health
          </h2>
          {isLoading && (
            <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
              Checking...
            </span>
          )}
          {data && (
            <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-medium text-emerald-400">
              API: {data.status}
            </span>
          )}
          {isError && (
            <span className="rounded-full bg-rose-500/15 px-2.5 py-0.5 text-xs font-medium text-rose-400">
              Unavailable
            </span>
          )}
        </div>

        {isError && (
          <p className="mt-4 text-sm text-rose-300">
            {(error as Error).message || "Unable to reach /health"}
          </p>
        )}

        {data && (
          <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
              <dt className="text-xs text-slate-400">Service Status</dt>
              <dd className="mt-1 text-lg font-semibold text-emerald-400">
                {data.status}
              </dd>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
              <dt className="text-xs text-slate-400">Database</dt>
              <dd className="mt-1 text-lg font-semibold text-slate-100">
                {data.database}
              </dd>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
              <dt className="text-xs text-slate-400">Dry Run</dt>
              <dd className="mt-1 text-lg font-semibold text-amber-300">
                {data.dry_run ? "enabled" : "disabled"}
              </dd>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-4">
              <dt className="text-xs text-slate-400">Kill Switch</dt>
              <dd className="mt-1 text-lg font-semibold text-slate-100">
                {data.kill_switch ? "ACTIVE" : "off"}
              </dd>
            </div>
          </dl>
        )}
      </div>
    </section>
  );
}
