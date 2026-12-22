import { motion } from "motion/react";
import { useEffect, useRef } from "react";
import { NavLink, useLocation } from "react-router-dom";

/**
 * Workspace navigation. A glowing pill marks the current page; when the page
 * changes it slides to the new tab and sheds a trail of particles behind it.
 */
const PAGES = [
  { to: "/app/overview", label: "Overview", index: "01" },
  { to: "/app/guide", label: "ML Guide", index: "02" },
  { to: "/app/workbench", label: "Clean & Ask", index: "03" },
];

// The trail canvas overhangs the nav so particles can drift past its edges.
const TRAIL_PAD_X = 24;
const TRAIL_PAD_Y = 12;

function useParticleTrail(navRef, pillRef, canvasRef) {
  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas.getContext("2d");
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let particles = [];
    let lastX = null;
    let raf = 0;
    let w = 0;
    let h = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const r = canvas.getBoundingClientRect();
      w = r.width;
      h = r.height;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    const tick = () => {
      const nav = navRef.current?.getBoundingClientRect();
      const pill = pillRef.current?.getBoundingClientRect();
      if (nav && pill) {
        const x = pill.left - nav.left + TRAIL_PAD_X;
        const y = pill.top - nav.top + TRAIL_PAD_Y;
        if (lastX !== null && Math.abs(x - lastX) > 0.6 && !reduced) {
          const dir = Math.sign(x - lastX);
          const edge = dir > 0 ? x : x + pill.width;
          for (let i = 0; i < 4; i += 1) {
            particles.push({
              x: edge + Math.random() * 6 * -dir,
              y: y + Math.random() * pill.height,
              vx: -dir * (0.4 + Math.random() * 1.4),
              vy: (Math.random() - 0.5) * 0.9,
              life: 0,
              max: 28 + Math.random() * 26,
              r: 0.8 + Math.random() * 1.6,
              warm: Math.random() < 0.08,
            });
          }
        }
        lastX = x;
      }
      ctx.clearRect(0, 0, w, h);
      ctx.globalCompositeOperation = "lighter";
      particles = particles.filter((p) => p.life < p.max);
      for (const p of particles) {
        p.life += 1;
        p.x += p.vx;
        p.y += p.vy;
        p.vx *= 0.96;
        p.vy *= 0.96;
        const a = 1 - p.life / p.max;
        ctx.fillStyle = p.warm ? `rgba(242, 140, 40, ${a})` : `rgba(116, 228, 187, ${a * 0.9})`;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r * (0.6 + a * 0.6), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
    };
  }, [navRef, pillRef, canvasRef]);
}

export function NavSlider({ disabled = false }) {
  const { pathname } = useLocation();
  const navRef = useRef(null);
  const pillRef = useRef(null);
  const canvasRef = useRef(null);
  useParticleTrail(navRef, pillRef, canvasRef);

  return (
    <nav ref={navRef} aria-label="Workspace pages" className="glass relative flex items-center gap-1 rounded-full p-1">
      <canvas
        ref={canvasRef}
        aria-hidden="true"
        className="pointer-events-none absolute"
        style={{ left: -TRAIL_PAD_X, top: -TRAIL_PAD_Y, width: `calc(100% + ${TRAIL_PAD_X * 2}px)`, height: `calc(100% + ${TRAIL_PAD_Y * 2}px)` }}
      />
      {PAGES.map((page) => {
        const active = pathname.startsWith(page.to);
        return (
          <NavLink
            key={page.to}
            to={page.to}
            aria-disabled={disabled}
            onClick={(e) => disabled && e.preventDefault()}
            className={`relative z-10 flex items-center gap-2 rounded-full px-4 py-1.5 text-sm transition-colors ${
              active ? "text-grove-950" : disabled ? "cursor-not-allowed text-grove-600" : "text-grove-200 hover:text-grove-100"
            }`}
          >
            {active && (
              <motion.span
                ref={pillRef}
                layoutId="nav-glow"
                className="absolute inset-0 -z-10 rounded-full bg-grove-300"
                style={{ boxShadow: "0 0 22px rgba(116,228,187,0.65), inset 0 0 8px rgba(255,255,255,0.4)" }}
                transition={{ type: "spring", stiffness: 260, damping: 28 }}
              />
            )}
            <span className="font-mono text-[10px] opacity-70">{page.index}</span>
            {page.label}
          </NavLink>
        );
      })}
    </nav>
  );
}
