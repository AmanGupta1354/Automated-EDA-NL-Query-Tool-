import { motion } from "motion/react";

/**
 * Pixel — Grove's guide. A small rounded robot with a signal antenna and a
 * visor face. Poses:
 *   idle   gentle bob, arms down
 *   offer  right arm reaches forward (the held item sits in its hand)
 *   cheer  both arms up, used with a jump
 *   point  right arm points to the right
 * Everything is one emerald hue; the cheeks are the tangerine accent.
 */
const ARM_RIGHT = {
  idle: "M118 112 C128 120 132 132 128 142",
  offer: "M118 108 C134 104 148 102 160 100",
  cheer: "M118 104 C130 92 136 78 134 64",
  point: "M118 106 C136 104 152 96 166 88",
};
const ARM_LEFT = {
  idle: "M42 112 C32 120 28 132 32 142",
  offer: "M42 112 C32 120 28 132 32 142",
  cheer: "M42 104 C30 92 24 78 26 64",
  point: "M42 112 C32 120 28 132 32 142",
};
const HAND_RIGHT = {
  idle: [128, 144],
  offer: [162, 100],
  cheer: [134, 62],
  point: [168, 87],
};
const HAND_LEFT = {
  idle: [32, 144],
  offer: [32, 144],
  cheer: [26, 62],
  point: [32, 144],
};

