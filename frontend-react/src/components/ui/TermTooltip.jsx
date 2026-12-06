import React from "react";

export function TermTooltip({
  term,
  definition,
  children,
  className = "",
  underline = true,
  delay = true,
}) {
  const content = children || term;
  return (
    <span className="relative group/term inline-flex items-center">
      <span
        tabIndex={0}
        className={`${
          underline ? "border-b border-dotted border-ink-3 cursor-help" : "cursor-default"
        } outline-none focus-visible:ring-1 focus-visible:ring-accent ${className}`}
        aria-label={`${typeof content === "string" ? content : term}: ${definition}`}
      >
        {content}
      </span>
      <span
        role="tooltip"
        className={`absolute left-1/2 -translate-x-1/2 bottom-full mb-1.5 opacity-0 pointer-events-none group-hover/term:opacity-100 group-focus-within/term:opacity-100 transition-opacity duration-150 ${
          delay ? "delay-[400ms]" : ""
        } flex items-center px-2.5 py-1.5 rounded bg-ink text-canvas text-[11px] font-sans leading-tight shadow-md z-40 max-w-[260px] text-center whitespace-normal`}
      >
        {definition}
      </span>
    </span>
  );
}
