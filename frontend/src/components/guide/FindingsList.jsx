const SEVERITY_STYLES = {
  high: { badge: "bg-red-100 text-red-700", label: "Fix first" },
  medium: { badge: "bg-amber-100 text-amber-800", label: "Important" },
  info: { badge: "bg-gray-100 text-gray-600", label: "Good to know" },
};

export default function FindingsList({ findings }) {
  if (findings.length === 0) {
    return <p className="text-sm text-gray-500">No data problems found.</p>;
  }

  return (
    <ul className="flex flex-col divide-y divide-gray-100">
      {findings.map((f, i) => {
        const style = SEVERITY_STYLES[f.severity];
        return (
          <li key={i} className="flex gap-3 py-2.5">
            <span
              className={`mt-0.5 h-fit shrink-0 rounded px-1.5 py-0.5 text-[11px] font-medium ${style.badge}`}
            >
              {style.label}
            </span>
            <div className="text-sm">
              <p className="font-medium text-gray-800">{f.title}</p>
              <p className="text-gray-600">{f.detail}</p>
              <p className="mt-0.5 text-gray-500">
                <span className="font-medium text-gray-700">What to do: </span>
                {f.action}
              </p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
