"use client";
import { useState } from "react";

export default function InfoTooltip({
  label,
  detail,
}: {
  label: string;
  detail: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <span
      className="relative inline-flex items-center"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1 text-[10px] text-muted/60 transition hover:text-muted"
        aria-label={label}
      >
        <span className="flex h-3.5 w-3.5 items-center justify-center rounded-full border border-edge text-[9px] leading-none">
          i
        </span>
      </button>
      {open && (
        <span className="absolute right-0 top-5 z-50 w-64 rounded-md border border-edge bg-panel p-3 text-[10px] leading-relaxed text-muted shadow-xl">
          <div className="mb-1 font-semibold text-ink">{label}</div>
          {detail}
        </span>
      )}
    </span>
  );
}
