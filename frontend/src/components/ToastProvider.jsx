import { createContext, useContext, useState, useCallback, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { CheckCircle2, Info, AlertTriangle, XCircle, X } from 'lucide-react';

const ToastContext = createContext(null);

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    return {
      success: () => {},
      info: () => {},
      warning: () => {},
      error: () => {},
    };
  }
  return ctx;
}

const STYLES = {
  success: {
    icon: CheckCircle2,
    iconBg: 'bg-[#E6FAF6] text-[#128A76]',
    bar: 'bg-[#20BFA5]',
    border: 'border-[#A7EDE0]',
  },
  info: {
    icon: Info,
    iconBg: 'bg-[#F0EEFF] text-[#635BEB]',
    bar: 'bg-brand-gradient',
    border: 'border-[#DCD7FE]',
  },
  warning: {
    icon: AlertTriangle,
    iconBg: 'bg-[#FFF7E6] text-[#B57B12]',
    bar: 'bg-[#F5B94C]',
    border: 'border-[#FBE1A8]',
  },
  error: {
    icon: XCircle,
    iconBg: 'bg-[#FFF1F3] text-[#C24554]',
    bar: 'bg-[#F47C88]',
    border: 'border-[#FBC5CC]',
  },
};

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const idRef = useRef(0);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const push = useCallback(
    (type, title, description = '', duration = 4200) => {
      const id = ++idRef.current;
      setToasts((prev) => [...prev.slice(-3), { id, type, title, description, duration }]);
      if (duration > 0) {
        setTimeout(() => {
          setToasts((prev) => prev.filter((t) => t.id !== id));
        }, duration);
      }
      return id;
    },
    []
  );

  const value = {
    success: (title, desc, dur) => push('success', title, desc, dur),
    info: (title, desc, dur) => push('info', title, desc, dur),
    warning: (title, desc, dur) => push('warning', title, desc, dur),
    error: (title, desc, dur) => push('error', title, desc, dur),
    dismiss,
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        className="fixed bottom-5 right-5 z-[120] flex flex-col gap-2.5 w-[calc(100vw-2.5rem)] max-w-sm pointer-events-none print:hidden"
        aria-live="polite"
      >
        <AnimatePresence>
          {toasts.map((t) => {
            const st = STYLES[t.type] || STYLES.info;
            const Icon = st.icon;
            return (
              <motion.div
                key={t.id}
                initial={{ opacity: 0, y: 20, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, x: 40, scale: 0.95 }}
                transition={{ type: 'spring', damping: 24, stiffness: 320 }}
                className={`pointer-events-auto relative overflow-hidden bg-white/95 backdrop-blur-md rounded-2xl border ${st.border} shadow-[0_14px_34px_rgba(21,23,43,0.12)] p-3.5 pr-9`}
              >
                <div className="flex items-start gap-3">
                  <div className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 ${st.iconBg}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  <div className="min-w-0 pt-0.5">
                    <div className="font-display text-xs font-bold text-[#20243A] leading-tight">
                      {t.title}
                    </div>
                    {t.description && (
                      <p className="text-[11px] text-[#737B91] mt-0.5 leading-snug">
                        {t.description}
                      </p>
                    )}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => dismiss(t.id)}
                  className="absolute top-3 right-3 text-[#9AA2B2] hover:text-[#20243A] transition cursor-pointer"
                  aria-label="Dismiss notification"
                >
                  <X className="w-3.5 h-3.5" />
                </button>

                <motion.div
                  initial={{ scaleX: 1 }}
                  animate={{ scaleX: 0 }}
                  transition={{ duration: t.duration / 1000, ease: 'linear' }}
                  style={{ transformOrigin: 'left' }}
                  className={`absolute bottom-0 left-0 right-0 h-[2.5px] ${st.bar}`}
                />
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}
