import { methodLabel } from "./methods";

/** One row per column that needs cleaning, with the suggested method and why. */
export default function SuggestionList({ suggestions, selectedColumn, onUse, disabled }) {
  if (suggestions.length === 0) {
    return (
      <p className="rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">
        No missing values or placeholder zeros left. Nothing needs cleaning.
      </p>
    );
  }

  return (
    <ul className="flex flex-col divide-y divide-gray-100 rounded-lg border border-gray-200">
      {suggestions.map((s) => {
        const rec = s.recommended;
        const selected = s.column === selectedColumn;
        return (
          <li
            key={s.column}
            className={`flex flex-wrap items-start justify-between gap-3 px-3 py-2.5 ${selected ? "bg-sky-50" : ""}`}
          >
            <div className="min-w-0 flex-1">
              <p className="text-sm text-gray-900">
                <span className="font-medium">{s.column}</span>{" "}
                <span className="text-xs text-gray-500">
                  {s.missing_count > 0
                    ? `${s.missing_count} missing (${s.missing_pct}%)`
                    : `${s.zero_count} zeros that look like "missing"`}
                </span>
              </p>
              <p className="mt-0.5 text-sm text-gray-700">
                Suggested: <span className="font-medium text-sky-800">{methodLabel(rec.method, rec.value)}</span>
              </p>
              <p className="mt-0.5 text-xs text-gray-500">{rec.why}</p>
            </div>
            <button
              type="button"
              onClick={() => onUse(s)}
              disabled={disabled}
              aria-label={`Use the suggestion for ${s.column}`}
              className="shrink-0 rounded-md border border-sky-300 px-3 py-1 text-xs font-medium text-sky-800 hover:bg-sky-50 disabled:opacity-50"
            >
              {selected ? "Selected" : "Use this"}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
