import * as React from "react";
import { cn } from "../../lib/utils";

const Table = React.forwardRef(({ className, ...props }, ref) => (
  <div className="relative w-full overflow-auto rounded-xl border border-line bg-surface shadow-xs">
    <table
      ref={ref}
      className={cn("w-full caption-bottom text-xs", className)}
      {...props}
    />
  </div>
));
Table.displayName = "Table";

const TableHeader = React.forwardRef(({ className, ...props }, ref) => (
  <thead
    ref={ref}
    className={cn(
      "border-b border-line bg-sunken/60 text-ink-3 [&_tr]:border-b-0",
      className
    )}
    {...props}
  />
));
TableHeader.displayName = "TableHeader";

const TableBody = React.forwardRef(({ className, ...props }, ref) => (
  <tbody
    ref={ref}
    className={cn("[&_tr:last-child]:border-0", className)}
    {...props}
  />
));
TableBody.displayName = "TableBody";

const TableFooter = React.forwardRef(({ className, ...props }, ref) => (
  <tfoot
    ref={ref}
    className={cn("border-t border-line bg-sunken/50 font-medium text-ink", className)}
    {...props}
  />
));
TableFooter.displayName = "TableFooter";

const TableRow = React.forwardRef(
  ({ className, onClick, isSelected = false, ...props }, ref) => (
    <tr
      ref={ref}
      onClick={onClick}
      className={cn(
        "border-b border-line/60 transition-colors duration-100 hover:bg-sunken/40 data-[state=selected]:bg-accent-tint",
        isSelected && "bg-accent-tint/60",
        onClick && "cursor-pointer",
        className
      )}
      {...props}
    />
  )
);
TableRow.displayName = "TableRow";

const TableHead = React.forwardRef(({ className, align = "left", ...props }, ref) => (
  <th
    ref={ref}
    className={cn(
      "h-9 px-4 text-xs font-semibold uppercase tracking-wider text-ink-3 [&:has([role=checkbox])]:pr-0",
      align === "right" ? "text-right" : align === "center" ? "text-center" : "text-left",
      className
    )}
    {...props}
  />
));
TableHead.displayName = "TableHead";

const TableCell = React.forwardRef(
  ({ className, align = "left", mono = false, ...props }, ref) => (
    <td
      ref={ref}
      className={cn(
        "p-3.5 px-4 align-middle [&:has([role=checkbox])]:pr-0 text-ink text-xs",
        align === "right" ? "text-right" : align === "center" ? "text-center" : "text-left",
        mono && "font-mono tabular text-[11px] text-ink-2",
        className
      )}
      {...props}
    />
  )
);
TableCell.displayName = "TableCell";

const TableCaption = React.forwardRef(({ className, ...props }, ref) => (
  <caption
    ref={ref}
    className={cn("mt-4 text-xs text-ink-3", className)}
    {...props}
  />
));
TableCaption.displayName = "TableCaption";

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
};
