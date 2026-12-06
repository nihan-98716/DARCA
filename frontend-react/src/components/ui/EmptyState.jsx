import React from "react";
import { FolderLock } from "lucide-react";
import { Button } from "./Button";

export function EmptyState({
  icon: Icon = FolderLock,
  message = "No evidence in this case yet.",
  actionLabel,
  onAction,
  className = "",
}) {
  return (
    <div className={`py-12 px-4 flex flex-col items-center justify-center text-center gap-3 ${className}`}>
      {Icon && <Icon size={24} strokeWidth={1.5} className="text-ink-3 mb-1" />}
      <p className="text-[14px] leading-[22px] font-medium text-ink-2">{message}</p>
      {actionLabel && onAction && (
        <Button variant="primary" size="default" onClick={onAction} className="mt-1">
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
