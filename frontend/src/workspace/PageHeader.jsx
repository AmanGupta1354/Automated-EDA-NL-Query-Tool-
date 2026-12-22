import { Link } from "react-router-dom";

/**
 * Compact page title row: title on the left, the "next" button on the right,
 * joined by a hairline so the button sits on the line.
 */
export function PageHeader({ eyebrow, title, accent, description, next }) {
  return (
    <div className="mb-5 flex flex-col gap-1.5">
      <p className="font-mono text-[11px] tracking-[0.3em] text-grove-400">{eyebrow}</p>
      <div className="flex items-center gap-4">
        <h1 className="shrink-0 text-[clamp(1.5rem,2.6vw,2.1rem)] font-medium leading-tight text-grove-100">
          {title} {accent && <span className="font-serif font-normal italic text-grove-300">{accent}</span>}
        </h1>
        <span className="h-px flex-1 bg-gradient-to-r from-grove-500/50 via-grove-500/25 to-grove-500/50" />
        {next && (
          <Link
            to={next.to}
            className="shrink-0 rounded-full border border-grove-400/50 bg-grove-950 px-4 py-1.5 text-sm text-grove-200 transition hover:border-grove-300 hover:text-grove-100"
          >
            {next.label} &rarr;
          </Link>
        )}
      </div>
      {description && <p className="max-w-3xl text-sm text-grove-300">{description}</p>}
    </div>
  );
}
