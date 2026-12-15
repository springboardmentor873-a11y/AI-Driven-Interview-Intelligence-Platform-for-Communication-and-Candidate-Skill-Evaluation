import React, { useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { X } from "lucide-react";
import HiroMascot from "./HiroMascot";
import { User } from "../lib/api";

export default function ReturningWelcome({
  open,
  user,
  onDone,
}: {
  open: boolean;
  user?: User | null;
  onDone: () => void;
}) {
  const reduced = useReducedMotion();
  const [leaving, setLeaving] = useState(false);

  const greeting = useMemo(() => {
    const first = (user?.full_name?.trim() || user?.email?.split("@")[0] || "there").split(/\s+/)[0];
    const options = [
      `Welcome back, ${first}!`,
      "Great to see you again!",
      "Ready to make some progress?",
      "Let's take another step forward!",
    ];
    return options[(user?.id || 0) % options.length];
  }, [user?.id, user?.full_name, user?.email]);

  useEffect(() => {
    if (!open) {
      setLeaving(false);
      return;
    }
    const flyOutTimer = window.setTimeout(() => setLeaving(true), reduced ? 2000 : 2900);
    const doneTimer = window.setTimeout(() => onDone(), reduced ? 2100 : 3500);
    return () => {
      window.clearTimeout(flyOutTimer);
      window.clearTimeout(doneTimer);
    };
  }, [open, reduced, onDone]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 pointer-events-none flex items-center justify-center"
      role="status"
      aria-live="polite"
      aria-label="Returning user greeting"
    >
      <AnimatePresence>
        <motion.div
          initial={reduced ? { opacity: 1 } : { x: -320, y: 120, opacity: 0, scale: 0.75 }}
          animate={
            leaving
              ? reduced
                ? { opacity: 0 }
                : { x: 420, y: -180, opacity: 0, scale: 0.7 }
              : { x: 0, y: 0, opacity: 1, scale: 1 }
          }
          transition={
            reduced
              ? { duration: 0.15 }
              : { type: "spring", stiffness: 120, damping: 16 }
          }
          className="flex flex-col sm:flex-row items-center gap-3 pointer-events-none"
        >
          <motion.div
            animate={reduced ? undefined : { y: [0, -10, 0] }}
            transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
          >
            <HiroMascot expression="waving" size="tour" />
          </motion.div>

          <div className="pointer-events-auto relative rounded-2xl border border-[#172033]/15 bg-[#FFFDF5] text-[#172033] shadow-2xl px-4 py-3 pr-9 max-w-[260px]">
            <button
              type="button"
              onClick={onDone}
              aria-label="Dismiss greeting"
              className="absolute top-2 right-2 p-1 rounded-lg text-[#172033]/50 hover:text-[#172033]"
            >
              <X className="w-3.5 h-3.5" />
            </button>
            <div className="text-sm font-bold text-[#172033]">{greeting}</div>
            <div className="text-xs text-[#172033]/70 mt-0.5">Hiro is cheering you on.</div>
          </div>
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
