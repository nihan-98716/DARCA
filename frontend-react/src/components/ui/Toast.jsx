import React from "react";

export function ToastContainer({ toasts, onDismiss, onUndo }) {
  if (!toasts || toasts.length === 0) return null;

  return (
    <div
      className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 max-w-[360px] pointer-events-none"
      role="status"
      aria-live="polite"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          className="pointer-events-auto bg-surface border border-line text-ink text-[13px] leading-[20px] rounded-lg p-3 shadow-elevated flex items-center justify-between gap-3 transition-ui"
        >
          <div className="flex items-center gap-2">
            {t.type === "error" && (
              <span className="w-1.5 h-1.5 rounded-full bg-[var(--danger)] shrink-0" />
            )}
            {t.type === "success" && (
              <span className="w-1.5 h-1.5 rounded-full bg-[var(--success)] shrink-0" />
            )}
            {t.type === "info" && (
              <span className="w-1.5 h-1.5 rounded-full bg-accent shrink-0" />
            )}
            <span>{t.message}</span>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {t.undoable && onUndo && (
              <button
                type="button"
                onClick={() => onUndo(t.id)}
                className="text-[12px] text-accent hover:underline font-medium cursor-pointer"
              >
                Undo
              </button>
            )}
            <button
              type="button"
              onClick={() => onDismiss(t.id)}
              className="text-ink-3 hover:text-ink text-[14px] leading-none cursor-pointer"
              aria-label="Dismiss"
            >
              &times;
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}
