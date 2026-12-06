import React from "react";

export function DevStateSwitcher({ currentState, onStateChange }) {
  const [isVisible, setIsVisible] = React.useState(false);

  React.useEffect(() => {
    // Check URL query parameter ?dev=1
    if (typeof window !== "undefined" && window.location.search.includes("dev=1")) {
      setIsVisible(true);
    }

    // Toggle on Shift+D keyboard shortcut
    const handleKeyDown = (e) => {
      if (e.shiftKey && (e.key === "D" || e.key === "d")) {
        e.preventDefault();
        setIsVisible((prev) => !prev);
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  if (!isVisible) return null;

  const states = [
    { id: "live", label: "Live" },
    { id: "tampered", label: "Tampered" },
    { id: "empty", label: "Empty" },
    { id: "loading", label: "Loading" },
    { id: "error", label: "Error" },
  ];

  return (
    <div
      role="region"
      aria-label="Developer state switcher"
      className="fixed bottom-4 left-4 z-50 bg-surface border border-line rounded shadow-elevated p-1.5 flex items-center gap-1 text-[12px] font-sans"
    >
      <span className="text-[11px] font-mono text-ink-3 px-1.5 select-none">
        Dev:
      </span>
      {states.map((s) => {
        const isActive = currentState === s.id;
        return (
          <button
            key={s.id}
            type="button"
            onClick={() => onStateChange(s.id)}
            className={`px-2.5 py-1 rounded text-[12px] transition-ui cursor-pointer select-none ${
              isActive
                ? "bg-accent text-white font-medium shadow-none"
                : "text-ink-2 hover:bg-sunken hover:text-ink"
            }`}
          >
            {s.label}
          </button>
        );
      })}
    </div>
  );
}
