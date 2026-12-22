import { useState } from "react";

export default function StarterCode({ code }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    await navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-gray-500">The plan above as one runnable scikit-learn script. Copy it into a notebook.</p>
      <div className="relative">
        <button
          type="button"
          onClick={copy}
          className="absolute right-3 top-3 rounded-full border border-grove-400/50 bg-grove-900 px-3 py-0.5 text-xs text-grove-200 hover:border-grove-300 hover:text-grove-100"
        >
          {copied ? "Copied" : "Copy"}
        </button>
        <pre className="max-h-[60vh] overflow-auto rounded-lg p-4 font-mono text-xs leading-relaxed">{code}</pre>
      </div>
    </div>
  );
}
