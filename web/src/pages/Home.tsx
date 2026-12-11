import { useCallback, useEffect, useState } from "react";

/**
 * Health check payload matching `HealthResponse` in `core/schemas.py`.
 * Replace with generated OpenAPI types (`src/api/schema.d.ts`) once domain routes are added.
 */
interface HealthPayload {
  status: string;
  service: string;
  version: string;
}

type HealthState =
  | { kind: "loading" }
  | { kind: "online"; data: HealthPayload }
  | { kind: "error"; message: string };

export function Home() {
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    setHealth({ kind: "loading" });
    try {
      const response = await fetch("/api/v1/health", { signal });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} ${response.statusText}`);
      }
      const data = (await response.json()) as HealthPayload;
      setHealth({ kind: "online", data });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      const message =
        err instanceof Error ? err.message : "Unable to reach backend API";
      setHealth({ kind: "error", message });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);
    return () => {
      controller.abort();
    };
  }, [checkHealth]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/60 px-6 py-4">
        <div className="mx-auto flex max-w-5xl items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">
              app
            </h1>
            <p className="text-xs text-slate-400">
              Full-Stack FastAPI + React TypeScript Monorepo Starter
            </p>
          </div>
          <StatusBadge health={health} />
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-sm font-medium text-slate-200">
                Backend Connectivity (`GET /api/v1/health`)
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                End-to-end health verification via Vite `/api` dev proxy.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void checkHealth()}
              className="rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
            >
              Refresh Status
            </button>
          </div>

          <div className="mt-5 rounded-lg border border-slate-800/80 bg-slate-950/70 p-4 font-mono text-xs">
            {health.kind === "loading" && (
              <p className="text-slate-400">Checking backend health...</p>
            )}
            {health.kind === "online" && (
              <dl className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <div>
                  <dt className="text-slate-500">status</dt>
                  <dd className="mt-0.5 text-emerald-400">
                    {health.data.status}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">service</dt>
                  <dd className="mt-0.5 text-slate-200">
                    {health.data.service}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">version</dt>
                  <dd className="mt-0.5 text-slate-200">
                    {health.data.version}
                  </dd>
                </div>
              </dl>
            )}
            {health.kind === "error" && (
              <p className="text-rose-400">
                Backend unreachable: {health.message}
              </p>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

function StatusBadge({ health }: { health: HealthState }) {
  if (health.kind === "loading") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-800/80 px-3 py-1 text-xs text-slate-300">
        <span className="h-2 w-2 animate-pulse rounded-full bg-amber-400" />
        Connecting
      </span>
    );
  }

  if (health.kind === "online") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300">
        <span className="h-2 w-2 rounded-full bg-emerald-400" />
        Backend Online (v{health.data.version})
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-xs text-rose-300">
      <span className="h-2 w-2 rounded-full bg-rose-400" />
      Backend Offline
    </span>
  );
}
