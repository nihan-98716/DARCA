import * as React from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "../../lib/utils";

const Select = React.forwardRef(
  ({ label, helperText, error, id, options = [], className, ...props }, ref) => {
    const generatedId = React.useId();
    const selectId = id || generatedId;

    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label
            htmlFor={selectId}
            className="text-xs font-medium text-ink flex items-center justify-between"
          >
            <span>{label}</span>
            {error && <span className="text-[11px] text-[var(--danger)] font-normal">{error}</span>}
          </label>
        )}
        <div className="relative flex items-center">
          <select
            id={selectId}
            ref={ref}
            className={cn(
              "flex h-8.5 w-full appearance-none rounded-lg border border-line bg-surface px-3 py-1 pr-8 text-xs text-ink shadow-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:border-accent disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer",
              error && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
              className
            )}
            {...props}
          >
            {options.map((opt) => (
              <option key={opt.value} value={opt.value} disabled={opt.disabled}>
                {opt.label}
              </option>
            ))}
          </select>
          <div className="absolute right-2.5 pointer-events-none text-ink-3">
            <ChevronDown className="h-4 w-4" />
          </div>
        </div>
        {!error && helperText && (
          <p className="text-[11px] text-ink-3 leading-relaxed">{helperText}</p>
        )}
      </div>
    );
  }
);
Select.displayName = "Select";

export { Select };
