import { useState } from "react";

export default function StarterCode({ code }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <details className="rounded-lg border border-gray-200">
      <summary className="cursor-pointer select-none px-4 py-2.5 text-sm font-medium text-gray-700 hover:bg-gray-50">
        Starter code (scikit-learn): the plan above as a runnable script
      </summary>
      <div className="relative border-t border-gray-200">
        <button
          type="button"
          onClick={copy}
          className="absolute right-2 top-2 rounded border border-gray-600 bg-gray-800 px-2 py-0.5 text-xs text-gray-200 hover:bg-gray-700"
        >
          {copied ? "Copied" : "Copy"}
        </button>
        <pre className="max-h-96 overflow-auto rounded-b-lg bg-gray-900 p-4 text-xs leading-relaxed text-gray-100">
          {code}
        </pre>
      </div>
    </details>
  );
}
