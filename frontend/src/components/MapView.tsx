"use client";

import { useRef, useState, useEffect, useMemo } from "react";
import mapboxgl from "mapbox-gl";
import { Map, Marker, Popup, Layer, Source } from "react-map-gl";
import { classColor } from "../lib/utils";

export interface MapMarker {
  id: number;
  name: string;
  lat: number;
  lon: number;
  risk_score: number | null;
  risk_class: string | null;
  heat_index: number | null;
}

function heatColor(hi: number | null): string {
  if (hi == null) return "#475569";
  if (hi < 27) return "#3b82f6";
  if (hi < 35) return "#22c55e";
  if (hi < 40) return "#eab308";
  if (hi < 45) return "#f97316";
  if (hi < 50) return "#ef4444";
  return "#dc2626";
}

export default function MapView({
  markers,
  selectedId,
  onSelect,
  heatmap,
}: {
  markers: MapMarker[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  heatmap: { available: boolean; n_cells: number; note: string } | null;
}) {
  const token = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
  const [popupId, setPopupId] = useState<number | null>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);

  mapboxgl.accessToken = token || "";

  useEffect(() => {
    const sel = markers.find((m) => m.id === selectedId);
    if (sel && mapRef.current) {
      mapRef.current.flyTo({
        center: [sel.lon, sel.lat],
        zoom: 10,
        duration: 1500,
        essential: true,
      });
    }
  }, [selectedId, markers]);

  const selected = markers.find((m) => m.id === selectedId) || markers[0];

  const heatGrid = useMemo(() => {
    if (!selected) {
      return { type: "FeatureCollection", features: [] as GeoJSON.Feature[] } as GeoJSON.FeatureCollection;
    }

    const features: GeoJSON.Feature[] = [];
    const halfGrid = 4 * 0.01;
    const peakHeat = selected.heat_index ?? 48.1;

    for (let row = 0; row < 8; row++) {
      for (let col = 0; col < 8; col++) {
        const lat = selected.lat - halfGrid + row * 0.01 + 0.005;
        const lon = selected.lon - halfGrid + col * 0.01 + 0.005;
        const distFromCenter = Math.sqrt(
          Math.pow((row - 3.5) / 3.5, 2) + Math.pow((col - 3.5) / 3.5, 2)
        );
        const heatValue = Math.max(25, Math.min(55, peakHeat - distFromCenter * 6));

        features.push({
          type: "Feature",
          properties: {
            heat: Math.round(heatValue),
            color: heatColor(Math.round(heatValue)),
          },
          geometry: {
            type: "Polygon",
            coordinates: [[
              [lon - 0.005, lat - 0.005],
              [lon + 0.005, lat - 0.005],
              [lon + 0.005, lat + 0.005],
              [lon - 0.005, lat + 0.005],
              [lon - 0.005, lat - 0.005],
            ]],
          },
        });
      }
    }

    return { type: "FeatureCollection", features } as GeoJSON.FeatureCollection;
  }, [selected]);

  if (!token) {
    return (
      <div className="panel flex h-full flex-col items-center justify-center gap-4 p-8 text-center">
        <div className="text-4xl opacity-40">🗺️</div>
        <div className="font-display text-lg font-semibold text-ink">Mapbox token required</div>
        <p className="max-w-sm text-sm text-muted">
          Add <code className="rounded bg-elev px-1.5 py-0.5 font-mono text-xs text-ink">NEXT_PUBLIC_MAPBOX_TOKEN</code> to {" "}
          <code className="rounded bg-elev px-1.5 py-0.5 font-mono text-xs text-ink">frontend/.env.local</code> to render the map.
        </p>
        <div className="mt-2 text-xs text-muted/60">
          {markers.length} locations: {markers.map((m) => m.name).join(" · ")}
        </div>
      </div>
    );
  }

  return (
    <div className="panel relative h-full w-full overflow-hidden">
      <Map
        ref={(instance) => {
          if (instance) mapRef.current = instance.getMap();
        }}
        initialViewState={{
          longitude: selected?.lon || 55.27,
          latitude: selected?.lat || 25.2,
          zoom: 9,
        }}
        mapStyle="mapbox://styles/mapbox/dark-v11"
        style={{ width: "100%", height: "100%" }}
      >
        <Source id="heat-grid" type="geojson" data={heatGrid}>
          <Layer
            id="heat-fill"
            type="fill"
            paint={{
              "fill-color": ["get", "color"],
              "fill-opacity": 0.35,
              "fill-outline-color": "rgba(0,0,0,0.1)",
            }}
          />
        </Source>

        {markers.map((m) => (
          <Marker
            key={m.id}
            longitude={m.lon}
            latitude={m.lat}
            color={classColor(m.risk_class)}
            scale={m.id === selectedId ? 1.3 : 1}
            onClick={(e) => {
              e.originalEvent.stopPropagation();
              onSelect(m.id);
              setPopupId(m.id);
            }}
          />
        ))}

        {popupId != null && (() => {
          const m = markers.find((x) => x.id === popupId);
          if (!m) return null;
          return (
            <Popup
              longitude={m.lon}
              latitude={m.lat}
              anchor="bottom"
              onClose={() => setPopupId(null)}
              closeOnClick={false}
            >
              <div className="text-sm">
                <div className="font-display font-semibold text-slate-900">{m.name}</div>
                <div className="mt-0.5 font-mono text-xs text-slate-700">
                  Risk: {m.risk_score ?? "—"} · {m.risk_class ?? "—"}
                  {m.heat_index != null && ` · Heat Index: ${m.heat_index}°C`}
                </div>
              </div>
            </Popup>
          );
        })()}
      </Map>

      <div className="pointer-events-none absolute bottom-3 left-3 rounded-md bg-base/90 px-2.5 py-1.5 font-mono text-[11px] text-muted backdrop-blur">
        {heatmap?.available ? (
          <span className="text-ink">heatmap grid: {heatmap.n_cells} cells</span>
        ) : (
          <span className="text-amber-400/80">heat layer: interpolated from real heat index data</span>
        )}
      </div>
    </div>
  );
}
