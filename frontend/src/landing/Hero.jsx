import { motion, useScroll, useTransform } from "motion/react";
import { useRef } from "react";
import { Link } from "react-router-dom";
import AsciiShape from "../fx/AsciiShape";
import { GlitchText, TextEffect, TextShimmer } from "../fx/text";
import ThreadField from "../fx/ThreadField";

const STREAM = [
  ["08:41:02", "diabetes.csv", "ROC-AUC 0.76"],
  ["08:39:57", "housing.xlsx", "MAE 21.4k"],
  ["08:31:14", "churn.csv", "F1 0.62"],
];

export function Hero() {
  const ref = useRef(null);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end start"] });
  const yBack = useTransform(scrollYProgress, [0, 1], ["0%", "28%"]);
  const yText = useTransform(scrollYProgress, [0, 1], ["0%", "-18%"]);
  const yCard = useTransform(scrollYProgress, [0, 1], ["0%", "-38%"]);
  const fade = useTransform(scrollYProgress, [0, 0.8], [1, 0]);

  return (
    <section ref={ref} className="relative min-h-[100svh] overflow-hidden">
      <motion.div className="absolute inset-0" style={{ y: yBack }}>
        <ThreadField pinchX={0.42} pinchY={0.62} />
      </motion.div>
      <div className="eased-fade-down pointer-events-none absolute inset-x-0 bottom-0 h-56" />

      <motion.div
        style={{ opacity: fade }}
        className="relative mx-auto grid min-h-[100svh] max-w-7xl grid-cols-1 items-center gap-12 px-6 pt-28 pb-16 lg:grid-cols-[1.05fr_1fr]"
      >
        <motion.div style={{ y: yText }} className="flex flex-col gap-7">
          <motion.p
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="glass inline-flex w-fit items-center gap-2 rounded-md px-3 py-1.5 font-mono text-xs text-grove-200"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-grove-300 shadow-[0_0_8px_#74E4BB]" />
            runs on your machine / local llama3.1
          </motion.p>

          <h1 className="text-[clamp(3rem,7vw,6rem)] font-medium leading-[0.95] tracking-tight text-white">
            <GlitchText text="Raw data in." className="block" />
            <span className="block">
              <span className="font-serif font-normal italic text-grove-200">models</span> out.
            </span>
          </h1>

          <TextEffect className="max-w-md text-lg leading-relaxed text-grove-200/80" delay={0.3}>
            Grove reads your spreadsheet, finds what a beginner would miss, picks the encoders and the metric, trains the baselines, and answers your questions in plain English.
          </TextEffect>

          {/* buttons on a line */}
          <div className="relative flex items-center gap-3 py-2">
            <span className="absolute inset-x-[-100vw] top-1/2 h-px bg-gradient-to-r from-transparent via-grove-500/50 to-transparent" />
            <Link
              to="/app"
              className="relative rounded-full bg-grove-300 px-6 py-3 text-sm font-semibold text-grove-950 shadow-[0_0_28px_rgba(116,228,187,0.45)] transition hover:bg-grove-200"
            >
              Start with your data
            </Link>
            <a
              href="#pipeline"
              className="glass-strong relative flex items-center gap-2 rounded-full px-5 py-3 text-sm text-grove-100 transition hover:border-grove-400"
            >
              <span className="text-tangerine-500">&#9654;</span> Watch a run, 40 seconds
            </a>
          </div>
          <p className="font-mono text-xs text-grove-400">no cloud upload / no API key / works offline</p>
        </motion.div>

        <motion.div style={{ y: yCard }} className="relative hidden lg:block">
          <div className="glass relative overflow-hidden rounded-2xl p-5">
            <div className="mb-3 flex items-center justify-between font-mono text-xs text-grove-300">
              <span>pipeline / diabetes.csv</span>
              <span className="text-grove-500">7 steps / 4 models</span>
            </div>
            <div className="flex justify-center">
              <AsciiShape cols={58} rows={26} className="text-[11px]" />
            </div>
            <div className="mt-2 border-t border-[var(--hairline)] pt-3 font-mono text-xs">
              <p className="mb-2 text-grove-500">last runs</p>
              {STREAM.map(([t, file, score], i) => (
                <motion.div
                  key={file}
                  initial={{ opacity: 0, x: 12 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.6 + i * 0.15 }}
                  className="flex items-center gap-3 py-1 text-grove-200"
                >
                  <span className="h-1.5 w-1.5 rounded-full bg-grove-400" />
                  <span className="text-grove-500">{t}</span>
                  <span className="flex-1">{file}</span>
                  {i === 0 ? <TextShimmer>{score}</TextShimmer> : <span className="text-grove-300">{score}</span>}
                </motion.div>
              ))}
            </div>
          </div>
        </motion.div>
      </motion.div>
    </section>
  );
}
