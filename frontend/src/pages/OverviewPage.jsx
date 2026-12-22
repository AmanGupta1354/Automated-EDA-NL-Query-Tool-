import { motion } from "motion/react";
import EdaDashboard from "../components/eda/EdaDashboard";
import { PageHeader } from "../workspace/PageHeader";
import { useWorkspace } from "../workspace/WorkspaceContext";

export default function OverviewPage() {
  const { session } = useWorkspace();
  const { eda } = session;
  return (
    <>
      <PageHeader
        eyebrow="01 / OVERVIEW"
        title="What's in"
        accent={session.filename}
        description={`${eda.shape.rows.toLocaleString()} rows and ${eda.shape.columns} columns. Types, gaps, distributions and correlations at a glance.`}
        next={{ to: "/app/guide", label: "What should I do with it?" }}
      />
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.15, duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
        className="glass rounded-2xl p-6"
      >
        <EdaDashboard eda={eda} />
      </motion.div>
    </>
  );
}
