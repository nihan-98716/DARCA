import React from "react";

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-baseline justify-between gap-4">
      <div>
        <h1 className="font-serif font-medium text-[36px] leading-[40px] tracking-[-0.01em] text-ink">
          {title}
        </h1>
        {subtitle && (
          <div className="flex items-center gap-2 mt-2 text-[14px] text-ink-2">
            {subtitle}
          </div>
        )}
      </div>
      {actions && (
        <div className="flex items-center gap-3 shrink-0">
          {actions}
        </div>
      )}
    </div>
  );
}
