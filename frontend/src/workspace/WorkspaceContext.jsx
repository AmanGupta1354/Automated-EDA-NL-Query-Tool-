import { createContext, useContext } from "react";
import { useDatasetSession } from "../hooks/useDatasetSession";
import { useEngine } from "../hooks/useEngine";
import { useMlGuide } from "../hooks/useMlGuide";
import { useModelStatus } from "../hooks/useModelStatus";

/**
 * One dataset session, model status, answering engine and ML Guide shared
 * by every workspace page, so moving between Overview / ML Guide /
 * Clean & Ask keeps the data and the engine choice.
 */
const WorkspaceContext = createContext(null);

export function WorkspaceProvider({ children }) {
  const session = useDatasetSession();
  const model = useModelStatus();
  const engine = useEngine({ onStatus: model.setStatus });
  const ready = Boolean(session.datasetId && !session.needsSheetSelection && session.eda);
  const guide = useMlGuide(ready ? session.datasetId : null, session.eda, engine.run);
  const columns = session.eda?.missing_values.map((m) => m.column) ?? [];

  return (
    <WorkspaceContext.Provider value={{ session, model, engine, guide, columns, ready }}>
      {children}
    </WorkspaceContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useWorkspace() {
  return useContext(WorkspaceContext);
}
