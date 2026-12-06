import * as React from "react";
import { cva } from "class-variance-authority";
import { cn } from "../../lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-accent focus:ring-offset-2 tabular",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-ink text-surface shadow hover:bg-ink/80",
        secondary:
          "border-line bg-sunken text-ink hover:bg-sunken/80",
        destructive:
          "border-transparent bg-[var(--danger)]/15 text-[var(--danger)] hover:bg-[var(--danger)]/20 border border-[var(--danger)]/30",
        outline:
          "border-line text-ink hover:bg-sunken",
        success:
          "border-transparent bg-[var(--success)]/15 text-[var(--success)] border border-[var(--success)]/30",
        warning:
          "border-transparent bg-[var(--warning)]/15 text-[var(--warning)] border border-[var(--warning)]/30",
        accent:
          "border-transparent bg-accent-tint text-accent border border-accent/20",
        kms:
          "border-transparent bg-purple-500/10 text-purple-700 dark:text-purple-300 border border-purple-500/30",
        forensic:
          "border-line bg-surface font-mono text-[11px] text-ink-2 shadow-xs",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

function Badge({ className, variant, dot = false, pulse = false, children, ...props }) {
  const dotColor = {
    success: "bg-[var(--success)]",
    destructive: "bg-[var(--danger)]",
    warning: "bg-[var(--warning)]",
    accent: "bg-accent",
    kms: "bg-purple-500",
    default: "bg-ink",
    secondary: "bg-ink-3",
  }[variant] || "bg-accent";

  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props}>
      {dot && (
        <span className="relative flex h-2 w-2 mr-0.5">
          {pulse && (
            <span
              className={cn(
                "animate-ping absolute inline-flex h-full w-full rounded-full opacity-75",
                dotColor
              )}
            />
          )}
          <span className={cn("relative inline-flex rounded-full h-2 w-2", dotColor)} />
        </span>
      )}
      {children}
    </div>
  );
}

export { Badge, badgeVariants };
