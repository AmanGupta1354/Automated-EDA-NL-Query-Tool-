import { Link } from "react-router-dom";

/** The Grove mark: three pipeline nodes joined into a rising graph, the
 * last one lit in the accent colour (data in, model out). */
export function Wordmark({ small = false }) {
  const s = small ? 20 : 26;
  return (
    <Link to="/" className="flex items-center gap-2.5 text-grove-100" aria-label="Grove home">
      <svg viewBox="0 0 32 32" width={s} height={s} aria-hidden="true">
        <path d="M6 25 L15 14 L26 7" stroke="#35C796" strokeWidth="2" strokeLinecap="round" fill="none" />
        <path d="M6 25 L26 25" stroke="#14775A" strokeWidth="1.5" strokeLinecap="round" />
        <rect x="2.5" y="21.5" width="7" height="7" rx="2" fill="#14775A" />
        <rect x="11.5" y="10.5" width="7" height="7" rx="2" fill="#74E4BB" />
        <circle cx="26" cy="7" r="3.6" fill="#F28C28" />
      </svg>
      <span className={`font-mono font-medium tracking-[0.22em] ${small ? "text-xs" : "text-sm"}`}>GROVE</span>
    </Link>
  );
}
