import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import { GlitchText, ScrambleText } from "./text";
import ThreadField from "./ThreadField";

/**
 * BootLoader — shown once when the site opens. The name is "machine typed"
 * (scrambled glyphs settling left to right) over the live thread field,
 * a short boot log runs, then the screen wipes away with a glitch.
 */
const LOG = [
  "mount  local model ........ llama3.1",
  "load   pandas / scikit-learn",
  "check  sandbox ............ ok",
  "grow   pipeline ........... ready",
];

export function BootLoader({ onDone }) {
  const [named, setNamed] = useState(false);
  const [lines, setLines] = useState(0);
  const [leaving, setLeaving] = useState(false);

  const finish = useCallback(() => setLeaving(true), []);
  const onNamed = useCallback(() => setNamed(true), []);

  useEffect(() => {
    if (!named) return undefined;
    let n = 0;
    const id = setInterval(() => {
      n += 1;
      setLines(n);
      if (n >= LOG.length) {
        clearInterval(id);
        setTimeout(finish, 650);
      }
    }, 260);
    return () => clearInterval(id);
  }, [named, finish]);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && finish();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [finish]);

  return (
    <AnimatePresence onExitComplete={onDone}>
      {!leaving && (
        <motion.div
          key="boot"
          role="dialog"
          aria-label="Loading Grove"
          className="fixed inset-0 z-[100] flex items-center justify-center overflow-hidden bg-grove-975"
          exit={{ clipPath: ["inset(0% 0% 0% 0%)", "inset(0% 0% 0% 0%)", "inset(48% 0% 48% 0%)", "inset(50% 0% 50% 0%)"], opacity: [1, 1, 1, 0] }}
          transition={{ duration: 0.7, times: [0, 0.2, 0.75, 1], ease: [0.7, 0, 0.84, 0] }}
        >
          <div className="absolute inset-0">
            <ThreadField intensity={0.9} pinchX={0.5} pinchY={0.55} />
          </div>
          {/* scanlines */}
          <div
            className="pointer-events-none absolute inset-0 opacity-[0.07]"
            style={{ backgroundImage: "repeating-linear-gradient(0deg, #74E4BB 0 1px, transparent 1px 3px)" }}
          />
          <div className="eased-glow pointer-events-none absolute h-[60vh] w-[60vh]" />

          <div className="relative flex flex-col items-center gap-6 px-6">
            <p className="font-mono text-xs tracking-[0.4em] text-grove-400">SYSTEM / BOOT</p>
            <h1 className="font-mono text-6xl font-medium tracking-[0.18em] text-grove-100 text-glow sm:text-8xl">
              {named ? <GlitchText text="GROVE" burst /> : <ScrambleText text="GROVE" speed={70} onDone={onNamed} />}
            </h1>
            <div className="h-28 w-[min(420px,86vw)] font-mono text-xs leading-6 text-grove-300">
              {LOG.slice(0, lines).map((line) => (
                <motion.p key={line} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}>
                  <span className="text-grove-500">&gt; </span>
                  {line}
                </motion.p>
              ))}
            </div>
            <div className="h-px w-[min(420px,86vw)] overflow-hidden bg-grove-800">
              <motion.div
                className="h-full bg-grove-300"
                style={{ boxShadow: "0 0 12px #35C796" }}
                initial={{ width: "0%" }}
                animate={{ width: named ? `${(lines / LOG.length) * 100}%` : "12%" }}
                transition={{ ease: [0.16, 1, 0.3, 1], duration: 0.5 }}
              />
            </div>
            <button
              type="button"
              onClick={finish}
              className="font-mono text-[11px] tracking-widest text-grove-500 hover:text-grove-200"
            >
              SKIP [ESC]
            </button>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
