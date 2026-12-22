import { motion, useScroll, useSpring } from "motion/react";
import { Link } from "react-router-dom";
import { Hero } from "../landing/Hero";
import { PipelineDemo } from "../landing/PipelineDemo";
import { Story } from "../landing/Story";
import { Wordmark } from "../workspace/Wordmark";

function TopBar() {
  const { scrollYProgress } = useScroll();
  const progress = useSpring(scrollYProgress, { stiffness: 120, damping: 24 });
  return (
    <header className="fixed inset-x-0 top-0 z-40">
      <div className="mx-auto mt-4 flex max-w-7xl items-center justify-between px-6">
        <Wordmark />
        <nav aria-label="Landing" className="glass hidden items-center gap-1 rounded-full px-2 py-1.5 text-sm text-grove-200 md:flex">
          <a href="#story" className="rounded-full px-3 py-1 hover:text-white">How it works</a>
          <a href="#pipeline" className="rounded-full px-3 py-1 hover:text-white">Try it</a>
        </nav>
        <Link to="/app" className="rounded-full border border-grove-400/50 px-4 py-2 text-sm text-grove-100 transition hover:border-grove-300 hover:bg-grove-300 hover:text-grove-950">
          Open workspace
        </Link>
      </div>
      <motion.div style={{ scaleX: progress }} className="mt-4 h-px origin-left bg-grove-300 shadow-[0_0_8px_#35C796]" />
    </header>
  );
}

export default function Landing() {
  return (
    <div className="grain relative overflow-x-clip">
      <TopBar />
      <main>
        <Hero />
        <Story />
        <PipelineDemo />
      </main>
      <footer className="border-t border-[var(--hairline)] px-6 py-10">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 font-mono text-xs text-grove-500">
          <Wordmark small />
          <span>FastAPI / pandas / scikit-learn / LangChain, cloud model with a local fallback</span>
        </div>
      </footer>
    </div>
  );
}
