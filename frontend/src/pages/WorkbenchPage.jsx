import { motion } from "motion/react";
import CleaningPanel from "../components/cleaning/CleaningPanel";
import NlQueryChat from "../components/query/NlQueryChat";
import { PageHeader } from "../workspace/PageHeader";
import { useWorkspace } from "../workspace/WorkspaceContext";

export default function WorkbenchPage() {
  const { session, model } = useWorkspace();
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
        description="Each column with gaps gets a suggested method and the reason; nothing changes until you confirm. The chat answers questions about this data and about ML."
      />
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        <motion.div {...enter(0.1)}>
          <CleaningPanel
            datasetId={session.datasetId}
            eda={session.eda}
            onClean={session.clean}
            onStartOver={session.startOver}
            loading={session.loading}
          />
        </motion.div>
        <motion.div {...enter(0.2)} className="xl:sticky xl:top-24">
          <NlQueryChat onQuery={session.query} modelLoaded={Boolean(model.status?.model_loaded)} onAnswered={model.refresh} />
        </motion.div>
      </div>
    </>
  );
}
