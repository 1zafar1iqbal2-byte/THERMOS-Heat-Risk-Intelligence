const BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

async function apiGet<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) {
    let msg = `HTTP ${r.status}`;
    try {
      const j = await r.json();
      msg = j.detail || msg;
    } catch {
      /* ignore */
    }
    throw new Error(msg);
  }
  return r.json();
}

export interface LocationT {
  id: number;
  name: string;
  lat: number;
  lon: number;
  created_at: string;
}
export interface ObservationT {
  id: number;
  location_id: number;
  temperature: number | null;
  heat_index: number | null;
  humidity: number | null;
  aqi: number | null;
  wet_bulb: number | null;
  source: string;
  data_status: string;
  representative_hour: number | null;
  source_timestamp: string | null;
  fetched_at: string;
  series: {
    timestamps: string[];
    heat_index: number[];
    wet_bulb: number[];
    aqi: number[];
    humidity: number[];
  } | null;
}
export interface DriverT {
  name: string;
  raw_value: number | null;
  normalized: number;
  weight: number;
  contribution: number;
}
export interface RiskT {
  id: number;
  location_id: number;
  risk_score: number;
  risk_class: string;
  drivers: {
    heat_index: DriverT;
    wet_bulb: DriverT;
    aqi: DriverT;
    exceedance: DriverT;
    weights_sum: number;
    exceedance_triggered: boolean;
  };
  method: string;
  created_at: string;
}
export interface ScenarioT {
  id: number;
  location_id: number;
  type: string;
  params: Record<string, unknown>;
  predicted_risk: number;
  risk_delta: number;
  explanation: string;
  created_at: string;
  energy_impact?: {
    estimated_energy_kwh: number;
    cooling_capacity_kw: number;
    target_heat_reduction_c: number;
    note: string;
  };
}
export interface ToolCallT {
  tool: string;
  arguments: Record<string, unknown>;
  result_summary: string;
  result: unknown;
}
export interface AgentT {
  run_id: number;
  query: string;
  tool_calls: ToolCallT[];
  response: string;
  mode: string;
  created_at: string;
}
export interface ConfigT {
  risk_method: string;
  weights: Record<string, number>;
  weights_sum: number;
  norm_ranges: Record<string, [number, number]>;
  exceedance: { heat_index_gt: number; wet_bulb_gt: number };
  thresholds: { low: number; moderate: number; high: number };
  scenario_types: { type: string; label: string; description: string; params: Record<string, unknown> }[];
  status: { fortyguard_connected: boolean; llm_enabled: boolean };
}

export interface DashboardItem {
  id: number;
  name: string;
  lat: number;
  lon: number;
  risk_score: number | null;
  risk_class: string | null;
  heat_index: number | null;
  last_updated: string | null;
}

export interface CorrelationT {
  coefficient: number | null;
  strength: string;
  direction: string;
  explanation: string;
}

export interface ImpactGraphNode {
  node: string;
  metric: string;
  value: number | null;
  unit: string;
  linked_to?: string;
  correlation?: number | null;
  note?: string;
}

export interface AnalysisT {
  sample_size: number;
  time_frame: string;
  correlations: Record<string, CorrelationT>;
  impact_graph: ImpactGraphNode[];
  disclaimer: string;
  note?: string;
}

export interface AnomalyFeatureT {
  value: number | null;
  daily_mean: number;
  daily_std: number;
  z_score: number | null;
  is_anomalous: boolean;
}

export interface AnomalyT {
  anomaly_id?: number;
  anomaly_score: number;
  is_anomalous: boolean;
  method: string;
  explanation: string;
  features: Record<string, AnomalyFeatureT>;
  drivers?: string[];
  sample_size?: number;
  location_name?: string;
}

export interface SatelliteT {
  location_id: number;
  location_name: string;
  available: boolean;
  source: string;
  note: string;
  segments: Record<string, number>;
  image_year: number | null;
  image_dimensions: { width: number; height: number } | null;
  has_original_image: boolean;
  has_segmentation_image: boolean;
}

export interface StreetContextT {
  available: boolean;
  source: string;
  note: string;
}

export const api = {
  config: () => apiGet<ConfigT>("/api/config"),
  locations: () => apiGet<LocationT[]>("/api/locations"),
  createLocation: (name: string, lat: number, lon: number) =>
    apiPost<LocationT>("/api/locations", { name, lat, lon }),
  fetchObservation: (id: number) => apiPost<ObservationT>(`/api/observations/${id}/fetch`),
  listObservations: (id: number) => apiGet<ObservationT[]>(`/api/observations/${id}`),
  assessRisk: (id: number) => apiPost<RiskT>(`/api/risk/${id}`),
  riskHistory: (id: number) => apiGet<RiskT[]>(`/api/risk/${id}/history`),
  scenarioTypes: () => apiGet<ConfigT["scenario_types"]>("/api/scenario-types"),
  createScenario: (id: number, type: string, params: Record<string, unknown>) =>
    apiPost<ScenarioT>(`/api/scenarios/${id}`, { type, params }),
  listScenarios: (id: number) => apiGet<ScenarioT[]>(`/api/scenarios/${id}`),
  heatmap: (id: number) => apiGet<{ location_id: number; n_cells: number; available: boolean; source: string; note: string; features: unknown[] }>(`/api/heatmap/${id}`),
  agentChat: (query: string, locationId?: number) =>
    apiPost<AgentT>("/api/agent/chat", { query, location_id: locationId }),
  dashboard: () => apiGet<DashboardItem[]>("/api/dashboard"),
  analysis: (id: number) => apiPost<AnalysisT>(`/api/analysis/${id}`),
  anomaly: (id: number) => apiPost<AnomalyT>(`/api/anomaly/${id}`),
  satellite: (id: number) => apiPost<SatelliteT>(`/api/satellite/${id}`),
  streetContext: (id: number) => apiGet<StreetContextT>(`/api/street-context/${id}`),
};

export interface GeoResult {
  name: string;
  lat: number;
  lon: number;
  place: string;
}

export async function geocode(query: string): Promise<GeoResult[]> {
  const token = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
  if (!token || query.trim().length < 2) return [];
  const url = `https://api.mapbox.com/geocoding/v5/mapbox.places/${encodeURIComponent(query)}.json?access_token=${token}&limit=5`;
  const r = await fetch(url);
  if (!r.ok) return [];
  const data = await r.json();
  return (data.features || []).map((f: { place_name?: string; text?: string; center?: [number, number] }) => ({
    name: f.text || f.place_name?.split(",")[0] || "Unknown",
    lat: f.center?.[1] ?? 0,
    lon: f.center?.[0] ?? 0,
    place: f.place_name || f.text || "",
  }));
}
