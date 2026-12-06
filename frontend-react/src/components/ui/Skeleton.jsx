import React from "react";

export function Skeleton({ className = "" }) {
  return (
    <div
      className={`animate-pulse bg-line/60 rounded ${className}`}
      aria-hidden="true"
    />
  );
}
