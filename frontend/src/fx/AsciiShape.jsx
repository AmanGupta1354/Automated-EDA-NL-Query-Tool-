import { useEffect, useRef } from "react";

/**
 * AsciiShape — a 3D torus rendered as ASCII characters, lit from the top left,
 * rotating at ~30 fps. Moving the cursor over it tilts the rotation, so it
 * feels like an object you can push.
 */
const RAMP = ".,-~:;=!*#$@";

function renderTorus(A, B, cols, rows) {
  const out = new Array(cols * rows).fill(" ");
  const zbuf = new Float32Array(cols * rows);
  const cA = Math.cos(A);
  const sA = Math.sin(A);
  const cB = Math.cos(B);
  const sB = Math.sin(B);
  const K2 = 5;
  const K1 = (cols * K2 * 3) / (8 * 3);
  for (let theta = 0; theta < 6.28; theta += 0.07) {
    const ct = Math.cos(theta);
    const st = Math.sin(theta);
    for (let phi = 0; phi < 6.28; phi += 0.02) {
      const cp = Math.cos(phi);
      const sp = Math.sin(phi);
      const cx = 2 + ct;
      const cy = st;
      const x = cx * (cB * cp + sA * sB * sp) - cy * cA * sB;
      const y = cx * (sB * cp - sA * cB * sp) + cy * cA * cB;
      const z = K2 + cA * cx * sp + cy * sA;
      const ooz = 1 / z;
      const xp = Math.floor(cols / 2 + K1 * ooz * x);
      const yp = Math.floor(rows / 2 - (K1 / 2) * ooz * y);
      const L = cp * ct * sB - cA * ct * sp - sA * st + cB * (cA * st - ct * sA * sp);
      if (L > 0 && xp >= 0 && xp < cols && yp >= 0 && yp < rows) {
        const idx = xp + yp * cols;
        if (ooz > zbuf[idx]) {
          zbuf[idx] = ooz;
          out[idx] = RAMP[Math.min(RAMP.length - 1, Math.floor(L * 8))];
        }
      }
    }
  }
  let text = "";
  for (let r = 0; r < rows; r += 1) {
    text += out.slice(r * cols, (r + 1) * cols).join("") + "\n";
  }
  return text;
}

export default function AsciiShape({ cols = 64, rows = 30, className = "" }) {
  const preRef = useRef(null);

  useEffect(() => {
    const pre = preRef.current;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let A = 0.6;
    let B = 0.2;
    let tiltA = 0;
    let tiltB = 0;
    let targetA = 0;
    let targetB = 0;
    let last = 0;
    let raf = 0;

    const onMove = (e) => {
      const rect = pre.getBoundingClientRect();
      targetB = ((e.clientX - rect.left) / rect.width - 0.5) * 1.2;
      targetA = ((e.clientY - rect.top) / rect.height - 0.5) * 1.2;
    };

    const tick = (time) => {
      if (time - last > 33) {
        last = time;
        tiltA += (targetA - tiltA) * 0.08;
        tiltB += (targetB - tiltB) * 0.08;
        A += 0.035;
        B += 0.018;
        pre.textContent = renderTorus(A + tiltA, B + tiltB, cols, rows);
      }
      raf = requestAnimationFrame(tick);
    };

    pre.textContent = renderTorus(A, B, cols, rows);
    if (!reduced) {
      window.addEventListener("pointermove", onMove);
      raf = requestAnimationFrame(tick);
    }
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", onMove);
    };
  }, [cols, rows]);

  return (
    <pre
      ref={preRef}
      aria-hidden="true"
      className={`select-none font-mono leading-[1.05] text-grove-300 ${className}`}
      style={{ textShadow: "0 0 12px rgba(53,199,150,0.55)" }}
    />
  );
}
