function formatScore(value) {
  return value === null || value === undefined
    ? "—"
    : value.toLocaleString(undefined, { maximumFractionDigits: 3, minimumFractionDigits: 3 });
}

export default function BaselineTable({ baselines }) {
  if (!baselines || baselines.skipped) {
    return <p className="text-sm text-gray-500">{baselines?.skipped || "No baselines."}</p>;
  }

  const scored = baselines.results.filter((r) => r.metrics);
  const metrics = scored.length ? Object.keys(scored[0].metrics) : [];
  const primary = baselines.primary_metric;

  return (
    <div className="flex flex-col gap-2">
      <div className="overflow-x-auto rounded-lg border border-gray-200">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-gray-50 text-xs text-gray-600">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">Model</th>
              {metrics.map((m) => (
                <th key={m} scope="col" className="px-3 py-2 text-right font-semibold">
                  {m}
                  {m === primary && " ★"}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {baselines.results.map((r) => {
              const best = r.model === baselines.best_model;
              return (
                <tr key={r.model} className={best ? "bg-emerald-50" : r.is_reference ? "text-gray-500" : ""}>
                  <td className="px-3 py-2">
                    {r.model}
                    {best && (
                      <span className="ml-2 rounded bg-emerald-100 px-1.5 py-0.5 text-[11px] font-medium text-emerald-700">
                        best
                      </span>
                    )}
                    {r.error && <span className="block text-xs text-red-600">{r.error}</span>}
                  </td>
                  {metrics.map((m) => (
                    <td key={m} className="px-3 py-2 text-right tabular-nums">
                      {r.metrics ? (
                        <>
                          {formatScore(r.metrics[m].mean)}
                          <span className="text-xs text-gray-400"> ±{formatScore(r.metrics[m].std)}</span>
                        </>
                      ) : (
                        "—"
                      )}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-gray-500">
        {baselines.cv_folds}-fold cross-validation on {baselines.rows_used.toLocaleString()} rows
        {baselines.sampled && " (a random sample, for speed)"}, after the fixes above.{" "}
        {primary} {baselines.higher_is_better ? "higher" : "lower"} is better. The first row is a
        do-nothing model: a real model must beat it to be useful.
      </p>
    </div>
  );
}
