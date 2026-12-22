import { Link } from "react-router-dom";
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

function renderBold(text) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? (
      <strong key={i} className="font-semibold text-gray-900">
        {part.slice(2, -2)}
      </strong>
    ) : (
      part
    )
  );
}

function ConceptAnswer({ answer, related, onAsk }) {
  const paragraphs = answer.split(/\n{2,}/).filter(Boolean);
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-gray-200 bg-white px-3 py-2 text-sm leading-relaxed text-gray-800">
      {paragraphs.map((para, i) => (
        <p
          key={i}
          className={`whitespace-pre-line ${para.startsWith("In your data:") ? "rounded bg-sky-50 px-2 py-1 text-sky-900" : ""}`}
        >
          {renderBold(para)}
        </p>
      ))}
      {related.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-1">
          <span className="text-xs text-gray-500">Related:</span>
          {related.map((topic) => (
            <button
              key={topic}
              type="button"
              onClick={() => onAsk?.(`What is ${topic}?`)}
              className="rounded-full border border-gray-200 px-2 py-0.5 text-xs text-gray-600 hover:bg-gray-50"
            >
              {topic}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function AdviceAnswer({ answer, table, route }) {
  const link = route === "cleaning_advice" ? ["#clean", "Open the Clean panel"] : ["#guide", "Open the ML Guide"];
  return (
    <>
      <div className="rounded-lg border border-sky-100 bg-sky-50 px-3 py-2 text-sm text-gray-800">
        {answer}{" "}
        <a href={link[0]} className="font-medium text-sky-700 underline">
          {link[1]}
        </a>
      </div>
      {table && <TableAnswer table={table} />}
    </>
  );
}

function OffTopicAnswer({ answer }) {
  return (
    <div className="rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-600">{answer}</div>
  );
}

// How the answer was produced, shown as a small chip under it.
const ENGINES = {
  rules: { label: "instant", title: "Answered directly from the data, no model call", className: "bg-grove-700/50 text-grove-200" },
  cache: { label: "cached", title: "Same question on the same data as before", className: "bg-grove-700/50 text-grove-200" },
  cloud: { label: "cloud model", title: "The cloud model wrote this code", className: "bg-grove-700/50 text-grove-200" },
  local: { label: "local model", title: "The local model on this computer wrote this code", className: "bg-tangerine-500/15 text-tangerine-300" },
};

export default function QueryResult({ result, onAsk }) {
  const {
    result_type: resultType,
    answer,
    table,
    explanation,
    generated_code: generatedCode,
    columns_used: columnsUsed = [],
    attempts,
    duration_ms: durationMs,
    related = [],
    route,
    engine,
  } = result;
  const engineInfo = ENGINES[engine];

  return (
    <div className="flex flex-col gap-2">
      {explanation && <p className="text-xs text-gray-500">{explanation}</p>}

      {resultType === "number" && <NumberAnswer answer={answer} />}
      {resultType === "table" && table && <TableAnswer table={table} />}
      {resultType === "text" && <TextAnswer answer={answer} />}
      {resultType === "unanswerable" && <UnanswerableAnswer answer={answer} />}
      {resultType === "concept" && <ConceptAnswer answer={answer} related={related} onAsk={onAsk} />}
      {resultType === "advice" && <AdviceAnswer answer={answer} table={table} route={route} />}
      {resultType === "off_topic" && <OffTopicAnswer answer={answer} />}
      {resultType === "guide" && (
        <>
          <div className="rounded-lg border border-sky-100 bg-sky-50 px-3 py-2 text-sm text-gray-800">
            {answer}{" "}
            <Link to="/app/guide" className="font-medium text-sky-700 underline">
              Open the ML Guide
            </Link>
          </div>
          {table && <TableAnswer table={table} />}
        </>
      )}

      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-gray-400">
        {engineInfo && (
          <span title={engineInfo.title} className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${engineInfo.className}`}>
            {engineInfo.label}
          </span>
        )}
        {columnsUsed.length > 0 && <span>Columns: {columnsUsed.join(", ")}</span>}
        {durationMs != null && <span>{(durationMs / 1000).toFixed(1)} s</span>}
        {attempts > 1 && <span>self-corrected in {attempts} attempts</span>}
      </div>

      {generatedCode && (
        <details className="text-xs text-gray-400">
          <summary className="cursor-pointer select-none hover:text-gray-600">
            {engine === "cloud" || engine === "local" ? "Show generated code" : "Show code"}
          </summary>
          <pre className="mt-1 overflow-x-auto rounded p-2 font-mono">
            {generatedCode}
          </pre>
        </details>
      )}
    </div>
  );
}
