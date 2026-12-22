import { AnimatePresence, motion } from "motion/react";
import { Mascot } from "../mascot/Mascot";
import { useWorkspace } from "./WorkspaceContext";

/**
 * Pixel, docked at the right edge, when the cloud model fails:
 *   ask      "the cloud model failed, switch to the local one?"  Yes / No
 *   loading  a small side loader while the local model loads
 *   done     "done", then the answer appears where it was asked
 *   error    the local model could not be loaded either
 */
const LINES = {
  ask: (reason) =>
    `The cloud model failed. ${reason} Should I switch to the local model on this computer? It is private, but slower, and takes a moment to load.`,
  loading: () => "Loading the local model. The first time can take up to a minute.",
  done: () => "Done! The local model is ready. Your answer is on its way.",
  error: (_, message) => `I couldn't load the local model either. ${message}`,
};

function SideLoader() {
  return (
    <div className="flex items-center gap-3" role="progressbar" aria-label="Loading the local model">
      <div className="relative h-9 w-9">
        <motion.span
          className="absolute inset-0 rounded-full border-2 border-grove-700 border-t-grove-300"
          animate={{ rotate: 360 }}
          transition={{ duration: 0.9, repeat: Infinity, ease: "linear" }}
        />
        <motion.span
          className="absolute inset-2 rounded-full bg-grove-300/30"
          animate={{ scale: [0.6, 1, 0.6], opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 1.4, repeat: Infinity, ease: "easeInOut" }}
        />
      </div>
      <div className="h-1 w-28 overflow-hidden rounded-full bg-grove-800">
        <motion.span
          className="block h-full w-1/3 rounded-full bg-gradient-to-r from-transparent via-grove-300 to-transparent"
          animate={{ x: ["-100%", "300%"] }}
          transition={{ duration: 1.3, repeat: Infinity, ease: "easeInOut" }}
        />
      </div>
    </div>
  );
}

export function EngineDock() {
  const { engine } = useWorkspace();
  const { prompt, answer, dismiss } = engine;
  const phase = prompt?.phase;

  return (
    <AnimatePresence>
      {prompt && (
        <motion.aside
          key="engine-dock"
          initial={{ x: 380, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: 380, opacity: 0 }}
          transition={{ type: "spring", stiffness: 260, damping: 28 }}
          className="fixed bottom-6 right-6 z-50 flex w-[360px] items-end gap-2"
          aria-live="assertive"
        >
          <div className="glass-strong flex-1 rounded-2xl p-4 shadow-2xl">
            <AnimatePresence mode="wait">
              <motion.p
                key={phase}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="text-sm leading-relaxed text-grove-100"
              >
                {LINES[phase](prompt.reason ?? "", prompt.message ?? "")}
              </motion.p>
            </AnimatePresence>

            <div className="mt-3">
              {phase === "ask" && (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => answer(true)}
                    className="rounded-full bg-grove-300 px-4 py-1.5 text-sm font-semibold text-grove-950 hover:bg-grove-200"
                  >
                    Yes, switch
                  </button>
                  <button
                    type="button"
                    onClick={() => answer(false)}
                    className="rounded-full border border-grove-400/40 px-4 py-1.5 text-sm text-grove-200 hover:border-grove-300"
                  >
                    No
                  </button>
                </div>
              )}
              {phase === "loading" && <SideLoader />}
              {phase === "error" && (
                <button type="button" onClick={dismiss} className="text-sm text-grove-300 underline hover:text-grove-100">
                  Close
                </button>
              )}
            </div>
          </div>
          <Mascot
            pose={phase === "done" ? "cheer" : "idle"}
            jump={phase === "done" ? 1 : 0}
            size={84}
          />
        </motion.aside>
      )}
    </AnimatePresence>
  );
}
