function formatCell(value) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "number") {
    return Number.isInteger(value)
      ? value.toLocaleString()
      : value.toLocaleString(undefined, { maximumFractionDigits: 4 });
  }
  return String(value);
}

function TableAnswer({ table }) {
  return (
    <div className="flex flex-col gap-1">
      <div className="max-h-72 overflow-auto rounded-lg border border-gray-200">
        <table className="min-w-full text-left text-xs">
          <thead className="sticky top-0 bg-gray-50 text-gray-600">
            <tr>
              {table.columns.map((col) => (
                <th key={col} scope="col" className="px-3 py-2 font-semibold">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100 text-gray-800">
            {table.rows.map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td
                    key={j}
                    className={`px-3 py-1.5 ${typeof cell === "number" ? "text-right tabular-nums" : ""}`}
                  >
                    {formatCell(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.truncated && (
        <p className="text-xs text-gray-400">
          Showing first {table.rows.length} of {table.total_rows.toLocaleString()} rows.
        </p>
      )}
    </div>
  );
}

function NumberAnswer({ answer }) {
  return (
    <div className="self-start rounded-lg bg-indigo-50 px-4 py-3 text-xl font-semibold tabular-nums text-indigo-700">
      {answer}
    </div>
  );
}

function UnanswerableAnswer({ answer }) {
  return (
    <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800">
      <span className="font-semibold">Can't answer from this dataset. </span>
      {answer}
    </div>
  );
}

function TextAnswer({ answer }) {
  return <p className="text-sm text-gray-800">{answer}</p>;
}

export default function QueryResult({ result }) {
  const {
    result_type: resultType,
    answer,
    table,
    explanation,
    generated_code: generatedCode,
    columns_used: columnsUsed = [],
    attempts,
    duration_ms: durationMs,
  } = result;

  return (
    <div className="flex flex-col gap-2">
      {explanation && <p className="text-xs text-gray-500">{explanation}</p>}

      {resultType === "number" && <NumberAnswer answer={answer} />}
      {resultType === "table" && table && <TableAnswer table={table} />}
      {resultType === "text" && <TextAnswer answer={answer} />}
      {resultType === "unanswerable" && <UnanswerableAnswer answer={answer} />}
      {resultType === "guide" && (
        <>
          <div className="rounded-lg border border-sky-100 bg-sky-50 px-3 py-2 text-sm text-gray-800">
            {answer}{" "}
            <a href="#guide" className="font-medium text-sky-700 underline">
              Open the ML Guide
            </a>
          </div>
          {table && <TableAnswer table={table} />}
        </>
      )}

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-400">
        {columnsUsed.length > 0 && <span>Columns: {columnsUsed.join(", ")}</span>}
        {durationMs != null && <span>{(durationMs / 1000).toFixed(1)} s</span>}
        {attempts > 1 && <span>self-corrected in {attempts} attempts</span>}
      </div>

      {generatedCode && (
        <details className="text-xs text-gray-400">
          <summary className="cursor-pointer select-none hover:text-gray-600">
            Show generated code
          </summary>
          <pre className="mt-1 overflow-x-auto rounded bg-gray-900 p-2 text-gray-100">
            {generatedCode}
          </pre>
        </details>
      )}
    </div>
  );
}