export function Mascot({ pose = "idle", jump = 0, size = 160, className = "", children }) {
  const [hx, hy] = HAND_RIGHT[pose];
  const [lx, ly] = HAND_LEFT[pose];
  const spring = { type: "spring", stiffness: 220, damping: 18 };

  return (
    <motion.div
      className={`relative inline-block ${className}`}
      style={{ width: size, height: size * 1.15 }}
      animate={jump ? { y: [0, -46, 0, -14, 0] } : { y: [0, -4, 0] }}
      transition={
        jump
          ? { duration: 0.9, ease: [0.33, 1, 0.68, 1], times: [0, 0.35, 0.65, 0.82, 1] }
          : { duration: 2.8, repeat: Infinity, ease: "easeInOut" }
      }
      key={jump}
    >
      <svg viewBox="0 0 180 207" width={size} height={size * 1.15} role="img" aria-label="Pixel, the Grove guide">
        <defs>
          <radialGradient id="pixel-body" cx="40%" cy="30%" r="75%">
            <stop offset="0%" stopColor="#1D9C76" />
            <stop offset="55%" stopColor="#0F5C45" />
            <stop offset="100%" stopColor="#082219" />
          </radialGradient>
          <linearGradient id="pixel-visor" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#03100B" />
            <stop offset="100%" stopColor="#061911" />
          </linearGradient>
          <filter id="pixel-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="2.4" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* ground shadow */}
        <ellipse cx="80" cy="196" rx="38" ry="6" fill="#35C796" opacity="0.18" />

        {/* antenna: a mast with a signal light and two pulsing signal arcs */}
        <motion.g
          style={{ originX: "80px", originY: "42px" }}
          animate={{ rotate: [-3, 3, -3] }}
          transition={{ duration: 3.2, repeat: Infinity, ease: "easeInOut" }}
        >
          <rect x="70" y="36" width="20" height="7" rx="3" fill="#14775A" />
          <path d="M80 37 V16" stroke="#35C796" strokeWidth="3" strokeLinecap="round" />
          <circle cx="80" cy="13" r="6" fill="#082219" stroke="#74E4BB" strokeWidth="1.5" />
          <motion.circle
            cx="80" cy="13" r="3.2" fill="#F28C28"
            animate={{ opacity: [1, 0.35, 1] }}
            transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
          />
          {[0, 0.5].map((delay) => (
            <motion.g key={delay} animate={{ opacity: [0, 0.8, 0] }} transition={{ duration: 1.6, delay, repeat: Infinity, ease: "easeOut" }}>
              <path d={`M${68 - delay * 10} ${5 - delay * 4} Q${62 - delay * 12} 13 ${68 - delay * 10} ${21 + delay * 4}`} stroke="#74E4BB" strokeWidth="1.6" fill="none" strokeLinecap="round" />
              <path d={`M${92 + delay * 10} ${5 - delay * 4} Q${98 + delay * 12} 13 ${92 + delay * 10} ${21 + delay * 4}`} stroke="#74E4BB" strokeWidth="1.6" fill="none" strokeLinecap="round" />
            </motion.g>
          ))}
        </motion.g>

        {/* arms (behind body) */}
        <motion.path d={ARM_LEFT[pose]} animate={{ d: ARM_LEFT[pose] }} transition={spring}
          stroke="#14775A" strokeWidth="9" strokeLinecap="round" fill="none" />
        <motion.circle animate={{ cx: lx, cy: ly }} transition={spring} r="7" fill="#1D9C76" />

        {/* body */}
        <path d="M80 40 C116 40 130 70 128 112 C126 152 108 178 80 178 C52 178 34 152 32 112 C30 70 44 40 80 40 Z"
          fill="url(#pixel-body)" stroke="#74E4BB" strokeOpacity="0.55" strokeWidth="1.5" />
        <path d="M58 58 C64 50 74 47 84 47" stroke="#B6F4DB" strokeOpacity="0.45" strokeWidth="3" strokeLinecap="round" fill="none" />

        {/* visor + face */}
        <rect x="46" y="74" width="68" height="44" rx="20" fill="url(#pixel-visor)" stroke="#35C796" strokeOpacity="0.4" />
        <motion.g
          filter="url(#pixel-glow)"
          animate={{ scaleY: [1, 1, 0.1, 1, 1] }}
          transition={{ duration: 4.2, repeat: Infinity, times: [0, 0.9, 0.93, 0.96, 1] }}
          style={{ originY: "96px" }}
        >
          <rect x="62" y="86" width="9" height="16" rx="4.5" fill="#B6F4DB" />
          <rect x="89" y="86" width="9" height="16" rx="4.5" fill="#B6F4DB" />
        </motion.g>
        {pose === "cheer" ? (
          <path d="M72 108 Q80 116 88 108" stroke="#74E4BB" strokeWidth="2.5" fill="none" strokeLinecap="round" />
        ) : (
          <path d="M74 109 Q80 113 86 109" stroke="#74E4BB" strokeWidth="2" fill="none" strokeLinecap="round" />
        )}
        <circle cx="54" cy="122" r="5" fill="#F28C28" opacity="0.55" />
        <circle cx="106" cy="122" r="5" fill="#F28C28" opacity="0.55" />

        {/* belly panel */}
        <rect x="64" y="134" width="32" height="20" rx="6" fill="#082219" stroke="#35C796" strokeOpacity="0.35" />
        <motion.rect x="69" y="141" height="6" rx="3" fill="#35C796"
          animate={{ width: [6, 22, 6] }} transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }} />

        {/* feet */}
        <rect x="56" y="174" width="20" height="12" rx="6" fill="#0F5C45" stroke="#74E4BB" strokeOpacity="0.4" />
        <rect x="84" y="174" width="20" height="12" rx="6" fill="#0F5C45" stroke="#74E4BB" strokeOpacity="0.4" />

        {/* right arm (in front) */}
        <motion.path d={ARM_RIGHT[pose]} animate={{ d: ARM_RIGHT[pose] }} transition={spring}
          stroke="#14775A" strokeWidth="9" strokeLinecap="round" fill="none" />
        <motion.circle animate={{ cx: hx, cy: hy }} transition={spring} r="7" fill="#1D9C76" />
      </svg>

      {/* Anything held sits on the right hand. */}
      {children && (
        <motion.div
          className="absolute"
          animate={{ left: (hx / 180) * size - 4, top: (hy / 207) * size * 1.15 - 34 }}
          transition={spring}
        >
          {children}
        </motion.div>
      )}
    </motion.div>
  );
}
