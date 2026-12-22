// Positive = emerald, negative = tangerine, both fading into the dark base.
function colorForCorrelation(value) {
  if (value === null || value === undefined) return "rgba(116, 228, 187, 0.05)";
  const clamped = Math.max(-1, Math.min(1, value));
  const alpha = (0.08 + Math.abs(clamped) * 0.72).toFixed(2);
  return clamped >= 0 ? `rgba(53, 199, 150, ${alpha})` : `rgba(242, 140, 40, ${alpha})`;
}

export default function CorrelationHeatmap({ correlationMatrix }) {
  const { columns, matrix } = correlationMatrix;

  if (!columns || columns.length < 2) {
    return (
      <p className="text-sm text-gray-500">
        Need at least two numeric columns to compute correlations.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="border-collapse text-xs">
        <thead>
          <tr>
            <th className="p-1"></th>
            {columns.map((col) => (
              <th key={col} className="p-1 font-medium text-gray-600">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={columns[i]}>
              <td className="p-1 pr-2 text-right font-medium text-gray-600">
                {columns[i]}
              </td>
              {row.map((value, j) => (
                <td
                  key={j}
                  title={value === null ? "undefined" : value.toFixed(3)}
                  style={{ backgroundColor: colorForCorrelation(value) }}
                  className="h-10 w-10 text-center align-middle"
                >
                  {value === null ? "—" : value.toFixed(2)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}