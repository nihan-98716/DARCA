import { Toaster as Sonner, toast } from "sonner";

export function Toaster({ ...props }) {
  return (
    <Sonner
      className="toaster group"
      toastOptions={{
        classNames: {
          toast:
            "group toast group-[.toaster]:bg-surface group-[.toaster]:text-ink group-[.toaster]:border-line group-[.toaster]:shadow-lg group-[.toaster]:rounded-xl font-sans text-xs",
          description: "group-[.toast]:text-ink-3 text-[11px]",
          actionButton:
            "group-[.toast]:bg-accent group-[.toast]:text-white text-xs font-medium rounded-md",
          cancelButton:
            "group-[.toast]:bg-sunken group-[.toast]:text-ink text-xs font-medium rounded-md",
        },
      }}
      {...props}
    />
  );
}

export { toast };
