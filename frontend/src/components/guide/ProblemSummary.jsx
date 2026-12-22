export default function ProblemSummary({ report }) {
  const { problem, target, rows, metric } = report;
  const balance = problem.class_balance;

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      <div className="rounded-lg border border-gray-200 p-4">
        <p className="text-xs uppercase tracking-wide text-gray-500">Problem type</p>
        <p className="mt-1 text-sm font-semibold text-gray-900">{problem.label}</p>
        <p className="mt-1 text-xs text-gray-500">
          Predicting <span className="font-medium text-gray-700">{target}</span> from{" "}
          {report.columns.filter((c) => c.role !== "drop").length} feature columns,{" "}
          {rows.toLocaleString()} rows.
        </p>
      </div>

      <div className="rounded-lg border border-gray-200 p-4">
        <p className="text-xs uppercase tracking-wide text-gray-500">
          {balance ? "Class balance" : "Target range"}
        </p>
        {balance ? (
          <div className="mt-2 flex flex-col gap-1.5">
            {balance.slice(0, 6).map((c) => (
              <div key={c.value} className="flex items-center gap-2 text-xs">
                <span className="w-16 shrink-0 truncate text-gray-600">{c.value}</span>
                <div className="h-2.5 flex-1 rounded bg-gray-100">
                  <div className="h-2.5 rounded bg-sky-500" style={{ width: `${c.pct}%` }} />
                </div>
                <span className="w-12 text-right tabular-nums text-gray-500">{c.pct}%</span>
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-1 text-sm tabular-nums text-gray-800">
            {problem.target_summary.min.toLocaleString()} to{" "}
            {problem.target_summary.max.toLocaleString()}
            <span className="block text-xs text-gray-500">
              mean {problem.target_summary.mean.toLocaleString(undefined, { maximumFractionDigits: 2 })}
            </span>
          </p>
        )}
      </div>

      <div className="rounded-lg border border-gray-200 p-4">
        <p className="text-xs uppercase tracking-wide text-gray-500">Judge models by</p>
        <p className="mt-1 text-sm font-semibold text-gray-900">
          {metric.primary}
          <span className="font-normal text-gray-500"> (also {metric.others.join(", ")})</span>
        </p>
        <p className="mt-1 text-xs text-gray-500">{metric.why}</p>
      </div>
    </div>
  );
}
