"""Scenario simulator — re-runs the risk scorer with modified inputs.

Scenario types:
  - shift_window : restrict operations to hours [start_hour, end_hour]; peak risk in window
  - add_cooling  : reduce heat_index / wet_bulb by deltas; re-score the peak hour
  - alternate_site: compare against another monitored location (alt_obs supplied by caller)
  - cooling_strategy: energy-framed cooling change with estimated energy impact (Track 02)
"""
from backend.app.risk.scorer import peak_in_window, score_vector
from backend.app.schemas.observation import ObservationNormalized

DEFAULTS = {
    "shift_window": {"start_hour": 6, "end_hour": 10},
    "add_cooling": {"heat_index_reduction": 8.0, "wet_bulb_reduction": 2.0},
    "alternate_site": {"lat": None, "lon": None},
    "cooling_strategy": {"cooling_capacity_kw": 50, "target_heat_reduction": 8.0},
}

ENERGY_PER_DEGREE_C = 3.5  # kW per degree C of cooling (illustrative, labeled as estimate)


def list_scenario_types() -> list[dict]:
    return [
        {
            "type": "shift_window",
            "label": "Shift Operating Window",
            "description": "Restrict operations to hours [start_hour, end_hour] (0-23) and take the peak risk in that window.",
            "params": {"start_hour": 6, "end_hour": 10},
        },
        {
            "type": "add_cooling",
            "label": "Add Cooling / Shade",
            "description": "Reduce heat_index and wet_bulb by fixed deltas and re-score the peak hour.",
            "params": {"heat_index_reduction": 8.0, "wet_bulb_reduction": 2.0},
        },
        {
            "type": "alternate_site",
            "label": "Alternate Site",
            "description": "Compare against another monitored location (fetched by the caller).",
            "params": {"lat": None, "lon": None},
        },
        {
            "type": "cooling_strategy",
            "label": "Cooling Strategy Change",
            "description": "Estimate energy impact of a cooling intervention. A simple deterministic multiplier tied to the risk delta — labeled as an estimate, not a validated energy model.",
            "params": {"cooling_capacity_kw": 50, "target_heat_reduction": 8.0},
        },
    ]


def simulate(
    baseline_score: float,
    obs: ObservationNormalized,
    scenario_type: str,
    params: dict | None = None,
    alt_obs: ObservationNormalized | None = None,
) -> dict:
    p = dict(DEFAULTS.get(scenario_type, {}))
    p.update(params or {})

    energy_impact = None

    if scenario_type == "shift_window":
        sh = int(p.get("start_hour", 0))
        eh = int(p.get("end_hour", 23))
        predicted = peak_in_window(obs, sh, eh)
        expl = f"Peak risk within operating window {sh:02d}:00-{eh:02d}:00 is {predicted:.1f}."
    elif scenario_type == "add_cooling":
        dhi = float(p.get("heat_index_reduction", 0.0))
        dwb = float(p.get("wet_bulb_reduction", 0.0))
        hi = (obs.heat_index or 0.0) - dhi
        wb = (obs.wet_bulb or 0.0) - dwb
        predicted = round(score_vector(hi, wb, obs.aqi)[0], 1)
        expl = (f"Reducing heat_index by {dhi} C and wet_bulb by {dwb} C "
                f"lowers peak-hour risk to {predicted:.1f}.")
    elif scenario_type == "alternate_site":
        if alt_obs is None:
            raise ValueError("alternate_site requires an alt_observation (fetched by caller).")
        predicted = round(score_vector(alt_obs.heat_index, alt_obs.wet_bulb, alt_obs.aqi)[0], 1)
        expl = (f"Alternate site peak-hour risk is {predicted:.1f} "
                f"(heat_index={alt_obs.heat_index}, wet_bulb={alt_obs.wet_bulb}, aqi={alt_obs.aqi}).")
    elif scenario_type == "cooling_strategy":
        capacity_kw = float(p.get("cooling_capacity_kw", 50))
        target_reduction = float(p.get("target_heat_reduction", 8.0))
        hi = (obs.heat_index or 0.0) - target_reduction
        wb = (obs.wet_bulb or 0.0) - target_reduction * 0.25
        predicted = round(score_vector(hi, wb, obs.aqi)[0], 1)
        delta = round(predicted - baseline_score, 1)
        energy_consumed = round(capacity_kw * abs(target_reduction) / ENERGY_PER_DEGREE_C, 1)
        energy_impact = {
            "estimated_energy_kwh": energy_consumed,
            "cooling_capacity_kw": capacity_kw,
            "target_heat_reduction_c": target_reduction,
            "note": "Estimate based on a simple deterministic multiplier (3.5 kW per degree C of cooling). Not a validated energy model.",
        }
        expl = (f"Cooling strategy with {capacity_kw} kW capacity reduces heat_index by {target_reduction} C, "
                f"lowering risk to {predicted:.1f} (delta {delta:+.1f}). "
                f"Estimated energy impact: {energy_consumed} kWh. "
                f"This is a rough estimate, not a validated energy model.")
    else:
        raise ValueError(f"Unknown scenario type: {scenario_type}")

    delta = round(predicted - baseline_score, 1)
    result = {"predicted_risk": predicted, "risk_delta": delta, "params_used": p, "explanation": expl}
    if energy_impact is not None:
        result["energy_impact"] = energy_impact
    return result
