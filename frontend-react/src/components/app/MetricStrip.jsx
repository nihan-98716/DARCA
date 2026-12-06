import React from "react";

export function MetricStrip({ metrics = [] }) {
  return (
    <div className="border border-line rounded bg-surface grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 divide-y lg:divide-y-0 lg:divide-x divide-line">
      {metrics.map((m) => (
        <div key={m.label} className="p-3.5 flex flex-col gap-1">
          <span className="text-[12px] leading-[16px] text-ink-3 truncate">
            {m.label}
          </span>
          <div className="flex items-baseline gap-2 flex-wrap">
            <span className="text-[24px] leading-[30px] tabular text-ink font-mono font-medium">
              {m.value}
            </span>
            {m.delta && (
              <span
                className={`text-[11px] tabular ${
                  m.deltaType === "positive"
                    ? "text-[var(--success)]"
                    : m.deltaType === "negative"
                    ? "text-[var(--danger)]"
                    : "text-ink-3"
                }`}
              >
                {m.delta}
              </span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
