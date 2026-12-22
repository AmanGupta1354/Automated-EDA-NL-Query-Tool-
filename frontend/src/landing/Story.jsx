import { motion, useMotionValueEvent, useScroll, useTransform } from "motion/react";
import { useRef, useState } from "react";
import { PIPELINE, STORY } from "./pipeline";

/**
 * Scroll storyline: the section is pinned while you scroll through it. Each
 * line of the story sharpens into focus in turn, and the pipeline on the
 * right draws itself, lighting each step as the story reaches it.
 */
const clamp01 = (v) => Math.min(1, Math.max(0, v));

function StoryLine({ text, index, progress }) {
  const step = 1 / STORY.length;
  const start = index * step;
  // Scroll-linked animations run on the browser's scroll timeline, which
  // only accepts offsets within 0..1, so the ranges are clamped.
  const range = [start - step, start, start + step * 1.4].map(clamp01);
  for (let i = 1; i < range.length; i += 1) range[i] = Math.max(range[i], range[i - 1] + 0.001);
  const opacity = useTransform(progress, range, [index === 0 ? 1 : 0.12, 1, 0.28]);
  const blur = useTransform(progress, range, [index === 0 ? 0 : 6, 0, 1.5]);
  const filter = useTransform(blur, (b) => `blur(${b}px)`);
  const x = useTransform(progress, range.slice(0, 2), [index === 0 ? 0 : -18, 0]);
  return (
    <motion.p style={{ opacity, filter, x }} className="text-[clamp(1.4rem,2.6vw,2.25rem)] font-medium leading-tight text-white">
      {text}
    </motion.p>
  );
}

const NODE_Y = (i) => 40 + i * 62;

export function Story() {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end end"] });
  const draw = useTransform(scrollYProgress, [0.05, 0.95], [0, 1]);
  const [lit, setLit] = useState(0);
  useMotionValueEvent(scrollYProgress, "change", (v) => setLit(Math.floor(v * (PIPELINE.length + 0.5))));

  return (
    <section ref={ref} id="story" className="relative" style={{ height: `${STORY.length * 70 + 60}vh` }}>
      <div className="sticky top-0 flex h-[100svh] items-center overflow-hidden">
        <div className="eased-glow pointer-events-none absolute left-[55%] top-1/2 h-[80vh] w-[80vh] -translate-y-1/2" />
        <div className="relative mx-auto grid w-full max-w-7xl grid-cols-1 items-center gap-10 px-6 lg:grid-cols-[1.3fr_1fr]">
          <div className="flex flex-col gap-3 pt-16">
            <p className="font-mono text-xs tracking-[0.3em] text-grove-400">HOW IT WORKS</p>
            {STORY.map((line, i) => (
              <StoryLine key={line} text={line} index={i} progress={scrollYProgress} />
            ))}
          </div>

          <div className="relative mx-auto hidden h-[470px] w-[280px] lg:block">
            <svg viewBox="0 0 280 470" className="absolute inset-0 h-full w-full" aria-hidden="true">
              <path d={`M40 ${NODE_Y(0)} V ${NODE_Y(PIPELINE.length - 1)}`} stroke="rgba(116,228,187,0.12)" strokeWidth="2" />
              <motion.path
                d={`M40 ${NODE_Y(0)} V ${NODE_Y(PIPELINE.length - 1)}`}
                stroke="#74E4BB"
                strokeWidth="2"
                style={{ pathLength: draw, filter: "drop-shadow(0 0 6px #35C796)" }}
              />
            </svg>
            {PIPELINE.map((step, i) => {
              const on = i < lit;
              return (
                <div key={step.id} className="absolute left-0 flex items-center gap-4" style={{ top: NODE_Y(i) - 16 }}>
                  <motion.span
                    animate={{
                      backgroundColor: on ? "#74E4BB" : "rgba(11,46,34,0.9)",
                      boxShadow: on ? "0 0 18px rgba(116,228,187,0.8)" : "0 0 0 rgba(0,0,0,0)",
                      scale: on ? 1 : 0.85,
                    }}
                    className="ml-[26px] flex h-8 w-8 items-center justify-center rounded-full border border-[var(--hairline-strong)] font-mono text-[11px]"
                    style={{ color: on ? "#03100B" : "#74E4BB" }}
                  >
                    {i + 1}
                  </motion.span>
                  <div>
                    <p className={`text-sm font-medium ${on ? "text-white" : "text-grove-500"}`}>{step.label}</p>
                    <motion.p animate={{ opacity: on ? 1 : 0 }} className="font-mono text-[11px] text-grove-300">
                      {step.result}
                    </motion.p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
