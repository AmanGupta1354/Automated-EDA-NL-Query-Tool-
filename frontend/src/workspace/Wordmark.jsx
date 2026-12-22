import { Link } from "react-router-dom";

/** The Grove mark: a sprout drawn as three nodes of a growing graph. */
export function Wordmark({ small = false }) {
  const s = small ? 20 : 26;
  return (
    <Link to="/" className="flex items-center gap-2.5 text-grove-100" aria-label="Grove home">
      <svg viewBox="0 0 32 32" width={s} height={s} aria-hidden="true">
        <path d="M16 29 V15" stroke="#35C796" strokeWidth="2" strokeLinecap="round" />
        <path d="M16 18 C10 18 6 13 6 7 C12 7 16 11 16 18 Z" fill="#14775A" />
        <path d="M16 15 C22 15 26 10 26 4 C20 4 16 8 16 15 Z" fill="#74E4BB" />
        <circle cx="16" cy="29" r="2.4" fill="#F28C28" />
      </svg>
      <span className={`font-mono font-medium tracking-[0.22em] ${small ? "text-xs" : "text-sm"}`}>GROVE</span>
    </Link>
  );
}
