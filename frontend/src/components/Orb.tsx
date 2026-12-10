import { motion, useReducedMotion } from "motion/react";
import type { CSSProperties } from "react";
import { cn } from "../lib/cn";
import type { Band } from "../lib/types";

export const TEXTURES = ["silk", "bloom", "dune", "stone", "chapel", "moss", "ripple", "ink", "sea", "copper"] as const;
export type Texture = (typeof TEXTURES)[number];

/** A refracting glass sphere. Pure CSS: texture, lens darkening, specular highlight and a chromatic rim. */
export function GlassOrb({ texture, size, className, style, spin = 0 }: {
  texture: Texture; size: number; className?: string; style?: CSSProperties; spin?: number;
}) {
  return (
    <div className={cn("orb shrink-0", className)} style={{ width: size, height: size, ...style }} aria-hidden="true">
      <div className={`orb-texture tex-${texture}`} style={{ transform: `rotate(${spin}deg) scale(1.02)` }} />
    </div>
  );
}

/** Orbs arranged on a circle that drifts slowly, the reference's hero motif. */
export function OrbRing({ radius, orbSize, count = 8, className }: { radius: number; orbSize: number; count?: number; className?: string }) {
  const reduce = useReducedMotion();
  const sizes = [1, 0.92, 1, 0.96, 1, 0.9, 1, 0.94, 1, 0.92];
  return (
    <motion.div
      className={cn("pointer-events-none absolute left-1/2 top-1/2", className)}
      style={{ width: 0, height: 0 }}
      animate={reduce ? undefined : { rotate: 360 }}
      transition={{ duration: 240, repeat: Infinity, ease: "linear" }}
      aria-hidden="true"
    >
      {Array.from({ length: count }, (_, i) => {
        const angle = (i / count) * Math.PI * 2 - Math.PI / 2 + 0.35;
        const s = orbSize * sizes[i % sizes.length];
        return (
          <motion.div
            key={i}
            className="absolute"
            style={{ left: Math.cos(angle) * radius - s / 2, top: Math.sin(angle) * radius - s / 2 }}
            initial={reduce ? false : { opacity: 0, scale: 0.6 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.15 + i * 0.07, duration: 0.7, ease: [0.2, 0.75, 0.2, 1] }}
          >
            <GlassOrb texture={TEXTURES[i % TEXTURES.length]} size={s} spin={i * 37} />
          </motion.div>
        );
      })}
    </motion.div>
  );
}

/** Scattered orbs at different depths for the grey scene under the page sheet. */
export function BubbleField({ className }: { className?: string }) {
  const bubbles = [
    [6, 30, 70, 0], [16, 8, 46, 1], [22, 58, 88, 0], [31, 22, 40, 2], [38, 66, 58, 0], [44, 14, 96, 0],
    [52, 52, 34, 3], [58, 26, 72, 0], [66, 70, 50, 1], [72, 10, 64, 0], [80, 44, 86, 0], [88, 18, 44, 2],
    [93, 62, 60, 0], [12, 78, 52, 1], [48, 84, 42, 2], [76, 86, 70, 0], [3, 64, 38, 3], [62, 4, 30, 3],
  ];
  return (
    <div className={cn("pointer-events-none absolute inset-0 overflow-hidden", className)} aria-hidden="true">
      {bubbles.map(([x, y, size, blur], i) => (
        <GlassOrb
          key={i}
          texture={TEXTURES[(i * 3) % TEXTURES.length]}
          size={size}
          spin={i * 53}
          className="absolute"
          style={{ left: `${x}%`, top: `${28 + y * 0.72}%`, filter: blur ? `blur(${blur * 1.2}px)` : undefined, opacity: blur ? 0.8 : 1 }}
        />
      ))}
    </div>
  );
}

const LIQUID: Record<Band, [string, string]> = {
  low: ["#86ab8f", "#3f6a4c"],
  medium: ["#d9b26a", "#94681f"],
  high: ["#d9826b", "#9e3a24"],
};

/** The score as a glass sphere filled to the default probability. */
export function RiskOrb({ probability, band, size = 180 }: { probability: number; band: Band; size?: number }) {
  const reduce = useReducedMotion();
  const level = Math.max(0.04, Math.min(0.96, probability));
  const [top, bottom] = LIQUID[band];
  return (
    <div className="orb shrink-0 bg-[radial-gradient(circle_at_50%_40%,#ffffff,#eceae4_70%,#d6d4cc)]" style={{ width: size, height: size }}
      role="img" aria-label={`Default probability ${(probability * 100).toFixed(1)} percent, ${band} risk`}>
      <motion.div
        className="absolute inset-x-[-10%] bottom-0"
        initial={reduce ? false : { height: "0%" }}
        animate={{ height: `${level * 100}%` }}
        transition={{ duration: 1.1, ease: [0.2, 0.75, 0.2, 1] }}
        style={{ background: `linear-gradient(180deg, ${top}, ${bottom})` }}
      >
        <svg className="absolute -top-[7px] left-0 h-2 w-[200%]" viewBox="0 0 200 8" preserveAspectRatio="none">
          <motion.path
            d="M0 4 Q 12.5 0 25 4 T 50 4 T 75 4 T 100 4 T 125 4 T 150 4 T 175 4 T 200 4 V8 H0 Z"
            fill={top}
            animate={reduce ? undefined : { x: [0, -100] }}
            transition={{ duration: 4, repeat: Infinity, ease: "linear" }}
          />
        </svg>
      </motion.div>
      {/* Band thresholds etched on the glass */}
      {[0.2, 0.4].map((t) => (
        <div key={t} className="absolute left-[18%] right-[18%] z-[1] border-t border-dashed border-black/20" style={{ bottom: `${t * 100}%` }} />
      ))}
    </div>
  );
}
