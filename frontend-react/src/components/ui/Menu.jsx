import React from "react";

export function Menu({
  trigger,
  items = [],
  align = "right",
  className = "",
}) {
  const [isOpen, setIsOpen] = React.useState(false);
  const menuRef = React.useRef(null);

  React.useEffect(() => {
    function handleClickOutside(event) {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    }
    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    }

    if (isOpen) {
      document.addEventListener("mousedown", handleClickOutside);
      document.addEventListener("keydown", handleKeyDown);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [isOpen]);

  return (
    <div className="relative inline-block" ref={menuRef}>
      <div onClick={() => setIsOpen((prev) => !prev)}>
        {trigger}
      </div>

      {isOpen && (
        <div
          role="menu"
          className={`absolute z-30 mt-1 min-w-[180px] bg-surface border border-line rounded-lg shadow-elevated py-1 animate-in fade-in zoom-in-95 duration-140 ${
            align === "right" ? "right-0" : "left-0"
          } ${className}`}
        >
          {items.map((item, idx) => {
            if (item.type === "divider") {
              return <div key={`div-${idx}`} className="h-[1px] bg-line my-1" />;
            }

            const Icon = item.icon;
            return (
              <button
                key={item.id || idx}
                type="button"
                role="menuitem"
                disabled={item.disabled}
                onClick={() => {
                  setIsOpen(false);
                  if (item.onClick) item.onClick();
                }}
                className={`w-full flex items-center justify-between px-3 py-1.5 text-[13px] leading-[20px] transition-ui text-left cursor-pointer ${
                  item.disabled
                    ? "opacity-40 cursor-not-allowed text-ink-3"
                    : item.variant === "danger"
                    ? "text-[var(--danger)] hover:bg-sunken"
                    : "text-ink hover:bg-sunken"
                }`}
              >
                <div className="flex items-center gap-2">
                  {Icon && <Icon size={14} strokeWidth={1.5} className="shrink-0 text-ink-3" />}
                  <span>{item.label}</span>
                </div>
                {item.shortcut && (
                  <span className="font-mono text-[11px] text-ink-3 ml-3">
                    {item.shortcut}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
