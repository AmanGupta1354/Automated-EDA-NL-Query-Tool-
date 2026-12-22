// Renders the model's short markdown: **bold** headings and paragraphs.
function renderInline(text) {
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

export default function Explanation({ text, streaming }) {
  const blocks = text.split(/\n{2,}|\n(?=\*\*)/).map((b) => b.trim()).filter(Boolean);
  return (
    <div
      aria-live="polite"
      aria-busy={streaming}
      className="flex flex-col gap-2 rounded-lg border border-sky-100 bg-sky-50 p-4 text-sm leading-relaxed text-gray-700"
    >
      {blocks.map((block, i) => (
        <p key={i}>{renderInline(block.replace(/^[-*]\s+/gm, "• "))}</p>
      ))}
      <p className="text-xs text-gray-400">
        {streaming
          ? "Writing…"
          : "Written by the local model from the analysis above. The numbers come from the analysis, not from the model."}
      </p>
    </div>
  );
}
