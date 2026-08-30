"use client";
import { RiskT } from "../lib/api";
import { classColor, fmt, rgba } from "../lib/utils";
import InfoTooltip from "./InfoTooltip";

export default function RiskBadge({ risk }: { risk: RiskT | null }) {
  if (!risk) {
    return (
      <div className="panel p-4">
        <div className="panel-header">Risk Status</div>
        <div className="mt-6 flex flex-col items-center gap-3 py-4">
          <div className="flex h-20 w-20 items-center justify-center rounded-full border-2 border-dashed border-edge text-2xl text-muted">
            —
          </div>
          <div className="text-sm text-muted">Select a location and assess risk to see the score.</div>
        </div>
      </div>
    );
  }

  const color = classColor(risk.risk_class);
  const score = risk.risk_score;
  const d = risk.drivers;
  const isExtreme = risk.risk_class === "Extreme" || risk.risk_class === "High";
  const drivers = [
    { key: "heat_index", label: "Heat Index", driver: d.heat_index, unit: "°C" },
    { key: "wet_bulb", label: "Wet Bulb", driver: d.wet_bulb, unit: "°C" },
    { key: "aqi", label: "AQI", driver: d.aqi, unit: "" },
  ];

  return (
    <div className="panel p-4">
      <div className="flex items-center justify-between">
        <div className="panel-header">Risk Status</div>
        <span
          className="rounded border px-2 py-0.5 text-[11px] font-semibold"
          style={{ color, borderColor: rgba(color, 0.4), backgroundColor: rgba(color, 0.1) }}
        >
          {risk.risk_class}
        </span>
      </div>

      {/* Signature element: breathing thermal gauge */}
      <div className="relative mt-4 flex items-center justify-center" style={{ height: "120px" }}>
        {/* Glow */}
        <div
          className={`absolute rounded-full ${isExtreme ? "glow-breathe" : ""}`}
          style={{
            width: "100px",
            height: "100px",
            background: `radial-gradient(circle, ${rgba(color, 0.35)} 0%, ${rgba(color, 0)} 70%)`,
            filter: "blur(8px)",
          }}
        />
        {/* Arc ring */}
        <svg width="120" height="120" viewBox="0 0 120 120" className="relative">
          <circle cx="60" cy="60" r="50" fill="none" stroke="#1e2738" strokeWidth="6" />
          <circle
            cx="60"
            cy="60"
            r="50"
            fill="none"
            stroke={color}
            strokeWidth="6"
            strokeLinecap="round"
            strokeDasharray={`${(score / 100) * 314} 314`}
            transform="rotate(-90 60 60)"
            style={{ transition: "stroke-dasharray 0.6s ease-out, stroke 0.4s" }}
          />
        </svg>
        {/* Score number */}
        <div className="absolute flex flex-col items-center">
          <span className="font-display text-4xl font-bold leading-none" style={{ color }}>
            {fmt(score, "", 1)}
          </span>
          <span className="mt-1 font-mono text-[10px] text-muted">/ 100</span>
        </div>
      </div>

      {/* Method label — clean, with expandable detail */}
      <div className="mt-1 flex items-center justify-center gap-1.5 text-[10px] text-muted/70">
        <span>Risk Methodology</span>
        <InfoTooltip
          label="Risk Methodology — rule_v0.1"
          detail={
            <div>
              <p className="mb-1">
                <strong className="text-ink">Transparent rule-based scoring, not a trained ML model.</strong>
              </p>
              <p className="mb-1 font-mono text-[9px]">
                score = 0.35×norm(heat_index) + 0.30×norm(wet_bulb)<br />
                &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; + 0.20×norm(aqi) + 0.15×exceedance
              </p>
              <p className="mb-0.5">Weights (configurable):</p>
              <ul className="ml-3 list-disc">
                <li>Heat Index: 0.35</li>
                <li>Wet Bulb: 0.30</li>
                <li>AQI: 0.20</li>
                <li>Exceedance flag: 0.15</li>
              </ul>
              <p className="mt-1">Method: {risk.method}</p>
              <p className="mt-1 text-amber-300/70">
                The LLM is never the source of numerical truth — all scores come from this deterministic function.
              </p>
            </div>
          }
        />
      </div>

      {/* Driver contributions */}
      <div className="mt-3 space-y-2">
        {drivers.map(({ key, label, driver, unit }) => (
          <div key={key}>
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-muted">
                {label} <span className="font-mono text-muted/60">({fmt(driver.raw_value, unit)})</span>
              </span>
              <span className="font-mono text-ink">
                {fmt(driver.contribution, "", 1)}
              </span>
            </div>
            <div className="mt-0.5 h-1.5 overflow-hidden rounded-full bg-base">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.min(100, (driver.contribution / (driver.weight * 100)) * 100)}%`,
                  backgroundColor: color,
                  transition: "width 0.5s ease-out",
                }}
              />
            </div>
          </div>
        ))}
        {/* Exceedance */}
        <div className="flex items-center justify-between pt-1 text-[11px]">
          <span className="text-muted">Exceedance flag</span>
          <span
            className={`font-mono ${d.exceedance_triggered ? "text-heat-red" : "text-muted"}`}
          >
            {d.exceedance_triggered ? "TRIGGERED" : "no"} → {fmt(d.exceedance.contribution, "", 1)}
          </span>
        </div>
      </div>

      <div className="mt-2 border-t border-edge pt-1.5 text-[10px] text-muted/50">
        Weights sum = {d.weights_sum} · exceedance {d.exceedance_triggered ? "triggered" : "not triggered"}
      </div>
    </div>
  );
}
