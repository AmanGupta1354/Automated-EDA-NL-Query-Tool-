function describe({ status, backendDown, warming }) {
  if (backendDown) {
    return { dot: "bg-red-500", label: "Backend offline", canStart: false };
  }
  if (!status) {
    return { dot: "bg-gray-300", label: "Checking model…", canStart: false };
  }
  if (!status.ollama_running) {
    return { dot: "bg-red-500", label: "Ollama not running", canStart: false };
  }
  if (!status.model_installed) {
    return {
      dot: "bg-amber-500",
      label: `${status.model} not installed`,
      canStart: false,
    };
  }
  if (warming) {
    return { dot: "bg-amber-400 animate-pulse", label: `Loading ${status.model}…`, canStart: false };
  }
  if (status.model_loaded) {
    return { dot: "bg-emerald-500", label: `${status.model} ready`, canStart: false };
  }
  return { dot: "bg-gray-400", label: `${status.model} not loaded`, canStart: true };
}

export default function ModelStatus({ status, backendDown, warming, warmupError, onWarmup }) {
  const { dot, label, canStart } = describe({ status, backendDown, warming });

  const hint =
    warmupError ||
    (status && !status.ollama_running && "Start the Ollama app, then refresh.") ||
    (status && status.ollama_running && !status.model_installed &&
      `Run: ollama pull ${status.model}`) ||
    "";

  return (
    <div className="flex items-center gap-2" title={hint}>
      <span className={`h-2 w-2 rounded-full ${dot}`} aria-hidden="true" />
      <span className="text-xs text-gray-600" role="status" aria-live="polite">
        {label}
      </span>
      {(canStart || warming) && (
        <button
          type="button"
          onClick={onWarmup}
          disabled={warming}
          className="rounded-md border border-gray-300 px-2.5 py-1 text-xs font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-50"
        >
          {warming ? "Starting…" : "Start model"}
        </button>
      )}
      {warmupError && <span className="text-xs text-red-600">{warmupError}</span>}
    </div>
  );
}
