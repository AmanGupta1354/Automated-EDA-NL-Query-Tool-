import { CATEGORICAL_METHODS, METHOD_LABELS, NUMERIC_METHODS } from "./methods";

/**
 * Column + method picker. The suggested method is marked, and the text under
 * the picker says why it was suggested, or when the chosen alternative is the
 * better choice.
 */
export default function MethodPicker({
  eda,
  suggestions,
  column,
  method,
  value,
  onColumnChange,
  onMethodChange,
  onValueChange,
}) {
  const suggestion = suggestions.find((s) => s.column === column);
  const missingColumns = eda.missing_values.filter((m) => m.missing_count > 0).map((m) => m.column);
  const columns = [...new Set([...suggestions.map((s) => s.column), ...missingColumns])];

  const numericColumns = new Set(eda.column_types.numeric);
  const isNumericColumn = column && numericColumns.has(column);
  const methods = [
    ...(suggestion?.zero_count > 0 ? ["zeros_to_nan"] : []),
    ...(isNumericColumn ? NUMERIC_METHODS : CATEGORICAL_METHODS),
  ];
  const recommended = suggestion?.recommended.method;
  const hint =
    method && suggestion
      ? method === recommended
        ? suggestion.recommended.why
        : suggestion.alternatives.find((a) => a.method === method)?.when
      : null;

  return (
    <div className="flex flex-col gap-3">
      <div>
        <label htmlFor="clean-column" className="mb-1 block text-xs font-medium text-gray-600">
          Column
        </label>
        <select
          id="clean-column"
          value={column || ""}
          onChange={(e) => onColumnChange(e.target.value)}
          className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
        >
          <option value="" disabled>
            Select a column to clean…
          </option>
          {columns.map((c) => {
            const s = suggestions.find((x) => x.column === c);
            const detail = s
              ? s.missing_count > 0
                ? `${s.missing_count} missing`
                : `${s.zero_count} placeholder zeros`
              : "missing values";
            return (
              <option key={c} value={c}>
                {c} ({detail})
              </option>
            );
          })}
        </select>
      </div>

      {column && (
        <div>
          <label htmlFor="clean-method" className="mb-1 block text-xs font-medium text-gray-600">
            Method
          </label>
          <select
            id="clean-method"
            value={method || ""}
            onChange={(e) => onMethodChange(e.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          >
            <option value="" disabled>
              Select a cleaning method…
            </option>
            {methods.map((m) => (
              <option key={m} value={m}>
                {METHOD_LABELS[m]}
                {m === recommended ? " (suggested)" : ""}
              </option>
            ))}
          </select>
          {hint && (
            <p className="mt-1 text-xs text-gray-500">
              {method === recommended ? "Why: " : "When to use: "}
              {hint}
            </p>
          )}
        </div>
      )}

      {method === "constant" && (
        <div>
          <label htmlFor="clean-value" className="mb-1 block text-xs font-medium text-gray-600">
            Constant value
          </label>
          <input
            id="clean-value"
            type="text"
            value={value || ""}
            onChange={(e) => onValueChange(e.target.value)}
            placeholder={isNumericColumn ? "e.g. 0" : "e.g. Unknown"}
            className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm"
          />
        </div>
      )}
    </div>
  );
}
