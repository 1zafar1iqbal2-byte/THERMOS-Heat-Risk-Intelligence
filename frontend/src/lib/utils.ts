export const RISK_COLORS: Record<string, string> = {
  Low: "#10b981",
  Moderate: "#f59e0b",
  High: "#f97316",
  Extreme: "#ef4444",
};

export function classColor(c: string | null | undefined): string {
  return (c && RISK_COLORS[c]) || "#7c89a0";
}

// Clean number formatting — no floating-point noise, proper units.
export function fmt(v: number | null | undefined, suffix = "", dp = 1): string {
  if (v == null || Number.isNaN(v)) return "—";
  const r = Math.round(v * 10 ** dp) / 10 ** dp;
  return `${r}${suffix}`;
}

export function fmtInt(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  return String(Math.round(v));
}

// Signed format for deltas (negative = safer)
export function fmtDelta(v: number | null | undefined): string {
  if (v == null || Number.isNaN(v)) return "—";
  const r = Math.round(v * 10) / 10;
  return `${r > 0 ? "+" : ""}${r}`;
}

// RGBA helper for glows
export function rgba(hex: string, a: number): string {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${a})`;
}

export function classText(c: string | null | undefined): string {
  switch (c) {
    case "Low":
      return "text-emerald-400";
    case "Moderate":
      return "text-amber-400";
    case "High":
      return "text-orange-400";
    case "Extreme":
      return "text-red-400";
    default:
      return "text-slate-400";
  }
}

export function classBorder(c: string | null | undefined): string {
  switch (c) {
    case "Low":
      return "border-emerald-500/40";
    case "Moderate":
      return "border-amber-500/40";
    case "High":
      return "border-orange-500/40";
    case "Extreme":
      return "border-red-500/40";
    default:
      return "border-slate-600/40";
  }
}
