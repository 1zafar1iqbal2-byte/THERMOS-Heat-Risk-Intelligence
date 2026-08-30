"use client";
import { AnalysisT, CorrelationT } from "../lib/api";
import { fmt } from "../lib/utils";

function CorrelationBar({ name, corr }: { name: string; corr: CorrelationT }) {
  const r = corr.coefficient;
  if (r === null) return null;
  const pct = Math.abs(r) * 50;
  const isNeg = r < 0;
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-28 truncate text-muted">{name}</span>
      <div className="relative h-2 flex-1 rounded-full bg-base">
        <div className="absolute left-1/2 top-0 h-full w-px bg-muted/30" />
        <div
          className="absolute h-full rounded-full"
          style={{
            left: isNeg ? `${50 - pct}%` : "50%",
            width: `${pct}%`,
            backgroundColor: isNeg ? "#3b82f6" : "#f97316",
          }}
        />
      </div>
      <span className="w-14 font-mono text-ink">r={fmt(r, "", 2)}</span>
      <span className="w-20 text-[10px] text-muted/70">{corr.strength}</span>
    </div>
  );
}

export default function AnalysisPanel({
  analysis,
  loading,
  error,
}: {
  analysis: AnalysisT | null;
  loading: boolean;
  error: string | null;
}) {
  return (
    <div className="panel p-4">
      <div className="panel-header">How Conditions Connect</div>

      {loading && (
        <div className="mt-3 space-y-2">
          <div className="skeleton h-6 w-full" />
          <div className="skeleton h-6 w-3/4" />
          <div className="skeleton h-6 w-2/3" />
        </div>
      )}

      {error && (
        <div className="mt-3 rounded-md border border-red-500/40 bg-red-500/10 p-2 text-xs text-red-300">
          {error}
        </div>
      )}

      {analysis && !loading && !error && (
        <div className="mt-3">
          {analysis.sample_size < 3 ? (
            <div className="text-xs text-muted">Insufficient data for correlation analysis.</div>
          ) : (
            <>
              <div className="mb-1 text-[10px] text-muted/70">
                Sample size: {analysis.sample_size} hourly readings · {analysis.time_frame}
              </div>

              {/* Correlations */}
              <div className="space-y-1.5">
                {Object.entries(analysis.correlations).map(([key, corr]) => (
                  <CorrelationBar key={key} name={key.replace(/_/g, " ")} corr={corr} />
                ))}
              </div>

              {/* Impact chain */}
              <div className="mt-3 border-t border-edge pt-2">
                <div className="mb-1 text-[10px] uppercase tracking-wide text-muted/60">
                  Impact Chain
                </div>
                <div className="flex items-center gap-1 overflow-x-auto scrollbar-thin">
                  {analysis.impact_graph.map((node, i) => (
                    <div key={i} className="flex items-center gap-1">
                      {i > 0 && <span className="text-muted/40">→</span>}
                      <div className="flex min-w-[80px] flex-col items-center rounded-md border border-edge bg-base/40 px-2 py-1.5 text-center">
                        <div className="text-[10px] font-medium text-ink">{node.node}</div>
                        <div className="font-mono text-xs text-muted">
                          {fmt(node.value, node.unit)}
                        </div>
                        {node.correlation !== undefined && node.correlation !== null && (
                          <div className="font-mono text-[9px] text-muted/50">
                            r={fmt(node.correlation, "", 2)}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="mt-2 rounded-md border border-amber-500/30 bg-amber-500/5 p-1.5 text-[10px] text-amber-300/80">
                {analysis.disclaimer}
              </div>
            </>
          )}
        </div>
      )}

      {!analysis && !loading && !error && (
        <div className="mt-3 text-xs text-muted/50">Select a location to see correlations.</div>
      )}
    </div>
  );
}
