/** Which encoder or scaler each feature column needs, and why. */
const GROUP_STYLE = {
  standard: "bg-sky-50 text-sky-800",
  robust: "bg-amber-50 text-amber-800",
  log: "bg-amber-50 text-amber-800",
  passthrough: "bg-gray-100 text-gray-700",
  onehot: "bg-emerald-50 text-emerald-800",
  ordinal: "bg-emerald-50 text-emerald-800",
  target: "bg-emerald-50 text-emerald-800",
};

export default function EncodingTable({ encoding }) {
  if (!encoding?.columns?.length) {
    return <p className="text-sm text-gray-500">No feature columns to encode or scale.</p>;
  }
  return (
    <div className="flex flex-col gap-2">
      <div className="overflow-x-auto rounded-lg border border-gray-200">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-gray-50 text-xs text-gray-600">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">Column</th>
              <th scope="col" className="px-3 py-2 font-semibold">Type</th>
              <th scope="col" className="px-3 py-2 font-semibold">Use</th>
              <th scope="col" className="px-3 py-2 font-semibold">Why</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {encoding.columns.map((c) => (
              <tr key={c.column} className="align-top">
                <td className="px-3 py-2 font-medium text-gray-900">{c.column}</td>
                <td className="px-3 py-2 text-xs text-gray-500">{c.kind}</td>
                <td className="px-3 py-2">
                  <span className={`inline-block rounded px-2 py-0.5 text-xs font-medium ${GROUP_STYLE[c.group] ?? ""}`}>
                    {c.transform}
                  </span>
                </td>
                <td className="px-3 py-2 text-xs text-gray-600">{c.why}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-gray-500">{encoding.note}</p>
    </div>
  );
}
