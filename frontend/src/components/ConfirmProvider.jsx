import { createContext, useContext, useState, useCallback, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertTriangle, HelpCircle, X } from 'lucide-react';
import { LuminousButton } from './LuminousUI';

const ConfirmContext = createContext(null);

export function useConfirm() {
  const ctx = useContext(ConfirmContext);
  if (!ctx) {
    return (opts) => Promise.resolve(window.confirm(typeof opts === 'string' ? opts : opts?.message || 'Confirm?'));
  }
  return ctx;
}

export function ConfirmProvider({ children }) {
  const [modal, setModal] = useState(null);
  const resolverRef = useRef(null);

  const confirm = useCallback((options) => {
    const normalized =
      typeof options === 'string'
        ? { title: 'Confirm Action', message: options }
        : options || {};
    setModal({
      title: normalized.title || 'Confirm Action',
      message: normalized.message || 'Are you sure you want to proceed?',
      confirmLabel: normalized.confirmLabel || 'Confirm',
      cancelLabel: normalized.cancelLabel || 'Cancel',
      variant: normalized.variant || 'danger',
    });
    return new Promise((resolve) => {
      resolverRef.current = resolve;
    });
  }, []);

  const handleClose = (result) => {
    setModal(null);
    if (resolverRef.current) {
      resolverRef.current(result);
      resolverRef.current = null;
    }
  };

  return (
    <ConfirmContext.Provider value={confirm}>
      {children}

      <AnimatePresence>
        {modal && (
          <div className="fixed inset-0 z-[130] flex items-center justify-center p-4 print:hidden" role="dialog" aria-modal="true">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => handleClose(false)}
              className="fixed inset-0 bg-[#15172B]/55 backdrop-blur-[3px]"
            />

            <motion.div
              initial={{ opacity: 0, scale: 0.93, y: 12 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.94, y: 8 }}
              transition={{ type: 'spring', damping: 25, stiffness: 320 }}
              className="relative w-full max-w-md luminous-gradient-border bg-white p-6 shadow-[0_24px_64px_rgba(21,23,43,0.28)] space-y-4"
            >
              <button
                type="button"
                onClick={() => handleClose(false)}
                className="absolute top-4 right-4 p-1 rounded-lg text-[#9AA2B2] hover:bg-[#F7F8FC] hover:text-[#20243A] cursor-pointer"
                aria-label="Close modal"
              >
                <X className="w-4 h-4" />
              </button>

              <div className="flex items-start gap-3.5 pr-6">
                <div
                  className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                    modal.variant === 'danger'
                      ? 'bg-[#FFF1F3] text-[#C24554]'
                      : 'bg-[#F0EEFF] text-[#635BEB]'
                  }`}
                >
                  {modal.variant === 'danger' ? (
                    <AlertTriangle className="w-5 h-5" />
                  ) : (
                    <HelpCircle className="w-5 h-5" />
                  )}
                </div>
                <div className="space-y-1">
                  <h3 className="font-display text-base font-bold text-[#20243A]">{modal.title}</h3>
                  <p className="text-xs sm:text-sm text-[#737B91] leading-relaxed">{modal.message}</p>
                </div>
              </div>

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <LuminousButton type="button" variant="secondary" onClick={() => handleClose(false)}>
                  {modal.cancelLabel}
                </LuminousButton>
                <LuminousButton
                  type="button"
                  variant={modal.variant === 'danger' ? 'danger' : 'primary'}
                  onClick={() => handleClose(true)}
                >
                  {modal.confirmLabel}
                </LuminousButton>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </ConfirmContext.Provider>
  );
}
