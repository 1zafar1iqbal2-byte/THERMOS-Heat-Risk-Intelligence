"use client";
import { SatelliteT, StreetContextT } from "../lib/api";
import { fmt } from "../lib/utils";
import InfoTooltip from "./InfoTooltip";

export default function ContextPanel({
  satellite,
  street,
  loading,
  error,
}: {
  satellite: SatelliteT | null;
  street: StreetContextT | null;
  loading: boolean;
  error: string | null;
}) {
  return (
    <div className="panel p-4">
      <div className="panel-header">Surface Context</div>

      {loading && <div className="mt-3 skeleton h-20 w-full" />}

      {error && (
        <div className="mt-3 rounded-md border border-red-500/40 bg-red-500/10 p-2 text-xs text-red-300">
          {error}
        </div>
      )}

      {satellite && !loading && !error && (
        <div className="mt-3">
          {satellite.available ? (
            <div>
              <div className="flex items-center gap-2 text-xs">
                <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] text-emerald-300">
                  satellite available
                </span>
                {satellite.image_year && (
                  <span className="font-mono text-[10px] text-muted/60">image: {satellite.image_year}</span>
                )}
              </div>

              <div className="mt-2 text-[10px] uppercase tracking-wide text-muted/60">
                Surface Composition
              </div>
              <div className="mt-1 space-y-1">
                {Object.entries(satellite.segments).map(([name, pct]) => (
                  <div key={name} className="flex items-center gap-2 text-xs">
                    <span className="w-24 truncate text-muted">{name}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-base">
                      <div
                        className="h-full rounded-full"
                        style={{ width: `${pct}%`, backgroundColor: pct > 50 ? "#f97316" : "#3b82f6" }}
                      />
                    </div>
                    <span className="w-12 font-mono text-ink">{fmt(pct, "%", 1)}</span>
                  </div>
                ))}
              </div>

              {satellite.image_dimensions && (
                <div className="mt-1 font-mono text-[10px] text-muted/50">
                  {satellite.image_dimensions.width}×{satellite.image_dimensions.height}px
                  {satellite.has_original_image && " · original image available"}
                </div>
              )}
            </div>
          ) : (
            <div className="mt-2 text-xs text-muted/60">{satellite.note}</div>
          )}
        </div>
      )}

      {satellite && !loading && !error && satellite.available && street && !street.available && (
        <div className="mt-2 flex items-center gap-1 border-t border-edge pt-2">
          <span className="text-[10px] text-muted/50">Street-level imagery</span>
          <InfoTooltip
            label="Street View availability"
            detail={<div className="text-muted">{street.note} No data has been fabricated.</div>}
          />
        </div>
      )}

      {!satellite && !street && !loading && !error && (
        <div className="mt-3 text-xs text-muted/50">Select a location for context data.</div>
      )}
    </div>
  );
}
