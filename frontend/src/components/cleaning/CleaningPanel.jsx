import { useState } from "react";
import { useCleaningSuggestions } from "../../hooks/useCleaningSuggestions";
import ConfirmationModal from "./ConfirmationModal";
import MethodPicker from "./MethodPicker";
import StartOverButton from "./StartOverButton";
import SuggestionList from "./SuggestionList";

export default function CleaningPanel({ datasetId, eda, onClean, onStartOver, loading }) {
  const { suggestions } = useCleaningSuggestions(datasetId, eda);
  const [column, setColumn] = useState("");
  const [method, setMethod] = useState("");
  const [value, setValue] = useState("");
  const [confirming, setConfirming] = useState(false);

  const suggestion = suggestions.find((s) => s.column === column);
  const missingCount =
    eda.missing_values.find((m) => m.column === column)?.missing_count ?? 0;
  const affectedCount =
    method === "zeros_to_nan" ? suggestion?.zero_count ?? 0 : method === "drop_column" ? eda.shape.rows : missingCount;

  const canSubmit =
    column && method && (method !== "constant" || String(value).trim() !== "");

  const handleColumnChange = (col) => {
    setColumn(col);
    setMethod("");
    setValue("");
  };

  const useSuggestion = (s) => {
    setColumn(s.column);
    setMethod(s.recommended.method);
    setValue(s.recommended.value ?? "");
  };

  const handleConfirm = async () => {
    try {
      await onClean(column, method, method === "constant" ? value : null);
      setConfirming(false);
      setColumn("");
      setMethod("");
      setValue("");
    } catch {
      // error is surfaced via the global error banner — just close the
      // modal so the user can retry.
      setConfirming(false);
    }
  };

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-gray-200 bg-white p-6 xl:h-full xl:min-h-0">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-gray-800">Clean missing data</h2>
          <p className="text-xs text-gray-500">
            A method is suggested for each column, with the reason. Pick one, or choose your own below;
            nothing changes until you confirm.
          </p>
        </div>
        <StartOverButton onConfirm={onStartOver} disabled={loading} />
      </div>

      <div className="-mr-2 pr-2 xl:min-h-0 xl:flex-1 xl:overflow-y-auto">
        <SuggestionList
          suggestions={suggestions}
          selectedColumn={column}
          onUse={useSuggestion}
          disabled={loading}
        />
      </div>

      <MethodPicker
        eda={eda}
        suggestions={suggestions}
        column={column}
        method={method}
        value={value}
        onColumnChange={handleColumnChange}
        onMethodChange={setMethod}
        onValueChange={setValue}
      />

      <button
        onClick={() => setConfirming(true)}
        disabled={!canSubmit || loading}
        className="self-start rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-40"
      >
        Apply cleaning
      </button>

      {confirming && (
        <ConfirmationModal
          column={column}
          method={method}
          value={value}
          missingCount={affectedCount}
          onConfirm={handleConfirm}
          onCancel={() => setConfirming(false)}
          loading={loading}
        />
      )}
    </div>
  );
}
