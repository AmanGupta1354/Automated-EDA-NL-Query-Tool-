import { AnimatePresence, motion } from "motion/react";
import { useCallback, useRef, useState } from "react";
import { ScrambleText } from "../fx/text";
import { Mascot } from "../mascot/Mascot";
import { SheetIcon } from "../mascot/SheetIcon";
import { SpeechBubble } from "../mascot/SpeechBubble";
import { useWorkspace } from "./WorkspaceContext";

/**
 * The first thing in the workspace: an animated drop zone, and Sprout
 * explaining the house rules for the current state:
 *   1. the local model must be awake before a file goes in,
 *   2. one .csv or .xlsx file at a time,
 *   3. results open as soon as the file is read.
 * If Ollama itself is missing, upload still works: the overview, ML Guide
 * and cleaning don't need the model, only the chat does.
 */
const ACCEPTED = [".csv", ".xlsx"];

function stateOf(model, loading) {
  const { status, backendDown, warming } = model;
  if (loading) return "uploading";
  if (backendDown) return "backend-down";
  if (!status) return "checking";
  if (!status.ollama_running || !status.model_installed) return "no-ollama";
  if (warming) return "warming";
  if (!status.model_loaded) return "sleeping";
  return "ready";
}

const LINES = {
  "backend-down": "I can't reach the Grove backend. Start it (uvicorn on port 8000), then refresh this page.",
  checking: "One second, checking whether the model is awake...",
  "no-ollama": "Ollama isn't running, so I can't answer chat questions yet. You can still drop a file: the overview, ML Guide and cleaning work without it.",
  sleeping: "Rule one: the model has to be awake before a file goes in. Press the button and I'll wait.",
  warming: "Waking the model up. This takes about 15 seconds the first time.",
  ready: "The model's awake. Now drop one CSV or Excel file, and I'll show you the results right away.",
  uploading: "Reading your file...",
};

const RULES = [
  ["Wake the model", "Questions are answered by a local model. Loading it first means no wait later."],
  ["Add one file", ".csv or .xlsx. One at a time; to switch, start a new dataset."],
  ["See the results", "The overview opens as soon as the file is read. Then the ML Guide, cleaning and chat."],
];

