import React from "react";
import { X } from "lucide-react";

export function ShortcutsDialog({ isOpen, onClose }) {
  React.useEffect(() => {
    function onKeyDown(e) {
      if (e.key === "Escape" && isOpen) onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const shortcuts = [
    { key: "g o", desc: "Go to Overview" },
    { key: "g r", desc: "Go to Evidence registry" },
    { key: "g t", desc: "Go to Tamper analysis" },
    { key: "g c", desc: "Go to Custodians" },
    { key: "⌘ K", desc: "Open command palette (search & actions)" },
    { key: "/", desc: "Focus assets filter" },
    { key: "1 / 2 / 3", desc: "Switch image view (Original / Annotated / Heatmap)" },
    { key: "j / k", desc: "Navigate table rows up / down" },
    { key: "Enter", desc: "Open detail drawer for selected row" },
    { key: "Esc", desc: "Close drawer or dialog" },
    { key: "?", desc: "Open keyboard shortcuts" },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true">
      <div className="fixed inset-0 bg-ink/20 transition-opacity" onClick={onClose} />
      <div className="relative bg-surface border border-line rounded-lg shadow-elevated max-w-[440px] w-full p-6 transition-ui">
        <div className="flex items-center justify-between pb-3 border-b border-line">
          <h3 className="text-[16px] font-semibold text-ink">Keyboard shortcuts</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-ink-3 hover:text-ink p-1 rounded cursor-pointer"
            aria-label="Close dialog"
          >
            <X size={16} strokeWidth={1.5} />
          </button>
        </div>

        <div className="py-3 divide-y divide-line text-[13px]">
          {shortcuts.map((sc) => (
            <div key={sc.key} className="py-2.5 flex items-center justify-between gap-4">
              <span className="text-ink-2">{sc.desc}</span>
              <kbd className="font-mono text-[11px] text-ink bg-sunken border border-line px-2 py-0.5 rounded shadow-sm">
                {sc.key}
              </kbd>
            </div>
          ))}
        </div>

        <div className="pt-3 border-t border-line flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="h-8 px-4 rounded text-[13px] font-medium bg-canvas border border-line text-ink hover:text-ink-2 cursor-pointer"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
