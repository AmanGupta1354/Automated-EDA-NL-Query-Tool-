import { useEffect, useRef } from "react";

/**
 * ThreadField — a bundle of light threads that pinch through one bright point
 * and fan out, like fibre optics. The cursor pushes the threads aside and
 * brightens them. Canvas 2D, additive blending, ~60 fps, DPR capped at 1.5.
 * With reduced motion it renders one still frame.
 */
const THREADS = 72;

function makeThreads() {
  return Array.from({ length: THREADS }, (_, i) => {
    const t = i / (THREADS - 1);
    return {
      t,
      phase: Math.random() * Math.PI * 2,
      speed: 0.25 + Math.random() * 0.45,
      bright: Math.random() < 0.12,
      width: Math.random() < 0.2 ? 1.6 : 0.8,
      offset: { x: 0, y: 0 },
    };
  });
}

export default function ThreadField({ className = "", intensity = 1, pinchX = 0.36, pinchY = 0.6 }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const threads = makeThreads();
    const mouse = { x: -9999, y: -9999, active: false };
    let w = 0;
    let h = 0;
    let raf = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const rect = canvas.getBoundingClientRect();
      w = rect.width;
      h = rect.height;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const onMove = (e) => {
      const rect = canvas.getBoundingClientRect();
      mouse.x = e.clientX - rect.left;
      mouse.y = e.clientY - rect.top;
      mouse.active = true;
    };
    const onLeave = () => {
      mouse.active = false;
    };

    const push = (x, y, strength) => {
      if (!mouse.active) return [0, 0, 0];
      const dx = x - mouse.x;
      const dy = y - mouse.y;
      const d2 = dx * dx + dy * dy;
      const radius = 220;
      if (d2 > radius * radius) return [0, 0, 0];
      const d = Math.sqrt(d2) || 1;
      const f = (1 - d / radius) ** 2;
      return [(dx / d) * f * strength, (dy / d) * f * strength, f];
    };

    const draw = (time) => {
      const s = time / 1000;
      ctx.clearRect(0, 0, w, h);
      const px = w * pinchX;
      const py = h * pinchY;

      // Core glow at the pinch point.
      const core = ctx.createRadialGradient(px, py, 0, px, py, Math.max(w, h) * 0.35);
      core.addColorStop(0, `rgba(116, 228, 187, ${0.16 * intensity})`);
      core.addColorStop(0.25, `rgba(53, 199, 150, ${0.07 * intensity})`);
      core.addColorStop(1, "rgba(53, 199, 150, 0)");
      ctx.fillStyle = core;
      ctx.fillRect(0, 0, w, h);

      ctx.globalCompositeOperation = "lighter";
      for (const th of threads) {
        const spread = th.t - 0.5;
        const wave = Math.sin(s * th.speed + th.phase);
        const sx = w * (0.48 + th.t * 0.62);
        const sy = -h * 0.12;
        const ex = w * (0.42 + (1 - th.t) * 0.75);
        const ey = h * 1.12;
        let mx = px + spread * w * 0.05 + wave * 6;
        let my = py + spread * h * 0.12;
        let c1x = px + spread * w * 0.32 + wave * 18;
        let c1y = h * 0.08 + spread * h * 0.2;
        let c2x = px - w * 0.02 + spread * w * 0.28 - wave * 14;
        let c2y = h * 0.95 - spread * h * 0.1;

        const [ax, ay, fa] = push(c1x, c1y, 90);
        const [bx, by, fb] = push(mx, my, 60);
        const [cx2, cy2, fc] = push(c2x, c2y, 90);
        th.offset.x += ((ax + bx + cx2) / 3 - th.offset.x) * 0.08;
        th.offset.y += ((ay + by + cy2) / 3 - th.offset.y) * 0.08;
        c1x += ax;
        c1y += ay;
        mx += th.offset.x;
        my += th.offset.y;
        c2x += cx2;
        c2y += cy2;
        const hover = Math.max(fa, fb, fc);

        const alpha = (th.bright ? 0.55 : 0.18) * intensity + hover * 0.5;
        const grad = ctx.createLinearGradient(sx, sy, ex, ey);
        grad.addColorStop(0, "rgba(53, 199, 150, 0)");
        grad.addColorStop(0.35, `rgba(${th.bright ? "182, 244, 219" : "53, 199, 150"}, ${alpha})`);
        grad.addColorStop(0.5, `rgba(228, 251, 242, ${Math.min(1, alpha * 1.4)})`);
        grad.addColorStop(0.7, `rgba(53, 199, 150, ${alpha * 0.8})`);
        grad.addColorStop(1, "rgba(15, 92, 69, 0)");
        ctx.strokeStyle = grad;
        ctx.lineWidth = th.width + hover * 1.2;
        ctx.beginPath();
        ctx.moveTo(sx, sy);
        ctx.quadraticCurveTo(c1x, c1y, mx, my);
        ctx.quadraticCurveTo(c2x, c2y, ex, ey);
        ctx.stroke();
      }
      ctx.globalCompositeOperation = "source-over";
      if (!reduced) raf = requestAnimationFrame(draw);
    };

    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("pointermove", onMove);
    document.addEventListener("pointerleave", onLeave);
    raf = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerleave", onLeave);
    };
  }, [intensity, pinchX, pinchY]);

  return <canvas ref={canvasRef} aria-hidden="true" className={`pointer-events-none h-full w-full ${className}`} />;
}
