import { useEffect, useState } from "react";

const GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#%&*+=<>/";

/**
 * useScramble — "machine typing": characters appear left to right, and the
 * not-yet-settled ones flicker through random glyphs before locking in.
 */
export function useScramble(text, { start = true, speed = 55, scrambleFor = 4 } = {}) {
  const [output, setOutput] = useState("");
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (!start) return undefined;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      const id = setTimeout(() => {
        setOutput(text);
        setDone(true);
      }, 0);
      return () => clearTimeout(id);
    }
    let frame = 0;
    const total = text.length + scrambleFor;
    const id = setInterval(() => {
      frame += 1;
      let s = "";
      for (let i = 0; i < text.length; i += 1) {
        if (i < frame - scrambleFor) s += text[i];
        else if (i < frame) s += text[i] === " " ? " " : GLYPHS[Math.floor(Math.random() * GLYPHS.length)];
      }
      setOutput(s);
      if (frame >= total) {
        clearInterval(id);
        setOutput(text);
        setDone(true);
      }
    }, speed);
    return () => clearInterval(id);
  }, [text, start, speed, scrambleFor]);

  return { output, done };
}

/** Typewriter for speech bubbles: plain characters, no scramble. */
export function useTypewriter(text, speed = 22) {
  const [count, setCount] = useState(0);
  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let n = 0;
    const reset = setTimeout(() => setCount(reduced ? text.length : 0), 0);
    if (reduced) return () => clearTimeout(reset);
    const id = setInterval(() => {
      n += 1;
      setCount(n);
      if (n >= text.length) clearInterval(id);
    }, speed);
    return () => {
      clearTimeout(reset);
      clearInterval(id);
    };
  }, [text, speed]);
  return text.slice(0, count);
}

