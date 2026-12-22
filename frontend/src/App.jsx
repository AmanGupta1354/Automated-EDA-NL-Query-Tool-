import { lazy, Suspense, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { BootLoader } from "./fx/BootLoader";
import { WorkspaceProvider } from "./workspace/WorkspaceContext";

// The landing page and each workspace page load on demand.
const Landing = lazy(() => import("./pages/Landing"));
const WorkspaceLayout = lazy(() => import("./workspace/WorkspaceLayout"));
const OverviewPage = lazy(() => import("./pages/OverviewPage"));
const GuidePage = lazy(() => import("./pages/GuidePage"));
const WorkbenchPage = lazy(() => import("./pages/WorkbenchPage"));

export default function App() {
  const [booted, setBooted] = useState(false);

  return (
    <>
      {!booted && <BootLoader onDone={() => setBooted(true)} />}
      <Suspense fallback={<div className="min-h-screen bg-grove-975" />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route
          path="/app"
          element={
            <WorkspaceProvider>
              <WorkspaceLayout />
            </WorkspaceProvider>
          }
        >
          <Route index element={<Navigate to="overview" replace />} />
          <Route path="overview" element={<OverviewPage />} />
          <Route path="guide" element={<GuidePage />} />
          <Route path="workbench" element={<WorkbenchPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </>
  );
}
