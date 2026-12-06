import React from "react";

export function PageContainer({ children, className = "space-y-12" }) {
  return (
    <div className={`w-full min-w-0 ${className}`}>
      {children}
    </div>
  );
}
