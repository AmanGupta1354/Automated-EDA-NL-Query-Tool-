import { motion } from "motion/react";
import CleaningPanel from "../components/cleaning/CleaningPanel";
import NlQueryChat from "../components/query/NlQueryChat";
import { PageHeader } from "../workspace/PageHeader";
import { useWorkspace } from "../workspace/WorkspaceContext";

export default function WorkbenchPage() {
  const { session, model, engine } = useWorkspace();
  const enter = (delay) => ({
    initial: { opacity: 0, y: 24 },
    animate: { opacity: 1, y: 0 },
    transition: { delay, duration: 0.6, ease: [0.16, 1, 0.3, 1] },
  });
  return (
    <>
      <PageHeader
        eyebrow="03 / CLEAN & ASK"
        title="Fix it, then"
        accent="ask it"
        description="Use a suggested fix per column, then ask questions. Nothing changes until you confirm."
      />
      <div className="grid grid-cols-1 gap-6 xl:h-[calc(100vh-16rem)] xl:min-h-[34rem] xl:grid-cols-2">
        <motion.div {...enter(0.1)} className="xl:min-h-0">
          <CleaningPanel
            datasetId={session.datasetId}
            eda={session.eda}
            onClean={session.clean}
            onStartOver={session.startOver}
            loading={session.loading}
          />
        </motion.div>
        <motion.div {...enter(0.2)} className="xl:min-h-0">
          <NlQueryChat
            onQuery={(question) => engine.run((eng) => session.query(question, eng))}
            engine={engine.engine}
            waitingForChoice={engine.prompt?.phase === "ask" || engine.prompt?.phase === "loading"}
            onAnswered={model.refresh}
          />
        </motion.div>
      </div>
    </>
  );
}
