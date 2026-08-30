"use client";
import { AnomalyT } from "../lib/api";
import { fmt } from "../lib/utils";
import InfoTooltip from "./InfoTooltip";

export default function AnomalyPanel({
  anomaly,
  loading,
  error,
}: {
  anomaly: AnomalyT | null;
  loading: boolean;
  error: string | null;
}) {
  const score = anomaly?.anomaly_score ?? 0;
  const isAnom = anomaly?.is_anomalous ?? false;
  const color = isAnom ? "#ef4444" : score > 50 ? "#f59e0b" : "#10b981";

  return (
    <div className="panel p-4">
      <div className="panel-header">Unusual Conditions</div>

      {loading && <div className="mt-3 skeleton h-16 w-full" />}

      {error && (
        <div className="mt-3 rounded-md border border-red-500/40 bg-red-500/10 p-2 text-xs text-red-300">
          {error}
        </div>
      )}

      {anomaly && !loading && !error && (
        <div className="mt-3">
          <div className="flex items-center gap-3">
            <div className="relative flex h-14 w-14 items-center justify-center">
              <svg width="56" height="56" viewBox="0 0 56 56">
                <circle cx="28" cy="28" r="22" fill="none" stroke="#1e2738" strokeWidth="4" />
                <circle
                  cx="28"
                  cy="28"
                  r="22"
                  fill="none"
                  stroke={color}
                  strokeWidth="4"
                  strokeLinecap="round"
                  strokeDasharray={`${(score / 100) * 138} 138`}
                  transform="rotate(-90 28 28)"
                  style={{ transition: "stroke-dasharray 0.5s" }}
                />
              </svg>
              <span className="absolute font-display text-sm font-bold" style={{ color }}>
                {fmt(score, "", 0)}
              </span>
            </div>
            <div className="flex-1">
              <div className={`text-sm font-semibold ${isAnom ? "text-red-400" : "text-emerald-400"}`}>
                {isAnom ? "Anomaly Detected" : "Normal"}
              </div>
              <div className="flex items-center gap-1 text-[10px] text-muted/70">
                <span>Why this is flagged</span>
                <InfoTooltip
                  label="Anomaly Detection — z_score_v0.1"
                  detail={
                    <div>
                      <p className="mb-1">
                        <strong className="text-ink">Statistical z-score against the 24-hour baseline.</strong>
                      </p>
                      <p className="mb-1">
                        Each feature (heat_index, wet_bulb, aqi, humidity) is compared to its daily mean and standard deviation:
                      </p>
                      <p className="mb-1 font-mono text-[9px]">z = (value - mean) / std</p>
                      <p className="mb-1">An anomaly is flagged when |z| {">"} 2.0 (more than 2 standard deviations from the daily norm).</p>
                      <p>Anomaly score (0-100) = min(100, max_z × 25)</p>
                      <p className="mt-1">Method: {anomaly.method}</p>
                    </div>
                  }
                />
              </div>
            </div>
          </div>

          {/* Feature breakdown */}
          <div className="mt-3 space-y-1">
            {Object.entries(anomaly.features).map(([name, feat]) => (
              <div key={name} className="flex items-center justify-between text-[11px]">
                <span className="text-muted">{name.replace(/_/g, " ")}</span>
                <span className="font-mono text-ink">
                  {fmt(feat.value)} (z={fmt(feat.z_score, "", 2)})
                </span>
                {feat.is_anomalous && (
                  <span className="rounded bg-red-500/20 px-1 text-[9px] text-red-300">!</span>
                )}
              </div>
            ))}
          </div>

          <div className="mt-2 text-[10px] text-muted/60">
            μ / σ from 24h baseline (n={anomaly.sample_size})
          </div>
          <div className="mt-1 text-[10px] text-muted/70">{anomaly.explanation}</div>
        </div>
      )}

      {!anomaly && !loading && !error && (
        <div className="mt-3 text-xs text-muted/50">Select a location to detect anomalies.</div>
      )}
    </div>
  );
}
