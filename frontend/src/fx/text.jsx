import { motion } from "motion/react";
import { useEffect } from "react";
import { useScramble } from "./hooks";

/* Text primitives in the spirit of motion-primitives, built on motion/react. */

export function ScrambleText({ text, start = true, speed, className = "", caret = true, onDone }) {
  const { output, done } = useScramble(text, { start, speed });
  useEffect(() => {
    if (done) onDone?.();
  }, [done, onDone]);
  return (
    <span className={className} aria-label={text}>
      <span aria-hidden="true">{output}</span>
      {caret && !done && <span className="caret" aria-hidden="true" />}
    </span>
  );
}

export function GlitchText({ text, as: Tag = "span", burst = false, className = "" }) {
  return (
    <Tag data-text={text} className={`glitch ${burst ? "glitch-burst" : ""} ${className}`}>
      {text}
    </Tag>
  );
}

const wordVariants = {
  hidden: { opacity: 0, y: 14, filter: "blur(10px)" },
  visible: { opacity: 1, y: 0, filter: "blur(0px)", transition: { duration: 0.7, ease: [0.16, 1, 0.3, 1] } },
};

/** TextEffect — words rise out of a blur, one after another, when in view. */
export function TextEffect({ children, as = "p", className = "", delay = 0, stagger = 0.05, once = true }) {
  const MotionTag = motion[as] ?? motion.p;
  const words = String(children).split(" ");
  return (
    <MotionTag
      className={className}
      initial="hidden"
      whileInView="visible"
      viewport={{ once, amount: 0.6 }}
      transition={{ staggerChildren: stagger, delayChildren: delay }}
      aria-label={String(children)}
    >
      {words.map((word, i) => (
        <motion.span key={i} variants={wordVariants} className="inline-block whitespace-pre" aria-hidden="true">
          {word}
          {i < words.length - 1 ? " " : ""}
        </motion.span>
      ))}
    </MotionTag>
  );
}

/** TextShimmer — a soft band of light sweeps across the text. */
export function TextShimmer({ children, className = "", duration = 2.6 }) {
  return (
    <motion.span
      className={`inline-block bg-clip-text text-transparent ${className}`}
      style={{
        backgroundImage:
          "linear-gradient(110deg, #74E4BB 0%, #74E4BB 40%, #E4FBF2 50%, #74E4BB 60%, #74E4BB 100%)",
        backgroundSize: "250% 100%",
      }}
      animate={{ backgroundPositionX: ["100%", "-150%"] }}
      transition={{ duration, repeat: Infinity, ease: "linear" }}
    >
      {children}
    </motion.span>
  );
}
