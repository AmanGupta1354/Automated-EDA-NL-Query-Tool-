/**
 * Header chip: which engine answers questions. No model names, just
 * "Cloud model" or "Local model", plus a way back to the cloud.
 */
function describe({ status, backendDown, engine, loading }) {
  if (backendDown) return { dot: "bg-tangerine-500", label: "Backend offline" };
  if (!status) return { dot: "bg-grove-600 animate-pulse", label: "Checking…" };
  if (loading) return { dot: "bg-tangerine-400 animate-pulse", label: "Loading local model…" };
  if (engine === "local") return { dot: "bg-grove-300", label: "Local model" };
  if (!status.cloud_configured) return { dot: "bg-tangerine-500", label: "Cloud key missing" };
  return { dot: "bg-grove-300", label: "Cloud model" };
}

export default function ModelStatus({ status, backendDown, engine, loading, onUseCloud }) {
  const { dot, label } = describe({ status, backendDown, engine, loading });

  return (
    <div className="flex items-center gap-2">
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden="true" />
      <span className="text-xs text-grove-300" role="status" aria-live="polite">
        {label}
      </span>
      {engine === "local" && status?.cloud_configured && !loading && (
        <button
          type="button"
          onClick={onUseCloud}
          className="rounded-full border border-grove-400/40 px-2.5 py-0.5 text-xs text-grove-300 hover:border-grove-300 hover:text-grove-100"
        >
          Use cloud again
        </button>
      )}
    </div>
  );
}
