import { useQuery } from "@tanstack/react-query";
import { healthApi } from "@/api/health";
import { CheckCircle, XCircle, Clock } from "lucide-react";
import { cn } from "@/utils/cn";

interface ServiceInfo {
  status: string;
  detail?: string;
  provider?: string;
}

function ServiceStatus({ name, svc }: { name: string; svc: ServiceInfo }) {
  const isOk = svc.status === "ok";
  const isPending = svc.status === "pending_phase4" || svc.status === "not_initialized";
  const isError = !isOk && !isPending;

  return (
    <div className="py-3 border-b border-gray-100 last:border-0">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-700 capitalize">
          {name.replace(/_/g, " ")}
        </span>
        <div className="flex items-center gap-1.5">
          {isOk ? (
            <CheckCircle className="h-4 w-4 text-green-500" aria-hidden="true" />
          ) : isPending ? (
            <Clock className="h-4 w-4 text-yellow-500" aria-hidden="true" />
          ) : (
            <XCircle className="h-4 w-4 text-red-500" aria-hidden="true" />
          )}
          <span
            className={cn(
              "text-sm font-medium",
              isOk ? "text-green-600" : isPending ? "text-yellow-600" : "text-red-600"
            )}
          >
            {isOk ? "OK" : isPending ? "Phase 4 pending" : "Error"}
          </span>
        </div>
      </div>
      {svc.detail && (
        <p className="mt-0.5 text-xs text-gray-500">{svc.detail}</p>
      )}
    </div>
  );
}

export function Settings() {
  const { data: health, isLoading } = useQuery({
    queryKey: ["health"],
    queryFn: healthApi.check,
    refetchInterval: 30000,
  });

  return (
    <div className="max-w-2xl space-y-6">
      {/* System health */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="mb-4 text-base font-semibold text-gray-900">System Health</h2>
        {isLoading ? (
          <p className="text-sm text-gray-500">Checking…</p>
        ) : health ? (
          <>
            <div className="mb-4 flex items-center gap-2">
              <span
                className={cn(
                  "h-2.5 w-2.5 rounded-full",
                  health.status === "ok" ? "bg-green-500" : "bg-yellow-500"
                )}
              />
              <span className="text-sm font-medium text-gray-700">
                Overall: {health.status === "ok" ? "Healthy" : health.status}
              </span>
              <span className="ml-auto text-xs text-gray-400">
                v{health.version} · {health.environment}
              </span>
            </div>
            {Object.entries(health.services).map(([name, svc]) => (
              <ServiceStatus key={name} name={name} svc={svc as ServiceInfo} />
            ))}
          </>
        ) : (
          <p className="text-sm text-red-500">Could not reach backend</p>
        )}
      </div>

      {/* Phase status */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="mb-3 text-base font-semibold text-gray-900">Implementation Status</h2>
        <div className="space-y-2 text-sm">
          {[
            { phase: "Phase 1", label: "Backend & Frontend Architecture", done: true },
            { phase: "Phase 2", label: "Document Upload & Management", done: true },
            { phase: "Phase 3", label: "Document Processing & Chunking", done: true },
            { phase: "Phase 4", label: "Embeddings, Vector Search & LLM Chat", done: true },
          ].map(({ phase, label, done }) => (
            <div key={phase} className="flex items-center gap-3">
              {done ? (
                <CheckCircle className="h-4 w-4 shrink-0 text-green-500" />
              ) : (
                <Clock className="h-4 w-4 shrink-0 text-yellow-500" />
              )}
              <span className={done ? "text-gray-700" : "text-gray-400"}>
                <span className="font-medium">{phase}</span> — {label}
              </span>
            </div>
          ))}
        </div>
      </div>

      {/* Configuration info */}
      <div className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <h2 className="mb-2 text-base font-semibold text-gray-900">Configuration</h2>
        <p className="text-sm text-gray-500">
          Configuration is managed via environment variables on the server. See{" "}
          <code className="rounded bg-gray-100 px-1 font-mono text-xs">.env.example</code> for all
          available settings. Powered by{" "}
          <strong>MedCPT</strong> (biomedical embeddings) and{" "}
          <strong>Groq</strong> (fast LLM inference). Set{" "}
          <code className="rounded bg-gray-100 px-1 font-mono text-xs">GROQ_API_KEY</code> in{" "}
          <code className="rounded bg-gray-100 px-1 font-mono text-xs">backend/.env</code> to enable AI chat.
        </p>
      </div>
    </div>
  );
}
