"use client";
import { useEffect, useRef, useState } from "react";
import { ObservationT, LocationT, GeoResult, geocode } from "../lib/api";
import { fmt } from "../lib/utils";

function Sparkline({ values, color, peak }: { values: number[]; color: string; peak: number | null }) {
  if (!values || values.length < 2) return <div className="font-mono text-[10px] text-muted/50">no 24h series</div>;
  const w = 280;
  const h = 48;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * w},${h - ((v - min) / range) * (h - 8) - 4}`)
    .join(" ");
  const peakX = peak != null ? (peak / (values.length - 1)) * w : -1;
  return (
    <svg width="100%" height={h} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
      <polyline points={pts} fill="none" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />
      {peakX >= 0 && peak != null && (
        <circle
          cx={peakX}
          cy={h - ((values[peak] - min) / range) * (h - 8) - 4}
          r="3"
          fill={color}
          stroke="#0b0f1a"
          strokeWidth="1"
        />
      )}
    </svg>
  );
}

export default function LocationPanel({
  locations,
  selectedId,
  onSelect,
  observation,
  onFetch,
  onAssess,
  onAddLocation,
  loading,
  error,
}: {
  locations: LocationT[];
  selectedId: number | null;
  onSelect: (id: number) => void;
  observation: ObservationT | null;
  onFetch: () => void;
  onAssess: () => void;
  onAddLocation: (name: string, lat: number, lon: number) => Promise<void>;
  loading: boolean;
  error: string | null;
}) {
  const [search, setSearch] = useState("");
  const [results, setResults] = useState<GeoResult[]>([]);
  const [searching, setSearching] = useState(false);
  const [showResults, setShowResults] = useState(false);
  const [geoLoading, setGeoLoading] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const timer = setTimeout(async () => {
      if (search.trim().length < 2) {
        setResults([]);
        return;
      }
      setSearching(true);
      try {
        setResults(await geocode(search));
      } catch {
        setResults([]);
      } finally {
        setSearching(false);
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) {
        setShowResults(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  async function selectResult(r: GeoResult) {
    setShowResults(false);
    setSearch("");
    setResults([]);
    await onAddLocation(r.name, r.lat, r.lon);
  }

  function useMyLocation() {
    setGeoLoading(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const { latitude, longitude } = pos.coords;
        try {
          // reverse geocode for a name
          const token = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
          let name = "My Location";
          if (token) {
            const url = `https://api.mapbox.com/geocoding/v5/mapbox.places/${longitude},${latitude}.json?access_token=${token}&limit=1`;
            const r = await fetch(url);
            if (r.ok) {
              const data = await r.json();
              if (data.features?.[0]?.text) name = data.features[0].text;
            }
          }
          await onAddLocation(name, latitude, longitude);
        } catch {
          await onAddLocation("My Location", latitude, longitude);
        } finally {
          setGeoLoading(false);
        }
      },
      () => {
        setGeoLoading(false);
        alert("Could not get your location. Check browser permissions.");
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }

  const metrics: { label: string; v: number | null; suffix: string }[] = [
    { label: "Temp", v: observation?.temperature ?? null, suffix: "°C" },
    { label: "Heat Index", v: observation?.heat_index ?? null, suffix: "°C" },
    { label: "Wet Bulb", v: observation?.wet_bulb ?? null, suffix: "°C" },
    { label: "Humidity", v: observation?.humidity ?? null, suffix: "%" },
    { label: "AQI", v: observation?.aqi ?? null, suffix: "" },
  ];

  return (
    <div className="panel p-4">
      <div className="panel-header">Location</div>

      {/* Search bar */}
      <div ref={searchRef} className="relative mt-2">
        <div className="flex gap-1.5">
          <input
            type="text"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setShowResults(true); }}
            onFocus={() => setShowResults(true)}
            placeholder="Search any location…"
            className="w-full rounded-md border border-edge bg-base px-2.5 py-1.5 text-sm text-ink placeholder:text-muted/40 focus:border-sky-500"
          />
          <button
            onClick={useMyLocation}
            disabled={geoLoading}
            title="Use my current location"
            className="flex items-center gap-1 rounded-md border border-edge bg-base px-2.5 py-1.5 text-xs text-muted transition hover:border-sky-600/50 hover:text-ink disabled:opacity-40"
          >
            {geoLoading ? "…" : "📍"}
          </button>
        </div>

        {/* Search results dropdown */}
        {showResults && (results.length > 0 || (searching && search.length >= 2)) && (
          <div className="absolute z-20 mt-1 w-full rounded-md border border-edge bg-panel shadow-xl">
            {searching && (
              <div className="px-3 py-2 text-xs text-muted">Searching…</div>
            )}
            {results.map((r, i) => (
              <button
                key={i}
                onClick={() => selectResult(r)}
                className="block w-full border-b border-edge/50 px-3 py-2 text-left transition last:border-0 hover:bg-elev/50"
              >
                <div className="text-sm font-medium text-ink">{r.name}</div>
                <div className="font-mono text-[10px] text-muted/70">
                  {r.lat.toFixed(4)}, {r.lon.toFixed(4)} · {r.place}
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Saved locations dropdown */}
      <select
        className="mt-2 w-full rounded-md border border-edge bg-base px-2.5 py-1.5 text-sm text-ink focus:border-sky-500"
        value={selectedId ?? ""}
        onChange={(e) => onSelect(Number(e.target.value))}
      >
        <option value="" disabled>Select a location…</option>
        {locations.map((l) => (
          <option key={l.id} value={l.id}>
            {l.name}
          </option>
        ))}
      </select>
      {selectedId != null && (
        <div className="mt-1 font-mono text-[10px] text-muted/60">
          {(() => { const l = locations.find((x) => x.id === selectedId); return l ? `${l.lat.toFixed(4)}, ${l.lon.toFixed(4)}` : ""; })()}
        </div>
      )}

      <div className="mt-3 flex gap-2">
        <button
          onClick={onFetch}
          disabled={loading || selectedId == null}
          className="flex-1 rounded-md bg-sky-600 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-sky-500 disabled:opacity-40"
        >
          {loading ? "Fetching…" : "Fetch Data"}
        </button>
        <button
          onClick={onAssess}
          disabled={loading || selectedId == null}
          className="flex-1 rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:opacity-40"
        >
          Assess Risk
        </button>
      </div>

      {error && (
        <div className="mt-3 rounded-md border border-red-500/40 bg-red-500/10 p-2.5 text-xs text-red-300">
          <span className="font-semibold">Data unavailable:</span> {error}
        </div>
      )}

      {loading && !observation && !error && (
        <div className="mt-3 space-y-2">
          <div className="skeleton h-16 w-full" />
          <div className="skeleton h-12 w-full" />
        </div>
      )}

      {observation && !error && (
        <div className="mt-3">
          <div className="grid grid-cols-5 gap-1.5">
            {metrics.map((m) => (
              <div key={m.label} className="rounded-md bg-base/60 p-2 text-center">
                <div className="text-[9px] uppercase tracking-wide text-muted">{m.label}</div>
                <div className="mt-0.5 font-mono text-base font-medium text-ink">
                  {fmt(m.v, m.suffix)}
                </div>
              </div>
            ))}
          </div>
          <div className="mt-2 flex items-center justify-between font-mono text-[10px] text-muted/70">
            <span>source: {observation.source}</span>
            <span className={observation.data_status === "ok" ? "text-emerald-400/70" : "text-amber-400/70"}>
              {observation.data_status}
            </span>
            <span>peak: h{observation.representative_hour ?? "—"}</span>
          </div>
          <div className="mt-2">
            <div className="text-[10px] uppercase tracking-wide text-muted/60">24h Heat Index</div>
            <Sparkline values={observation.series?.heat_index || []} color="#f97316" peak={observation.representative_hour} />
          </div>
        </div>
      )}
    </div>
  );
}
