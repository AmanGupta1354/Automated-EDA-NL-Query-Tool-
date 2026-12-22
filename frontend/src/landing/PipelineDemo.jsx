import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Mascot } from "../mascot/Mascot";
import { SheetIcon } from "../mascot/SheetIcon";
import { SpeechBubble } from "../mascot/SpeechBubble";
import { GrowCanvas } from "./GrowCanvas";
import { PIPELINE } from "./pipeline";

/**
 * The interactive run. Pixel holds out a spreadsheet; the visitor drags it
 * onto the first node. A puff of smoke, a neural network builds itself along the
 * pipeline, and each step lights up with its result. Then Pixel jumps and
 * invites the visitor to do the same with their own data.
 */
const STEP_MS = 900;

// Node positions on the board, as fractions (x, y): a gentle wave left to right.
const NODES = PIPELINE.map((_, i) => [0.07 + i * 0.143, i % 2 === 0 ? 0.42 : 0.62]);

function curve(a, b) {
  const mx = (a[0] + b[0]) / 2;
  return `M${a[0] * 1000} ${a[1] * 420} C${mx * 1000} ${a[1] * 420} ${mx * 1000} ${b[1] * 420} ${b[0] * 1000} ${b[1] * 420}`;
}

export function PipelineDemo() {
  const [phase, setPhase] = useState("await"); // await | running | done
  const [active, setActive] = useState(0);
  const [runKey, setRunKey] = useState(0);
  const [hovering, setHovering] = useState(false);
  const startRef = useRef(null);
  const nodes = useMemo(() => NODES, []);

  const start = useCallback(() => {
    setPhase("running");
    setActive(1);
    setRunKey((k) => k + 1);
  }, []);

  useEffect(() => {
    if (phase !== "running") return undefined;
    if (active >= PIPELINE.length) {
      const id = setTimeout(() => setPhase("done"), 500);
      return () => clearTimeout(id);
    }
    const id = setTimeout(() => setActive((a) => a + 1), STEP_MS);
    return () => clearTimeout(id);
  }, [phase, active]);

  const overStart = (point) => {
    const r = startRef.current?.getBoundingClientRect();
    if (!r) return false;
    const pad = 40;
    const x = point.x - window.scrollX;
    const y = point.y - window.scrollY;
    return x > r.left - pad && x < r.right + pad && y > r.top - pad && y < r.bottom + pad;
  };

  const replay = () => {
    setPhase("await");
    setActive(0);
  };

  const bubble =
    phase === "await"
      ? "Take this. Drop it on the start of the pipeline to see how it works."
      : phase === "running"
        ? PIPELINE[Math.min(active, PIPELINE.length - 1)].label + "..."
        : "That's the whole run. Let's do the same for your data!";

  return (
    <section id="pipeline" className="relative px-6 py-28">
      <div className="mx-auto max-w-7xl">
        <p className="font-mono text-xs tracking-[0.3em] text-grove-400">TRY IT</p>
        <h2 className="mt-3 max-w-2xl text-[clamp(2rem,4vw,3.25rem)] font-medium leading-tight text-white">
          Drop a file. <span className="font-serif italic text-grove-200">Watch it become</span> a model.
        </h2>

        <div className="mt-14 grid grid-cols-1 items-center gap-6 lg:grid-cols-[260px_1fr]">
          {/* Pixel and the speech bubble */}
          <div className="relative flex flex-col items-center gap-2 lg:items-start">
            <div className="min-h-[124px] w-[280px]">
              <SpeechBubble text={bubble} tail="bottom">
                {phase === "done" && (
                  <div className="flex items-center gap-3">
                    <Link
                      to="/app"
                      className="whitespace-nowrap rounded-full bg-grove-700 px-4 py-1.5 text-sm font-semibold text-white hover:bg-grove-600"
                    >
                      Open the workspace
                    </Link>
                    <button type="button" onClick={replay} className="text-xs font-medium text-grove-700 underline">
                      Replay
                    </button>
                  </div>
                )}
              </SpeechBubble>
            </div>
            <Mascot pose={phase === "await" ? "offer" : phase === "done" ? "cheer" : "point"} jump={phase === "done" ? 1 : 0} size={150}>
              {phase === "await" && (
                <motion.div
                  drag
                  dragSnapToOrigin
                  dragElastic={0.2}
                  whileDrag={{ scale: 1.15, rotate: -8, zIndex: 50 }}
                  whileHover={{ scale: 1.08 }}
                  onDrag={(_, info) => setHovering(overStart(info.point))}
                  onDragEnd={(_, info) => {
                    setHovering(false);
                    if (overStart(info.point)) start();
                  }}
                  className="relative z-20 cursor-grab touch-none active:cursor-grabbing"
                  style={{ filter: "drop-shadow(0 0 14px rgba(116,228,187,0.6))" }}
                  aria-label="Spreadsheet: drag onto the first pipeline step"
                >
                  <SheetIcon size={40} />
                </motion.div>
              )}
            </Mascot>
            {phase === "await" && (
              <button type="button" onClick={start} className="font-mono text-[11px] text-grove-500 underline hover:text-grove-200">
                or run it for me
              </button>
            )}
          </div>

          {/* The board */}
          <div className="glass relative h-[420px] overflow-hidden rounded-2xl">
            <GrowCanvas nodes={nodes} active={phase === "await" ? 0 : active} runKey={runKey} />
            <svg viewBox="0 0 1000 420" preserveAspectRatio="none" className="absolute inset-0 h-full w-full" aria-hidden="true">
              {nodes.slice(1).map((n, i) => {
                const on = phase !== "await" && i + 1 < active;
                return (
                  <g key={i}>
                    <path d={curve(nodes[i], n)} stroke="rgba(116,228,187,0.14)" strokeWidth="1.5" fill="none" vectorEffect="non-scaling-stroke" />
                    {on && (
                      <path
                        d={curve(nodes[i], n)}
                        stroke="#74E4BB"
                        strokeWidth="1.5"
                        fill="none"
                        strokeDasharray="6 10"
                        vectorEffect="non-scaling-stroke"
                        style={{ animation: "dash-flow 0.8s linear infinite", filter: "drop-shadow(0 0 4px #35C796)" }}
                      />
                    )}
                  </g>
                );
              })}
            </svg>

            {/* step buttons sitting on the lines */}
            {PIPELINE.map((step, i) => {
              const [x, y] = nodes[i];
              const done = phase !== "await" && i < active;
              const current = phase === "running" && i === active - 1;
              const isStart = i === 0;
              return (
                <div
                  key={step.id}
                  className="absolute -translate-x-1/2 -translate-y-1/2"
                  style={{ left: `${x * 100}%`, top: `${y * 100}%` }}
                >
                  <motion.div
                    ref={isStart ? startRef : undefined}
                    animate={{
                      scale: isStart && hovering ? 1.15 : current ? 1.08 : 1,
                      boxShadow: done ? "0 0 22px rgba(116,228,187,0.55)" : "0 0 0 rgba(0,0,0,0)",
                    }}
                    className={`relative flex items-center gap-2 whitespace-nowrap rounded-full border px-3 py-1.5 text-xs font-medium ${
                      done ? "border-grove-300 bg-grove-300 text-grove-950" : "border-[var(--hairline-strong)] bg-grove-900/90 text-grove-200"
                    }`}
                  >
                    {isStart && phase === "await" && (
                      <span className="absolute inset-0 -z-10 animate-ping rounded-full border border-grove-300/60" />
                    )}
                    <span className="font-mono text-[10px] opacity-70">{String(i + 1).padStart(2, "0")}</span>
                    {isStart && phase === "await" ? "Drop here" : step.label}
                  </motion.div>
                  <AnimatePresence>
                    {done && (
                      <motion.p
                        initial={{ opacity: 0, y: -4 }}
                        animate={{ opacity: 1, y: 0 }}
                        className={`absolute w-44 font-mono text-[10px] text-grove-200 ${
                          y > 0.5 || isStart ? "top-10" : "bottom-10"
                        } ${
                          isStart ? "left-0 text-left" : i === PIPELINE.length - 1 ? "right-0 text-right" : "left-1/2 -translate-x-1/2 text-center"
                        }`}
                      >
                        {step.result}
                      </motion.p>
                    )}
                  </AnimatePresence>
                  {isStart && phase !== "await" && (
                    <motion.div initial={{ scale: 0.4, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="absolute -top-14 left-1/2 -translate-x-1/2">
                      <SheetIcon size={30} />
                    </motion.div>
                  )}
                </div>
              );
            })}

            <div className="absolute bottom-3 left-4 font-mono text-[11px] text-grove-500">
              {phase === "await" ? "idle / waiting for a file" : phase === "running" ? `running / step ${Math.min(active, PIPELINE.length)} of ${PIPELINE.length}` : "done / all 7 steps"}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
