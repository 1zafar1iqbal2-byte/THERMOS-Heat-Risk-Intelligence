"use client";
import { useState } from "react";
import { ScenarioT } from "../lib/api";
import { fmt, fmtDelta, classColor } from "../lib/utils";

export default function ScenarioPanel({
  scenarioTypes,
  scenarios,
  baselineRisk,
  onCreate,
  loading,
  error,
}: {
  scenarioTypes: { type: string; label: string; description: string; params: Record<string, unknown> }[];
  scenarios: ScenarioT[];
  baselineRisk: number | null;
  onCreate: (type: string, params: Record<string, unknown>) => void;
  loading: boolean;
  error: string | null;
}) {
  const [type, setType] = useState("shift_window");
  const [sh, setSh] = useState(8);
  const [eh, setEh] = useState(12);
  const [dhi, setDhi] = useState(8);
  const [dwb, setDwb] = useState(2);
  const [altLat, setAltLat] = useState(24.4539);
  const [altLon, setAltLon] = useState(54.3773);
  const [capKw, setCapKw] = useState(50);
  const [tgtRed, setTgtRed] = useState(8);

  function submit() {
    if (type === "shift_window") onCreate(type, { start_hour: sh, end_hour: eh });
    else if (type === "add_cooling") onCreate(type, { heat_index_reduction: dhi, wet_bulb_reduction: dwb });
    else if (type === "alternate_site") onCreate(type, { lat: altLat, lon: altLon });
    else if (type === "cooling_strategy") onCreate(type, { cooling_capacity_kw: capKw, target_heat_reduction: tgtRed });
  }

  return (
    <div className="panel p-4">
      <div className="panel-header">Scenario Simulator</div>

      <div className="mt-2 flex flex-wrap gap-1.5">
        {scenarioTypes.map((s) => (
          <button
            key={s.type}
            onClick={() => setType(s.type)}
            className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
              type === s.type
                ? "border-sky-500 bg-sky-500/20 text-sky-300"
                : "border-edge text-muted hover:border-sky-600/50 hover:text-ink"
            }`}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div className="mt-3 flex flex-wrap items-end gap-3 text-sm">
        {type === "shift_window" && (
          <>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Start hour</span>
              <input type="number" min={0} max={23} value={sh} onChange={(e) => setSh(Number(e.target.value))} className="mt-0.5 w-20 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">End hour</span>
              <input type="number" min={0} max={23} value={eh} onChange={(e) => setEh(Number(e.target.value))} className="mt-0.5 w-20 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
          </>
        )}
        {type === "add_cooling" && (
          <>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Δ Heat Index</span>
              <input type="number" value={dhi} onChange={(e) => setDhi(Number(e.target.value))} className="mt-0.5 w-20 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Δ Wet Bulb</span>
              <input type="number" value={dwb} onChange={(e) => setDwb(Number(e.target.value))} className="mt-0.5 w-20 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
          </>
        )}
        {type === "alternate_site" && (
          <>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Latitude</span>
              <input type="number" step={0.0001} value={altLat} onChange={(e) => setAltLat(Number(e.target.value))} className="mt-0.5 w-28 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Longitude</span>
              <input type="number" step={0.0001} value={altLon} onChange={(e) => setAltLon(Number(e.target.value))} className="mt-0.5 w-28 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
          </>
        )}
        {type === "cooling_strategy" && (
          <>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Capacity (kW)</span>
              <input type="number" value={capKw} onChange={(e) => setCapKw(Number(e.target.value))} className="mt-0.5 w-20 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
            <label className="text-muted">
              <span className="block text-[10px] uppercase tracking-wide">Δ Heat (°C)</span>
              <input type="number" value={tgtRed} onChange={(e) => setTgtRed(Number(e.target.value))} className="mt-0.5 w-20 rounded-md border border-edge bg-base px-2 py-1 font-mono text-ink" />
            </label>
          </>
        )}
        <button
          onClick={submit}
          disabled={loading}
          className="rounded-md bg-emerald-600 px-4 py-1.5 text-sm font-medium text-white transition hover:bg-emerald-500 disabled:opacity-40"
        >
          {loading ? "Simulating…" : "Simulate"}
        </button>
      </div>

      <div className="mt-2 font-mono text-[10px] text-muted/70">
        baseline: <span className="text-ink">{baselineRisk != null ? fmt(baselineRisk) : "—"}</span>
        {"  ·  "}delta = predicted − baseline (negative = safer)
      </div>

      {error && (
        <div className="mt-2 rounded-md border border-red-500/40 bg-red-500/10 p-2 text-xs text-red-300">{error}</div>
      )}

      {/* Baseline vs alternatives — side by side comparison */}
      <div className="mt-3 max-h-56 space-y-1.5 overflow-y-auto scrollbar-thin">
        {scenarios.length === 0 && (
          <div className="py-4 text-center text-xs text-muted/50">No scenarios yet. Run one above, or ask the agent.</div>
        )}
        {scenarios.map((s) => {
          const safer = s.risk_delta < 0;
          return (
            <div key={s.id} className="rounded-md border border-edge bg-base/40 p-2.5">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs font-medium text-ink">{s.type}</span>
                <span className="font-mono text-xs">
                  <span className="text-ink">{fmt(s.predicted_risk)}</span>
                  <span className={`ml-1.5 ${safer ? "text-emerald-400" : "text-red-400"}`}>
                    ({fmtDelta(s.risk_delta)})
                  </span>
                </span>
              </div>
              <div className="mt-1 text-[11px] text-muted">{s.explanation}</div>
              {s.energy_impact && (
                <div className="mt-1 rounded bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-300/80">
                  energy: ~{fmt(s.energy_impact.estimated_energy_kwh, " kWh", 1)} · {s.energy_impact.note.substring(0, 60)}
                </div>
              )}
              {/* Visual delta bar */}
              <div className="mt-1.5 flex items-center gap-1.5">
                <span className="font-mono text-[9px] text-muted/50">{fmt(baselineRisk ?? 0)}</span>
                <div className="relative h-1.5 flex-1 rounded-full bg-base">
                  <div
                    className="absolute h-full rounded-full"
                    style={{
                      left: "50%",
                      width: `${Math.min(50, Math.abs(s.risk_delta))}%`,
                      transform: safer ? "translateX(-100%)" : "none",
                      backgroundColor: safer ? "#10b981" : "#ef4444",
                    }}
                  />
                  <div className="absolute left-1/2 top-0 h-full w-px bg-muted/40" />
                </div>
                <span className="font-mono text-[9px] text-muted/50">{fmt(s.predicted_risk)}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
