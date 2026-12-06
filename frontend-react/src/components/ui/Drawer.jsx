import React from "react";
import { X } from "lucide-react";

export function Drawer({
  isOpen,
  onClose,
  title,
  subtitle,
  children,
  footer,
  width = "w-[480px]",
  hasBackdrop = false,
}) {
  React.useEffect(() => {
    function onKeyDown(e) {
      if (e.key === "Escape" && isOpen) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden" role="dialog" aria-modal="true">
      {/* Click-away backdrop: transparent if hasBackdrop=false, so no visual overlay */}
      <div
        className={`fixed inset-0 transition-opacity ${
          hasBackdrop ? "bg-ink/15" : "bg-transparent"
        }`}
        onClick={onClose}
        aria-hidden="true"
      />

      <div className="fixed inset-y-0 right-0 flex max-w-full pointer-events-none">
        <div
          className={`pointer-events-auto w-[480px] max-w-full bg-canvas border-l border-line shadow-[-8px_0_24px_rgba(0,0,0,0.06)] flex flex-col justify-between transition-transform duration-200 ease-out`}
        >
          {/* Header */}
          <div className="px-6 py-4 border-b border-line flex items-start justify-between gap-3 shrink-0">
            <div className="min-w-0">
              {title && (
                <h3 className="font-serif text-[20px] leading-[26px] font-medium text-ink truncate">
                  {title}
                </h3>
              )}
              {subtitle && (
                <div className="text-[12px] leading-[16px] text-ink-3 mt-1 truncate">{subtitle}</div>
              )}
            </div>
            <button
              type="button"
              onClick={onClose}
              className="text-ink-3 hover:text-ink p-1 rounded cursor-pointer shrink-0 mt-0.5"
              aria-label="Close panel"
            >
              <X size={16} strokeWidth={1.5} />
            </button>
          </div>

          {/* Scrollable Body */}
          <div className="px-6 py-5 flex-1 overflow-y-auto space-y-6">{children}</div>

          {/* Optional Footer */}
          {footer && (
            <div className="px-6 py-4 border-t border-line bg-canvas shrink-0">
              {footer}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
