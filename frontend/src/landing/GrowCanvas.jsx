import { useEffect, useRef } from "react";

/**
 * GrowCanvas — drawn behind the pipeline board.
 *  - smoke: when a run starts, a soft puff billows up from the start node;
 *  - neural build-up: neurons appear around each pipeline segment as the run
 *    reaches it, wire themselves to their neighbours, and pulses travel
 *    along the new connections.
 * Node positions come in as fractions of the board (0..1).
 */
const PER_SEGMENT = 16;

function seeded(seed) {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function buildNetwork(nodes) {
  const rand = seeded(42);
  const points = [];
  for (let seg = 0; seg < nodes.length - 1; seg += 1) {
    const [ax, ay] = nodes[seg];
    const [bx, by] = nodes[seg + 1];
    for (let k = 0; k < PER_SEGMENT; k += 1) {
      const t = rand();
      const spread = (rand() - 0.5) * 0.42;
      points.push({ seg, x: ax + (bx - ax) * t, y: ay + (by - ay) * t + spread, born: null, r: 1.2 + rand() * 2 });
    }
  }
  nodes.forEach(([x, y], i) => points.push({ seg: i - 1, x, y, born: null, r: 0, anchor: true }));
  const edges = [];
  points.forEach((p, i) => {
    const near = points
      .map((q, j) => ({ j, d: (q.x - p.x) ** 2 + ((q.y - p.y) * 0.6) ** 2 }))
      .filter(({ j }) => j !== i && points[j].seg <= p.seg && points[j].seg >= p.seg - 1)
      .sort((a, b) => a.d - b.d)
      .slice(0, 2);
    near.forEach(({ j }) => edges.push({ from: j, to: i }));
  });
  return { points, edges };
}

export function GrowCanvas({ nodes, active, runKey }) {
  const canvasRef = useRef(null);
  const state = useRef({ active: 0, smoke: [], net: null, pulses: [] });

  useEffect(() => {
    state.current.active = active;
  }, [active]);

  useEffect(() => {
    const s = state.current;
    s.net = buildNetwork(nodes);
    s.pulses = [];
  }, [nodes]);

  useEffect(() => {
    if (!runKey) return;
    const s = state.current;
    s.net.points.forEach((p) => {
      p.born = null;
    });
    s.pulses = [];
    const [sx, sy] = nodes[0];
    s.smoke = Array.from({ length: 70 }, () => ({
      x: sx,
      y: sy,
      vx: (Math.random() - 0.5) * 0.0016,
      vy: -0.0006 - Math.random() * 0.0018,
      r: 6 + Math.random() * 14,
      life: 0,
      max: 1.2 + Math.random() * 1.2,
    }));
  }, [runKey, nodes]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    let w = 0;
    let h = 0;
    let raf = 0;
    let last = performance.now();

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const rect = canvas.getBoundingClientRect();
      w = rect.width;
      h = rect.height;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    const tick = (now) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const s = state.current;
      ctx.clearRect(0, 0, w, h);
      const net = s.net;

      if (net) {
        // birth: neurons in reached segments appear, staggered
        net.points.forEach((p, i) => {
          if (p.born === null && p.seg < s.active && Math.random() < 0.12) p.born = now + (i % 5) * 30;
        });
        ctx.globalCompositeOperation = "lighter";
        for (const e of net.edges) {
          const a = net.points[e.from];
          const b = net.points[e.to];
          if (a.born === null || b.born === null) continue;
          const grow = Math.min(1, Math.max(0, (now - Math.max(a.born, b.born)) / 500));
          if (grow <= 0) continue;
          const x2 = a.x + (b.x - a.x) * grow;
          const y2 = a.y + (b.y - a.y) * grow;
          ctx.strokeStyle = "rgba(53, 199, 150, 0.32)";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(a.x * w, a.y * h);
          ctx.lineTo(x2 * w, y2 * h);
          ctx.stroke();
          if (grow === 1 && Math.random() < 0.006) s.pulses.push({ e, t: 0 });
        }
        for (const p of net.points) {
          if (p.born === null || p.anchor) continue;
          const age = Math.min(1, (now - p.born) / 400);
          if (age <= 0) continue;
          const g = ctx.createRadialGradient(p.x * w, p.y * h, 0, p.x * w, p.y * h, p.r * 4 * age);
          g.addColorStop(0, "rgba(182, 244, 219, 0.9)");
          g.addColorStop(1, "rgba(53, 199, 150, 0)");
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(p.x * w, p.y * h, p.r * 4 * age, 0, Math.PI * 2);
          ctx.fill();
        }
        s.pulses = s.pulses.filter((pl) => pl.t <= 1);
        for (const pl of s.pulses) {
          pl.t += dt * 1.6;
          const a = net.points[pl.e.from];
          const b = net.points[pl.e.to];
          const x = (a.x + (b.x - a.x) * pl.t) * w;
          const y = (a.y + (b.y - a.y) * pl.t) * h;
          ctx.fillStyle = "rgba(228, 251, 242, 0.95)";
          ctx.beginPath();
          ctx.arc(x, y, 1.8, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.globalCompositeOperation = "source-over";
      }

      // smoke
      s.smoke = s.smoke.filter((p) => p.life < p.max);
      for (const p of s.smoke) {
        p.life += dt;
        p.x += p.vx;
        p.y += p.vy;
        p.vx *= 0.99;
        p.r += dt * 26;
        const a = 0.22 * (1 - p.life / p.max);
        const g = ctx.createRadialGradient(p.x * w, p.y * h, 0, p.x * w, p.y * h, p.r);
        g.addColorStop(0, `rgba(182, 244, 219, ${a})`);
        g.addColorStop(1, "rgba(116, 228, 187, 0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(p.x * w, p.y * h, p.r, 0, Math.PI * 2);
        ctx.fill();
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, []);

  return <canvas ref={canvasRef} aria-hidden="true" className="pointer-events-none absolute inset-0 h-full w-full" />;
}
