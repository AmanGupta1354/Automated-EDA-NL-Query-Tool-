/** A spreadsheet file: folded corner, a small grid, and a CSV tag. */
export function SheetIcon({ size = 56, className = "" }) {
  return (
    <svg viewBox="0 0 48 58" width={size} height={(size * 58) / 48} className={className} aria-hidden="true">
      <defs>
        <linearGradient id="sheet-face" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#E4FBF2" />
          <stop offset="100%" stopColor="#B6F4DB" />
        </linearGradient>
      </defs>
      <path d="M4 2 H32 L44 14 V54 C44 55 43 56 42 56 H4 C3 56 2 55 2 54 V4 C2 3 3 2 4 2 Z" fill="url(#sheet-face)" />
      <path d="M32 2 V12 C32 13 33 14 34 14 H44 Z" fill="#74E4BB" />
      <g stroke="#14775A" strokeWidth="1.2" opacity="0.75">
        <path d="M9 22 H37 M9 29 H37 M9 36 H37 M9 43 H37" />
        <path d="M18 22 V43 M27 22 V43" />
      </g>
      <rect x="9" y="22" width="9" height="7" fill="#35C796" opacity="0.55" />
      <rect x="6" y="46" width="22" height="9" rx="2" fill="#0F5C45" />
      <text x="17" y="53" textAnchor="middle" fontFamily="JetBrains Mono, monospace" fontSize="6.5" fontWeight="600" fill="#E4FBF2">
        CSV
      </text>
    </svg>
  );
}
