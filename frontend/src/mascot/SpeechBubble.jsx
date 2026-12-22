import { AnimatePresence, motion } from "motion/react";
import { useTypewriter } from "../fx/hooks";

/**
 * Manga-style cloud bubble: a white rounded body ringed with "puffs", and a
 * tail of shrinking circles toward the speaker. The text types itself in.
 * tail: "left" | "right" | "bottom" (where the speaker is).
 */
const PUFFS = [
  [-6, 18, 26], [14, -8, 30], [42, -12, 34], [70, -8, 30], [94, -6, 26],
  [102, 30, 26], [86, 74, 30], [58, 80, 32], [28, 78, 30], [-4, 60, 26],
];

function Typed({ text }) {
  const shown = useTypewriter(text, 18);
  return (
    <>
      <span aria-hidden="true">{shown}</span>
      <span className="sr-only">{text}</span>
    </>
  );
}

export function SpeechBubble({ text, tail = "left", className = "", children }) {
  const tailDots =
    tail === "left"
      ? [[-14, 70, 14], [-28, 84, 9], [-38, 94, 6]]
      : tail === "right"
        ? [[104, 70, 14], [118, 84, 9], [128, 94, 6]]
        : [[44, 104, 14], [36, 120, 9], [30, 132, 6]];

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={text}
        role="status"
        aria-live="polite"
        initial={{ opacity: 0, scale: 0.6, rotate: -4 }}
        animate={{ opacity: 1, scale: 1, rotate: 0 }}
        exit={{ opacity: 0, scale: 0.8 }}
        transition={{ type: "spring", stiffness: 260, damping: 18 }}
        className={`relative ${className}`}
        style={{ transformOrigin: tail === "left" ? "0% 80%" : tail === "right" ? "100% 80%" : "40% 100%" }}
      >
        <div className="pointer-events-none absolute inset-0" aria-hidden="true">
          {PUFFS.map(([x, y, s], i) => (
            <span
              key={i}
              className="absolute rounded-full bg-[#ffffff]"
              style={{ left: `${x}%`, top: `${y}%`, width: s, height: s, transform: "translate(-20%, -20%)" }}
            />
          ))}
          {tailDots.map(([x, y, s], i) => (
            <span
              key={`t${i}`}
              className="absolute rounded-full bg-[#ffffff]"
              style={{ left: `${x}%`, top: `${y}%`, width: s, height: s }}
            />
          ))}
        </div>
        <div className="relative rounded-[28px] bg-[#ffffff] px-5 py-3.5 font-sans text-[15px] font-medium leading-snug text-grove-950 shadow-[0_0_40px_rgba(53,199,150,0.25)]">
          <Typed text={text} />
          {children && <div className="mt-2.5">{children}</div>}
        </div>
      </motion.div>
    </AnimatePresence>
  );
}
