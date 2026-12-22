import { motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

/**
 * PipelineFlow: the hero card's animation. A table of cells is read,
 * its gaps are filled, rows stream through the prep steps, and four
 * model types race; the best one lights up. Then it loops.
 *
 * Phases: 0 read, 1 clean, 2 prep, 3 train, 4 pick.
 */
const PHASE_MS = [1600, 1700, 2300, 2000, 2600];
const COLS = 6;
const ROWS = 9;
const CELL_W = 18;
const CELL_H = 12;
const GAP = 6;
const TABLE_X = 24;
const TABLE_Y = 52;
const MISSING = new Set(["1-2", "3-4", "4-1", "6-3", "7-5", "2-0"]);

const STEPS = [
  { label: "clean", y: 92 },
  { label: "encode", y: 152 },
  { label: "scale", y: 212 },
];
const STEP_X = 214;

const MODELS = [
  { label: "linear", score: 0.62 },
  { label: "tree", score: 0.55 },
  { label: "forest", score: 0.84 },
  { label: "boosting", score: 0.77 },
];
const MODEL_X = 330;
const MODEL_Y = 78;
const MODEL_GAP = 46;
const BAR_W = 150;
const BEST = MODELS.reduce((b, m, i) => (m.score > MODELS[b].score ? i : b), 0);

const TABLE_RIGHT = TABLE_X + COLS * (CELL_W + GAP) - GAP;
const PARTICLES = Array.from({ length: 12 }, (_, i) => ({
  row: (i * 5) % ROWS,
  step: i % STEPS.length,
  model: i % MODELS.length,
  delay: (i % 6) * 0.28,
}));

function rowY(r) {
  return TABLE_Y + r * (CELL_H + GAP) + CELL_H / 2;
}

export function PipelineFlow() {
  const reduce = useReducedMotion();
  const [phase, setPhase] = useState(reduce ? 4 : 0);

  useEffect(() => {
    if (reduce) return undefined;
    const id = setTimeout(() => setPhase((p) => (p + 1) % PHASE_MS.length), PHASE_MS[phase]);
    return () => clearTimeout(id);
  }, [phase, reduce]);

  return (
    <svg viewBox="0 0 500 300" className="h-auto w-full" role="img" aria-label="A table is cleaned, prepared and used to train four model types; the best one is picked">
      {/* column header */}
      <text x={TABLE_X} y={36} className="fill-grove-500 font-mono text-[10px]">your table</text>
      <text x={STEP_X - 28} y={36} className="fill-grove-500 font-mono text-[10px]">prep</text>
      <text x={MODEL_X} y={36} className="fill-grove-500 font-mono text-[10px]">models, cross-validated</text>

      {/* table: a row scan line while reading, missing cells turn filled on clean */}
      {Array.from({ length: ROWS }, (_, r) =>
        Array.from({ length: COLS }, (_, c) => {
          const key = `${r}-${c}`;
          const missing = MISSING.has(key);
          const fixed = phase >= 1;
          return (
            <motion.rect
              key={key}
              x={TABLE_X + c * (CELL_W + GAP)}
              y={TABLE_Y + r * (CELL_H + GAP)}
              width={CELL_W}
              height={CELL_H}
              rx={2}
              initial={false}
              animate={{
                fill: missing && !fixed ? "rgba(242,140,40,0)" : missing ? "#F28C28" : "#14775A",
                stroke: missing ? "#F28C28" : "#1D9C76",
                opacity: phase === 0 ? [0.25, 1] : 1,
              }}
              transition={{ duration: 0.4, delay: phase === 0 ? r * 0.12 : missing ? 0.15 : 0 }}
              strokeWidth={1}
              strokeDasharray={missing && !fixed ? "3 2" : undefined}
            />
          );
        }),
      )}
      {phase === 0 && !reduce && (
        <motion.rect
          x={TABLE_X - 6}
          width={TABLE_RIGHT - TABLE_X + 12}
          height={2}
          fill="#74E4BB"
          initial={{ y: TABLE_Y - 4, opacity: 0.9 }}
          animate={{ y: rowY(ROWS - 1) + 10, opacity: 0.2 }}
          transition={{ duration: 1.4, ease: "linear" }}
        />
      )}

      {/* links from table to steps to models */}
      {STEPS.map((s) => (
        <g key={s.label}>
          <path d={`M${TABLE_RIGHT + 6} ${s.y} C ${TABLE_RIGHT + 30} ${s.y}, ${STEP_X - 60} ${s.y}, ${STEP_X - 34} ${s.y}`} stroke="#1D4F3E" strokeWidth={1} fill="none" />
          {MODELS.map((m, i) => (
            <path
              key={m.label}
              d={`M${STEP_X + 34} ${s.y} C ${STEP_X + 60} ${s.y}, ${MODEL_X - 40} ${MODEL_Y + i * MODEL_GAP}, ${MODEL_X - 6} ${MODEL_Y + i * MODEL_GAP}`}
              stroke="#1D4F3E"
              strokeWidth={0.8}
              fill="none"
            />
          ))}
        </g>
      ))}

      {/* prep steps light up one after another during prep */}
      {STEPS.map((s, i) => {
        const on = phase >= 2;
        return (
          <g key={s.label}>
            <motion.rect
              x={STEP_X - 34}
              y={s.y - 12}
              width={68}
              height={24}
              rx={12}
              initial={false}
              animate={{ fill: on ? "#0F3D2F" : "#081A14", stroke: on ? "#74E4BB" : "#1D4F3E" }}
              transition={{ delay: on ? i * 0.35 : 0, duration: 0.35 }}
              strokeWidth={1}
            />
            <motion.text
              x={STEP_X}
              y={s.y + 4}
              textAnchor="middle"
              className="font-mono text-[10px]"
              initial={false}
              animate={{ fill: on ? "#B6F4DB" : "#3F7A64" }}
              transition={{ delay: on ? i * 0.35 : 0 }}
            >
              {s.label}
            </motion.text>
          </g>
        );
      })}

      {/* rows streaming through the steps into the models */}
      {phase === 2 &&
        !reduce &&
        PARTICLES.map((p, i) => {
          const sy = STEPS[p.step].y;
          const my = MODEL_Y + p.model * MODEL_GAP;
          return (
            <motion.circle
              key={i}
              r={2.6}
              fill={i % 4 === 0 ? "#F28C28" : "#74E4BB"}
              initial={{ cx: TABLE_RIGHT + 6, cy: rowY(p.row), opacity: 0 }}
              animate={{
                cx: [TABLE_RIGHT + 6, STEP_X - 34, STEP_X + 34, MODEL_X - 6],
                cy: [rowY(p.row), sy, sy, my],
                opacity: [0, 1, 1, 0],
              }}
              transition={{ duration: 1.5, delay: p.delay, ease: "easeInOut", times: [0, 0.4, 0.6, 1] }}
            />
          );
        })}

      {/* model bars race, then the best is picked */}
      {MODELS.map((m, i) => {
        const y = MODEL_Y + i * MODEL_GAP;
        const trained = phase >= 3;
        const best = phase === 4 && i === BEST;
        return (
          <g key={m.label}>
            <text x={MODEL_X} y={y - 8} className="font-mono text-[10px]" fill={best ? "#F28C28" : "#7FB8A2"}>
              {m.label}
            </text>
            <rect x={MODEL_X} y={y - 3} width={BAR_W} height={6} rx={3} fill="#0B261D" />
            <motion.rect
              x={MODEL_X}
              y={y - 3}
              height={6}
              rx={3}
              initial={false}
              animate={{ width: trained ? BAR_W * m.score : 0, fill: best ? "#F28C28" : "#35C796" }}
              transition={{ duration: trained ? 1.2 : 0.3, delay: trained && phase === 3 ? i * 0.12 : 0, ease: "easeOut" }}
            />
            {best && (
              <motion.text
                x={MODEL_X + BAR_W + 8}
                y={y + 3}
                className="font-mono text-[10px]"
                fill="#F28C28"
                initial={{ opacity: 0, x: MODEL_X + BAR_W }}
                animate={{ opacity: 1, x: MODEL_X + BAR_W + 8 }}
              >
                best
              </motion.text>
            )}
          </g>
        );
      })}

      {/* status line */}
      <text x={TABLE_X} y={286} className="fill-grove-400 font-mono text-[10px]">
        {["reading rows…", "filling gaps…", "encoding and scaling…", "training with 5-fold CV…", "picked the best model"][phase]}
      </text>
    </svg>
  );
}
