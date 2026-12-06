import * as React from "react";
import { cn } from "../../lib/utils";

const Input = React.forwardRef(
  ({ className, type = "text", label, helperText, error, icon: Icon, id, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id || generatedId;

    return (
      <div className="flex flex-col gap-1.5 w-full">
        {label && (
          <label
            htmlFor={inputId}
            className="text-xs font-medium text-ink flex items-center justify-between"
          >
            <span>{label}</span>
            {error && <span className="text-[11px] text-[var(--danger)] font-normal">{error}</span>}
          </label>
        )}
        <div className="relative flex items-center">
          {Icon && (
            <div className="absolute left-3 pointer-events-none text-ink-3">
              <Icon className="h-4 w-4" />
            </div>
          )}
          <input
            id={inputId}
            type={type}
            ref={ref}
            className={cn(
              "flex h-8.5 w-full rounded-lg border border-line bg-surface px-3 py-1 text-xs text-ink shadow-xs transition-colors file:border-0 file:bg-transparent file:text-xs file:font-medium placeholder:text-ink-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:border-accent disabled:cursor-not-allowed disabled:opacity-50",
              Icon && "pl-9",
              error && "border-[var(--danger)] focus-visible:ring-[var(--danger)]",
              className
            )}
            {...props}
          />
        </div>
        {!error && helperText && (
          <p className="text-[11px] text-ink-3 leading-relaxed">{helperText}</p>
        )}
      </div>
    );
  }
);
Input.displayName = "Input";

export { Input };
