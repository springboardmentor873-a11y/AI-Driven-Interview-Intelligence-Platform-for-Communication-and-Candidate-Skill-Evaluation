import React, { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import HiroMascot from "./HiroMascot";

export default function HiroStage({ className = "h-[320px] w-full" }: { className?: string }) {
  const reduced = useReducedMotion();
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });

  return (
    <div
      className={`relative flex flex-col items-center justify-center select-none ${className}`}
      style={{ perspective: 900 }}
      onPointerMove={(e) => {
        if (reduced) return;
        const rect = e.currentTarget.getBoundingClientRect();
        const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
        const ny = ((e.clientY - rect.top) / rect.height) * 2 - 1;
        setTilt({ rx: -ny * 7, ry: nx * 10 });
      }}
      onPointerLeave={() => setTilt({ rx: 0, ry: 0 })}
      aria-label="Hiro — SmartHire AI Career Companion"
    >
      {/* Warm Career Studio ambient glow */}
      <div className="absolute w-56 h-56 rounded-full bg-[#FBE477]/45 blur-3xl pointer-events-none" />

      <motion.div
        initial={reduced ? undefined : { opacity: 0, y: 26, scale: 0.92 }}
        animate={
          reduced
            ? undefined
            : {
                opacity: 1,
                y: [0, -10, 0],
                scale: [1, 1.018, 1],
                rotateX: tilt.rx,
                rotateY: tilt.ry,
              }
        }
        transition={{
          opacity: { duration: 0.55, ease: "easeOut" },
          y: { duration: 3.6, repeat: Infinity, ease: "easeInOut" },
          scale: { duration: 3.6, repeat: Infinity, ease: "easeInOut" },
          rotateX: { type: "spring", stiffness: 160, damping: 18 },
          rotateY: { type: "spring", stiffness: 160, damping: 18 },
        }}
        className="relative z-10 flex items-center justify-center"
      >
        <HiroMascot expression="waving" size="tour" className="sm:scale-110" />
      </motion.div>

      {/* Soft studio contact shadow */}
      <motion.div
        animate={reduced ? undefined : { scaleX: [1, 0.9, 1], opacity: [0.22, 0.14, 0.22] }}
        transition={{ duration: 3.6, repeat: Infinity, ease: "easeInOut" }}
        className="w-36 h-4 rounded-full bg-[#172033]/25 blur-sm mt-2"
      />
    </div>
  );
}
