import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { cn } from "../../lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-xs font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 select-none cursor-pointer",
  {
    variants: {
      variant: {
        default:
          "bg-[var(--btn-primary-bg)] text-[var(--btn-primary-text)] shadow hover:bg-[var(--btn-primary-hover)] active:scale-[0.98]",
        primary:
          "bg-[var(--btn-primary-bg)] text-[var(--btn-primary-text)] shadow hover:bg-[var(--btn-primary-hover)] active:scale-[0.98]",
        destructive:
          "bg-[var(--danger)] text-white shadow-sm hover:bg-[var(--danger)]/90 active:scale-[0.98]",
        danger:
          "bg-[var(--danger)]/10 text-[var(--danger)] border border-[var(--danger)]/30 hover:bg-[var(--danger)]/20 active:scale-[0.98]",
        outline:
          "border border-line bg-surface shadow-xs hover:bg-sunken hover:text-ink text-ink-2",
        secondary:
          "bg-sunken text-ink border border-line/60 hover:bg-line/60 active:scale-[0.98]",
        ghost: "hover:bg-sunken hover:text-ink text-ink-2",
        link: "text-accent underline-offset-4 hover:underline",
        tertiary: "bg-transparent text-ink-2 hover:text-ink p-0 h-auto",
        brand:
          "bg-gradient-to-r from-accent to-[#157876] text-white shadow-sm hover:brightness-105 active:scale-[0.98]",
      },
      size: {
        default: "h-8 px-3.5 py-1.5",
        sm: "h-7 rounded-md px-2.5 text-[11px]",
        lg: "h-10 rounded-lg px-5 text-sm",
        icon: "h-8 w-8 p-0",
        "icon-sm": "h-7 w-7 p-0",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

const Button = React.forwardRef(
  (
    {
      className,
      variant,
      size,
      asChild = false,
      loading = false,
      children,
      disabled,
      ...props
    },
    ref
  ) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        disabled={disabled || loading}
        {...props}
      >
        {loading && <Loader2 className="h-3.5 w-3.5 animate-spin mr-1" />}
        {children}
      </Comp>
    );
  }
);
Button.displayName = "Button";

export { Button, buttonVariants };
