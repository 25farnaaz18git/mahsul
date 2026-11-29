import { useEffect, useRef, type ReactNode } from "react";
import {
  motion,
  useInView,
  useMotionValue,
  useReducedMotion,
  useSpring,
} from "framer-motion";
export function Magnetic({ children }: { children: ReactNode }) {
  const x = useMotionValue(0),
    y = useMotionValue(0),
    reduced = useReducedMotion();
  return (
    <motion.span
      className="magnetic"
      style={{
        x: useSpring(x, { stiffness: 260, damping: 24 }),
        y: useSpring(y, { stiffness: 260, damping: 24 }),
      }}
      onPointerMove={(e) => {
        if (reduced || e.pointerType !== "mouse") return;
        const r = e.currentTarget.getBoundingClientRect();
        x.set((e.clientX - r.left - r.width / 2) * 0.09);
        y.set((e.clientY - r.top - r.height / 2) * 0.12);
      }}
      onPointerLeave={() => {
        x.set(0);
        y.set(0);
      }}
    >
      {children}
    </motion.span>
  );
}
// Adapted from Magic UI Number Ticker. See docs/licenses/MagicUI.md.
export function NumberTicker({
  value,
  digits = 0,
}: {
  value: number;
  digits?: number;
}) {
  const ref = useRef<HTMLSpanElement>(null),
    inside = useInView(ref, { once: true }),
    reduced = useReducedMotion();
  const n = useMotionValue(0),
    spring = useSpring(n, { stiffness: 115, damping: 24 });
  useEffect(() => {
    if (inside && !reduced) n.set(value);
  }, [inside, value, reduced, n]);
  useEffect(() => {
    if (reduced) return;
    return spring.on("change", (v) => {
      if (ref.current) ref.current.textContent = v.toFixed(digits);
    });
  }, [spring, digits, reduced]);
  return (
    <span ref={ref} aria-label={value.toFixed(digits)}>
      {reduced ? value.toFixed(digits) : 0}
    </span>
  );
}
