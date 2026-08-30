"use client";
import { useCallback, useEffect, useState } from "react";
import dynamic from "next/dynamic";
import {
  AgentT,
  AnalysisT,
  AnomalyT,
  api,
  ConfigT,
  LocationT,
  ObservationT,
  RiskT,
  SatelliteT,
  ScenarioT,
  StreetContextT,
} from "../lib/api";

const MapView = dynamic(() => import("../components/MapView"), { ssr: false });
const LocationPanel = dynamic(() => import("../components/LocationPanel"), { ssr: false });
const RiskBadge = dynamic(() => import("../components/RiskBadge"), { ssr: false });
const AnomalyPanel = dynamic(() => import("../components/AnomalyPanel"), { ssr: false });
const AnalysisPanel = dynamic(() => import("../components/AnalysisPanel"), { ssr: false });
const ContextPanel = dynamic(() => import("../components/ContextPanel"), { ssr: false });
const ScenarioPanel = dynamic(() => import("../components/ScenarioPanel"), { ssr: false });
const ChatPanel = dynamic(() => import("../components/ChatPanel"), { ssr: false });

export default function Page() {
  const [config, setConfig] = useState<ConfigT | null>(null);
  const [locations, setLocations] = useState<LocationT[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [observation, setObservation] = useState<ObservationT | null>(null);
  const [risk, setRisk] = useState<RiskT | null>(null);
  const [scenarios, setScenarios] = useState<ScenarioT[]>([]);
  const [heatmap, setHeatmap] = useState<{ available: boolean; n_cells: number; note: string } | null>(null);
  const [riskMap, setRiskMap] = useState<Record<number, { risk_score: number; risk_class: string }>>({});
  const [obsLoading, setObsLoading] = useState(false);
  const [obsError, setObsError] = useState<string | null>(null);
  const [riskLoading, setRiskLoading] = useState(false);
  const [scnLoading, setScnLoading] = useState(false);
  const [scnError, setScnError] = useState<string | null>(null);
  const [agent, setAgent] = useState<AgentT | null>(null);
  const [agentLoading, setAgentLoading] = useState(false);
  const [agentError, setAgentError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisT | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [anomaly, setAnomaly] = useState<AnomalyT | null>(null);
  const [anomalyLoading, setAnomalyLoading] = useState(false);
  const [anomalyError, setAnomalyError] = useState<string | null>(null);
  const [satellite, setSatellite] = useState<SatelliteT | null>(null);
  const [satelliteLoading, setSatelliteLoading] = useState(false);
  const [satelliteError, setSatelliteError] = useState<string | null>(null);
  const [street, setStreet] = useState<StreetContextT | null>(null);

  // Track heat_index for all locations with observations
  const [heatMap, setHeatMap] = useState<Record<number, number>>({});

  useEffect(() => {
    api.config().then(setConfig).catch(() => {});
    api.locations().then((l) => {
      setLocations(l);
      if (l.length) setSelectedId(l[0].id);
    }).catch(() => {});
    api.dashboard().then((d) => {
      const m: Record<number, { risk_score: number; risk_class: string }> = {};
      const hm: Record<number, number> = {};
      d.forEach((x) => {
        if (x.risk_score != null && x.risk_class != null)
          m[x.id] = { risk_score: x.risk_score, risk_class: x.risk_class };
        if (x.heat_index != null) hm[x.id] = x.heat_index;
      });
      setRiskMap(m);
      setHeatMap(hm);
    }).catch(() => {});
  }, []);

  const loadData = useCallback(async (id: number) => {
    setObsLoading(true);
    setObsError(null);
    setObservation(null);
    setRisk(null);
    setAnalysis(null);
    setAnomaly(null);
    setSatellite(null);
    setStreet(null);
    try {
      const obs = await api.fetchObservation(id);
      setObservation(obs);
      const r = await api.assessRisk(id);
      setRisk(r);
      setRiskMap((prev) => ({ ...prev, [id]: { risk_score: r.risk_score, risk_class: r.risk_class } }));
    } catch (e) {
      setObsError(e instanceof Error ? e.message : String(e));
    } finally {
      setObsLoading(false);
    }
    api.listScenarios(id).then(setScenarios).catch(() => setScenarios([]));
    api.heatmap(id).then(setHeatmap).catch(() => setHeatmap(null));
    // Load analysis (Track 07)
    setAnalysisLoading(true);
    setAnalysisError(null);
    api.analysis(id).then(setAnalysis).catch((e) => setAnalysisError(e instanceof Error ? e.message : String(e))).finally(() => setAnalysisLoading(false));
    // Load anomaly (Track 05)
    setAnomalyLoading(true);
    setAnomalyError(null);
    api.anomaly(id).then(setAnomaly).catch((e) => setAnomalyError(e instanceof Error ? e.message : String(e))).finally(() => setAnomalyLoading(false));
    // Load context (Track 01)
    setSatelliteLoading(true);
    setSatelliteError(null);
    api.satellite(id).then(setSatellite).catch((e) => setSatelliteError(e instanceof Error ? e.message : String(e))).finally(() => setSatelliteLoading(false));
    api.streetContext(id).then(setStreet).catch(() => setStreet(null));
  }, []);

  useEffect(() => {
    if (selectedId != null) loadData(selectedId);
  }, [selectedId, loadData]);

  async function createScenario(type: string, params: Record<string, unknown>) {
    if (selectedId == null) return;
    setScnLoading(true);
    setScnError(null);
    try {
      await api.createScenario(selectedId, type, params);
      setScenarios(await api.listScenarios(selectedId));
    } catch (e) {
      setScnError(e instanceof Error ? e.message : String(e));
    } finally {
      setScnLoading(false);
    }
  }

  async function askAgent(query: string) {
    setAgentLoading(true);
    setAgentError(null);
    try {
      setAgent(await api.agentChat(query, selectedId ?? undefined));
      if (selectedId != null) setScenarios(await api.listScenarios(selectedId));
    } catch (e) {
      setAgentError(e instanceof Error ? e.message : String(e));
    } finally {
      setAgentLoading(false);
    }
  }

  const markers = locations.map((l) => ({
    id: l.id,
    name: l.name,
    lat: l.lat,
    lon: l.lon,
    risk_score: riskMap[l.id]?.risk_score ?? null,
    risk_class: riskMap[l.id]?.risk_class ?? null,
    heat_index: l.id === selectedId ? (observation?.heat_index ?? null) : (heatMap[l.id] ?? null),
  }));

  return (
    <div className="min-h-screen">
      {/* Header */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-edge px-4 py-3">
        <div className="flex items-baseline gap-3">
          <h1 className="font-display text-xl font-bold tracking-tight text-ink">
            THERMOS
          </h1>
          <span className="hidden text-xs text-muted sm:inline">
            hyperlocal heat intelligence & decision platform · 6 tracks
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px]">
          <span
            className="flex items-center gap-1.5"
            title={config?.status.fortyguard_connected ? "FortyGuard API connected — live environmental data" : "No API key — using mock data"}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                config?.status.fortyguard_connected ? "bg-emerald-400" : "bg-red-400"
              }`}
            />
            <span className={config?.status.fortyguard_connected ? "text-emerald-400" : "text-red-400"}>
              {config?.status.fortyguard_connected ? "Live data" : "Mock data"}
            </span>
          </span>
          <span className="text-edge">|</span>
          <span
            className="flex items-center gap-1.5"
            title={config?.status.llm_enabled ? "AI agent with native tool calling (OpenRouter)" : "Deterministic fallback — calls same real tools, pattern-matched"}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                config?.status.llm_enabled ? "bg-emerald-400" : "bg-amber-400"
              }`}
            />
            <span className={config?.status.llm_enabled ? "text-emerald-400" : "text-amber-400"}>
              {config?.status.llm_enabled ? "AI Assistant" : "Decision Agent"}
            </span>
          </span>
          <span className="text-edge">|</span>
          <span
            className="text-muted"
            title="Transparent rule-based scoring (not a trained ML model). Click the info icon on the risk gauge for full methodology."
          >
            Rule-based scoring
          </span>
        </div>
      </header>

      {/* Command Center grid */}
      <div className="grid grid-cols-1 gap-3 p-3 lg:grid-cols-3">
        {/* Map — centerpiece */}
        <div className="lg:col-span-2">
          <div className="h-[420px] lg:h-[calc(100vh-7rem)]">
            <MapView
              markers={markers}
              selectedId={selectedId}
              onSelect={setSelectedId}
              heatmap={heatmap}
            />
          </div>
        </div>

        {/* Right rail — risk + anomaly, then location, context, analysis, scenarios, agent */}
        <div className="space-y-3 lg:col-span-1">
          {/* Risk + Anomaly side by side */}
          <div className="grid grid-cols-2 gap-3">
            <RiskBadge risk={risk} />
            <AnomalyPanel anomaly={anomaly} loading={anomalyLoading} error={anomalyError} />
          </div>

          <LocationPanel
            locations={locations}
            selectedId={selectedId}
            onSelect={setSelectedId}
            observation={observation}
            onFetch={() => selectedId != null && loadData(selectedId)}
            onAssess={async () => {
              if (selectedId == null) return;
              setRiskLoading(true);
              try {
                const r = await api.assessRisk(selectedId);
                setRisk(r);
                setRiskMap((prev) => ({
                  ...prev,
                  [selectedId]: { risk_score: r.risk_score, risk_class: r.risk_class },
                }));
              } catch (e) {
                setObsError(e instanceof Error ? e.message : String(e));
              } finally {
                setRiskLoading(false);
              }
            }}
            onAddLocation={async (name, lat, lon) => {
              try {
                const newLoc = await api.createLocation(name, lat, lon);
                const updated = await api.locations();
                setLocations(updated);
                setSelectedId(newLoc.id);
              } catch (e) {
                setObsError(e instanceof Error ? e.message : String(e));
              }
            }}
            loading={obsLoading || riskLoading}
            error={obsError}
          />

          <ContextPanel
            satellite={satellite}
            street={street}
            loading={satelliteLoading}
            error={satelliteError}
          />

          <AnalysisPanel
            analysis={analysis}
            loading={analysisLoading}
            error={analysisError}
          />

          <ScenarioPanel
            scenarioTypes={config?.scenario_types ?? []}
            scenarios={scenarios}
            baselineRisk={risk?.risk_score ?? null}
            onCreate={createScenario}
            loading={scnLoading}
            error={scnError}
          />

          
        </div>
      </div>
    </div>
  );
}
