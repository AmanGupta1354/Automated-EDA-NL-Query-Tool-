import { AnimatePresence, motion } from "motion/react";
import { Outlet, useLocation } from "react-router-dom";
import ErrorBanner from "../components/shared/ErrorBanner";
import ExportButton from "../components/shared/ExportButton";
import ModelStatus from "../components/shared/ModelStatus";
import SheetPicker from "../components/upload/SheetPicker";
import ThreadField from "../fx/ThreadField";
import { EngineDock } from "./EngineDock";
import { NavSlider } from "./NavSlider";
import { UploadStage } from "./UploadStage";
import { useWorkspace } from "./WorkspaceContext";
import { Wordmark } from "./Wordmark";

/** Workspace shell: header with the page slider, then the current page. */
export default function WorkspaceLayout() {
  const { session, model, engine, ready } = useWorkspace();
  const location = useLocation();
  const hasDataset = Boolean(session.datasetId);

  let body;
  if (!hasDataset) body = <UploadStage />;
  else if (session.needsSheetSelection)
    body = <SheetPicker sheets={session.sheets} onSelect={session.pickSheet} loading={session.loading} />;
  else if (ready) body = <Outlet />;
  else body = null;

  return (
    <div className="grove-app grain relative min-h-screen">
      <div className="pointer-events-none fixed inset-0 opacity-50">
        <ThreadField intensity={0.35} pinchX={0.85} pinchY={0.35} />
      </div>
      <div className="eased-fade-down pointer-events-none fixed inset-x-0 bottom-0 h-1/2" />

      <header className="sticky top-0 z-30 border-b border-[var(--hairline)] bg-grove-975/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex items-center gap-6">
            <Wordmark />
            <NavSlider disabled={!ready} />
          </div>
          <div className="flex items-center gap-4">
            <ModelStatus
              status={model.status}
              backendDown={model.backendDown}
              engine={engine.engine}
              loading={engine.prompt?.phase === "loading"}
              onUseCloud={engine.backToCloud}
            />
            {hasDataset && (
              <>
                <span className="hidden max-w-40 truncate font-mono text-xs text-grove-300 lg:inline" title={session.filename}>
                  {session.filename}
                </span>
                {ready && <ExportButton onExport={session.exportCurrent} fileFormat={session.fileFormat} />}
                <button type="button" onClick={session.startNewSession} className="text-sm text-grove-400 hover:text-grove-100">
                  New dataset
                </button>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="relative mx-auto max-w-7xl px-6 pb-10 pt-6">
        {hasDataset && (
          <div className="mb-4">
            <ErrorBanner message={session.error} onDismiss={session.clearError} />
          </div>
        )}
        <AnimatePresence mode="wait">
          <motion.div
            key={ready ? location.pathname : hasDataset ? "sheets" : "upload"}
            initial={{ opacity: 0, y: 18, filter: "blur(8px)" }}
            animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
            exit={{ opacity: 0, y: -10, filter: "blur(6px)" }}
            transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
          >
            {body}
          </motion.div>
        </AnimatePresence>
      </main>
      <EngineDock />
    </div>
  );
}
