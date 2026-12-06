import React from "react";
import { Badge } from "./Badge";
import { cn } from "../../lib/utils";

export function StatusLabel({ status = "valid", label, className = "" }) {
  const configs = {
    valid: {
      variant: "success",
      dot: true,
      pulse: false,
      text: label || "Certified intact",
    },
    tampered: {
      variant: "destructive",
      dot: true,
      pulse: true,
      text: label || "Anomaly detected",
    },
    warning: {
      variant: "warning",
      dot: true,
      pulse: true,
      text: label || "Modified / Caution",
    },
    neutral: {
      variant: "secondary",
      dot: true,
      pulse: false,
      text: label || "Pending verification",
    },
    active: {
      variant: "accent",
      dot: true,
      pulse: true,
      text: label || "Active signer",
    },
    kms: {
      variant: "kms",
      dot: true,
      pulse: false,
      text: label || "AWS KMS Sealed",
    },
  };

  const current = configs[status] || configs.neutral;

  return (
    <Badge
      variant={current.variant}
      dot={current.dot}
      pulse={current.pulse}
      className={cn("text-[11px] font-normal tracking-wide", className)}
    >
      {current.text}
    </Badge>
  );
}
