import { Link } from "react-router-dom";
import { TextEffect } from "../fx/text";

/** Page title row; the "next" button sits on a hairline that runs to the edge. */
export function PageHeader({ eyebrow, title, accent, description, next }) {
  return (
    <div className="mb-8 flex flex-col gap-3">
      <p className="font-mono text-xs tracking-[0.3em] text-grove-400">{eyebrow}</p>
      <h1 className="text-[clamp(2rem,4vw,3rem)] font-medium leading-tight text-grove-100">
        {title} {accent && <span className="font-serif font-normal italic text-grove-300">{accent}</span>}
      </h1>
      {description && (
        <TextEffect className="max-w-2xl text-sm text-grove-300" stagger={0.02}>
          {description}
        </TextEffect>
      )}
      {next && (
        <div className="relative mt-2 flex items-center justify-end">
          <span className="absolute inset-x-0 top-1/2 h-px bg-gradient-to-r from-transparent via-grove-500/40 to-grove-500/60" />
          <Link
            to={next.to}
            className="relative rounded-full border border-grove-400/50 bg-grove-950 px-4 py-1.5 text-sm text-grove-200 transition hover:border-grove-300 hover:text-grove-100"
          >
            {next.label} &rarr;
          </Link>
        </div>
      )}
    </div>
  );
}
