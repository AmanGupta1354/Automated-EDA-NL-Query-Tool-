import CleaningPanel from "./components/cleaning/CleaningPanel";
import EdaDashboard from "./components/eda/EdaDashboard";
import MlGuidePanel from "./components/guide/MlGuidePanel";
import NlQueryChat from "./components/query/NlQueryChat";
import ErrorBanner from "./components/shared/ErrorBanner";
import ExportButton from "./components/shared/ExportButton";
import ModelStatus from "./components/shared/ModelStatus";
import SheetPicker from "./components/upload/SheetPicker";
import UploadDropzone from "./components/upload/UploadDropzone";
import { useDatasetSession } from "./hooks/useDatasetSession";
import { useMlGuide } from "./hooks/useMlGuide";
import { useModelStatus } from "./hooks/useModelStatus";

const SECTIONS = [
  { id: "overview", label: "1. Overview" },
  { id: "guide", label: "2. ML Guide" },
  { id: "clean", label: "3. Clean" },
  { id: "ask", label: "4. Ask" },
];

function SectionNav() {
  return (
    <nav
      aria-label="Sections"
      className="sticky top-0 z-10 -mx-6 flex gap-1 border-b border-gray-200 bg-gray-50/95 px-6 py-2 backdrop-blur"
    >
      {SECTIONS.map((s) => (
        <a
          key={s.id}
          href={`#${s.id}`}
          className="rounded-md px-3 py-1 text-sm text-gray-600 hover:bg-white hover:text-gray-900"
        >
          {s.label}
        </a>
      ))}
    </nav>
  );
}

export default function App() {
  const session = useDatasetSession();
  const model = useModelStatus();

  const hasDataset = Boolean(session.datasetId);
  const showSheetPicker = hasDataset && session.needsSheetSelection;
  const showDashboard = hasDataset && !session.needsSheetSelection && session.eda;

  // Only analyze once a sheet is chosen; re-analyze when the data changes.
  const guide = useMlGuide(showDashboard ? session.datasetId : null, session.eda);
  const columns = session.eda?.missing_values.map((m) => m.column) ?? [];

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="border-b border-gray-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div>
            <h1 className="text-xl font-bold text-gray-900">Automated EDA</h1>
            <p className="text-xs text-gray-500">
              {session.filename ||
                "Upload a dataset: see what's in it, what to fix, and which model to try."}
            </p>
          </div>
          <div className="flex items-center gap-6">
            <ModelStatus
              status={model.status}
              backendDown={model.backendDown}
              warming={model.warming}
              warmupError={model.warmupError}
              onWarmup={model.warmup}
            />
            {hasDataset && (
              <div className="flex items-center gap-3">
                {showDashboard && (
                  <ExportButton onExport={session.exportCurrent} fileFormat={session.fileFormat} />
                )}
                <button
                  onClick={session.startNewSession}
                  className="text-sm font-medium text-gray-500 hover:text-gray-800"
                >
                  New dataset
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-5xl flex-col gap-6 px-6 pb-16">
        {showDashboard && <SectionNav />}
        <div className={showDashboard ? "" : "pt-8"}>
          <ErrorBanner message={session.error} onDismiss={session.clearError} />
        </div>

        {!hasDataset && (
          <UploadDropzone onFileSelected={session.upload} loading={session.loading} />
        )}

        {showSheetPicker && (
          <SheetPicker sheets={session.sheets} onSelect={session.pickSheet} loading={session.loading} />
        )}

        {showDashboard && (
          <>
            <div id="overview" className="scroll-mt-14">
              <EdaDashboard eda={session.eda} />
            </div>
            <div id="guide" className="scroll-mt-14">
              <MlGuidePanel
                guide={guide}
                columns={columns}
                modelReady={Boolean(model.status?.model_loaded)}
              />
            </div>
            <div id="clean" className="scroll-mt-14">
              <CleaningPanel
                datasetId={session.datasetId}
                eda={session.eda}
                onClean={session.clean}
                onStartOver={session.startOver}
                loading={session.loading}
              />
            </div>
            <div id="ask" className="scroll-mt-14">
              <NlQueryChat
                onQuery={session.query}
                modelLoaded={Boolean(model.status?.model_loaded)}
                onAnswered={model.refresh}
              />
            </div>
          </>
        )}
      </main>
    </div>
  );
}
