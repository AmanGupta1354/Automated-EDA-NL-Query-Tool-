import { motion } from "motion/react";
import MlGuidePanel from "../components/guide/MlGuidePanel";
import { PageHeader } from "../workspace/PageHeader";
import { useWorkspace } from "../workspace/WorkspaceContext";

export default function GuidePage() {
  const { guide, columns, model } = useWorkspace();
  return (
    <>
      <PageHeader
        eyebrow="02 / ML GUIDE"
        title="From data to a"
        accent="first model"
        description="Pick the column to predict, then go through the tabs in order."
        next={{ to: "/app/workbench", label: "Clean it and ask questions" }}
      />
      <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.15, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}>
        <MlGuidePanel guide={guide} columns={columns} modelReady={Boolean(model.status?.model_loaded)} />
      </motion.div>
    </>
  );
}