export function UploadStage() {
  const { session, model } = useWorkspace();
  const [over, setOver] = useState(false);
  const [localError, setLocalError] = useState(null);
  const inputRef = useRef(null);
  const state = stateOf(model, session.loading);
  const locked = ["sleeping", "warming", "checking", "backend-down"].includes(state);
  const step = state === "ready" || state === "no-ollama" ? 1 : state === "uploading" ? 2 : 0;

  const handleFile = useCallback(
    (file) => {
      if (!file || locked) return;
      if (!ACCEPTED.some((ext) => file.name.toLowerCase().endsWith(ext))) {
        setLocalError("Only .csv and .xlsx files are supported.");
        return;
      }
      setLocalError(null);
      session.upload(file);
    },
    [locked, session]
  );

  return (
    <div className="mx-auto flex max-w-5xl flex-col items-center gap-10 py-6">
      <div className="text-center">
        <p className="font-mono text-xs tracking-[0.3em] text-grove-400">NEW DATASET</p>
        <h1 className="mt-2 text-4xl font-medium text-grove-100">
          Plant a <span className="font-serif italic text-grove-200">dataset</span>
        </h1>
      </div>

      {/* drop zone */}
      <motion.div
        role="button"
        tabIndex={locked ? -1 : 0}
        aria-disabled={locked}
        aria-label={locked ? "Upload locked until the model is ready" : "Upload a CSV or XLSX file"}
        onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !locked && inputRef.current?.click()}
        onClick={() => !locked && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          if (!locked) setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          handleFile(e.dataTransfer.files?.[0]);
        }}
        animate={{ scale: over ? 1.02 : 1 }}
        className={`relative w-full max-w-2xl rounded-3xl p-[1.5px] ${locked ? "cursor-not-allowed" : "cursor-pointer"}`}
      >
        {/* rotating eased ring */}
        <div className="absolute inset-0 overflow-hidden rounded-3xl" aria-hidden="true">
          <div
            className="absolute -inset-[60%]"
            style={{
              background:
                "conic-gradient(from 0deg, rgba(116,228,187,0) 0%, rgba(116,228,187,0.05) 20%, rgba(116,228,187,0.35) 34%, #B6F4DB 40%, rgba(116,228,187,0.35) 46%, rgba(116,228,187,0.05) 60%, rgba(116,228,187,0) 100%)",
              animation: `spin-slow ${over ? 1.6 : 6}s linear infinite`,
              opacity: locked ? 0.25 : 1,
            }}
          />
        </div>
        <div className="relative overflow-hidden rounded-[22px] bg-grove-950/95 px-8 py-14">
          {/* grid + scan line */}
          <div
            className="pointer-events-none absolute inset-0 opacity-40"
            style={{
              backgroundImage:
                "linear-gradient(rgba(116,228,187,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(116,228,187,0.06) 1px, transparent 1px)",
              backgroundSize: "32px 32px",
              maskImage: "radial-gradient(closest-side, black 40%, transparent 100%)",
            }}
          />
          {!locked && (
            <motion.div
              className="pointer-events-none absolute inset-x-0 h-24"
              style={{ background: "linear-gradient(to bottom, rgba(116,228,187,0), rgba(116,228,187,0.09), rgba(116,228,187,0))" }}
              animate={{ top: ["-20%", "110%"] }}
              transition={{ duration: over ? 1.1 : 3.2, repeat: Infinity, ease: "linear" }}
            />
          )}
          <div className="relative flex flex-col items-center gap-4 text-center">
            <motion.div
              animate={over ? { y: -10, rotate: -6, scale: 1.15 } : { y: [0, -8, 0], rotate: 0, scale: 1 }}
              transition={over ? { type: "spring", stiffness: 300, damping: 15 } : { duration: 3, repeat: Infinity, ease: "easeInOut" }}
              style={{ filter: locked ? "grayscale(0.8) opacity(0.4)" : "drop-shadow(0 0 18px rgba(116,228,187,0.55))" }}
            >
              <SheetIcon size={64} />
            </motion.div>
            <p className="font-mono text-lg text-grove-100">
              {state === "uploading" ? (
                <ScrambleText text="READING FILE" speed={45} />
              ) : locked ? (
                "Locked until the model is awake"
              ) : over ? (
                "Release to plant it"
              ) : (
                "Drop your CSV or XLSX here"
              )}
            </p>
            <p className="text-sm text-grove-400">{locked ? "Rule one, see below." : "or click to browse. One file at a time."}</p>
          </div>
          <input
            ref={inputRef}
            type="file"
            accept=".csv,.xlsx"
            className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])}
          />
        </div>
      </motion.div>
      {localError && <p className="-mt-6 text-sm text-tangerine-400">{localError}</p>}

      {/* Sprout and the rules */}
      <div className="grid w-full max-w-4xl grid-cols-1 items-end gap-8 md:grid-cols-[auto_1fr]">
        <div className="flex items-end gap-2">
          <Mascot pose={state === "sleeping" ? "point" : state === "ready" ? "cheer" : "idle"} size={120} />
          <div className="mb-16 w-[280px]">
            <SpeechBubble text={LINES[state]} tail="left">
              {(state === "sleeping" || state === "warming") && (
                <button
                  type="button"
                  onClick={model.warmup}
                  disabled={model.warming}
                  className="rounded-full bg-grove-700 px-4 py-1.5 text-sm font-semibold text-grove-100 hover:bg-grove-600 disabled:opacity-60"
                >
                  {model.warming ? "Starting..." : "Start the model"}
                </button>
              )}
            </SpeechBubble>
          </div>
        </div>

        <ol className="glass flex flex-col gap-0 rounded-2xl p-2">
          {RULES.map(([title, body], i) => {
            const done = i < step;
            const current = i === step;
            return (
              <li key={title} className="relative flex gap-4 rounded-xl px-4 py-3">
                {current && (
                  <motion.span layoutId="rule-now" className="absolute inset-0 rounded-xl bg-grove-700/25 ring-1 ring-grove-400/30" />
                )}
                <span
                  className={`relative flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-mono text-xs ${
                    done ? "bg-grove-300 text-grove-950" : current ? "border border-grove-300 text-grove-200" : "border border-[var(--hairline-strong)] text-grove-500"
                  }`}
                >
                  {done ? "\u2713" : i + 1}
                </span>
                <div className="relative">
                  <p className={`text-sm font-medium ${current || done ? "text-grove-100" : "text-grove-500"}`}>{title}</p>
                  <p className="text-xs text-grove-400">{body}</p>
                </div>
              </li>
            );
          })}
        </ol>
      </div>

      <AnimatePresence>
        {session.error && (
          <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="text-sm text-tangerine-400">
            {session.error}
          </motion.p>
        )}
      </AnimatePresence>
    </div>
  );
}
