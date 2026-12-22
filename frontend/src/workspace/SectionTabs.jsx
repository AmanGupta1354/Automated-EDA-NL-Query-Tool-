import { AnimatePresence, motion } from "motion/react";
import { useId } from "react";

/**
 * Tabs that replace one long scroll: one section on screen at a time, with
 * a sliding marker under the active tab and Back / Next to step through.
 */
export function SectionTabs({ tabs, active, onChange, children, footer = true }) {
  const markerId = useId();
  const index = Math.max(0, tabs.findIndex((t) => t.id === active));
  const prev = tabs[index - 1];
  const next = tabs[index + 1];

  return (
    <div className="flex flex-col gap-5">
      <div role="tablist" className="flex flex-wrap gap-1 border-b border-[var(--hairline)]">
        {tabs.map((t, i) => {
          const selected = t.id === active;
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={selected}
              onClick={() => onChange(t.id)}
              className={`relative flex items-center gap-2 px-3 pb-2.5 pt-1 text-sm transition-colors ${
                selected ? "text-grove-100" : "text-grove-400 hover:text-grove-200"
              }`}
            >
              <span className="font-mono text-[10px] text-grove-500">{String(i + 1).padStart(2, "0")}</span>
              {t.label}
              {t.badge != null && (
                <span
                  className={`rounded-full px-1.5 font-mono text-[10px] ${
                    t.warn ? "bg-tangerine-500/20 text-tangerine-300" : "bg-grove-700/50 text-grove-200"
                  }`}
                >
                  {t.badge}
                </span>
              )}
              {selected && (
                <motion.span
                  layoutId={markerId}
                  className="absolute inset-x-1 -bottom-px h-0.5 rounded-full bg-grove-300 shadow-[0_0_12px_rgba(116,228,187,0.7)]"
                  transition={{ type: "spring", stiffness: 420, damping: 34 }}
                />
              )}
            </button>
          );
        })}
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={active}
          role="tabpanel"
          initial={{ opacity: 0, x: 14 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -14 }}
          transition={{ duration: 0.25, ease: "easeOut" }}
        >
          {children}
        </motion.div>
      </AnimatePresence>

      {footer && (prev || next) && (
        <div className="flex items-center justify-between border-t border-[var(--hairline)] pt-4">
          {prev ? (
            <button type="button" onClick={() => onChange(prev.id)} className="text-sm text-grove-400 hover:text-grove-100">
              &larr; {prev.label}
            </button>
          ) : (
            <span />
          )}
          {next && (
            <button
              type="button"
              onClick={() => onChange(next.id)}
              className="rounded-full border border-grove-400/50 px-4 py-1.5 text-sm text-grove-200 hover:border-grove-300 hover:text-grove-100"
            >
              Next: {next.label} &rarr;
            </button>
          )}
        </div>
      )}
    </div>
  );
}
