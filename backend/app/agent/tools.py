"""Agent tools — 9 tools (Track 06 expansion). Deterministic Python; LLM orchestrates.

1. get_environment(location)
2. get_heatmap(location)
3. get_risk_assessment(location)
4. create_scenario(location, scenario_type, params)
5. compare_scenarios(ids)
6. get_satellite_context(location)
7. get_street_context(location)
8. detect_anomaly(location)
9. simulate_scenario(scenario_id)  — re-simulate an existing scenario

All numerical results come from real FortyGuard API calls + deterministic code — NEVER from the LLM.
"""
from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy.orm import Session

from backend.app.database import utcnow
from backend.app.integrations.fortyguard import (
    FortyGuardError,
    get_environment as fg_env,
    get_heatmap as fg_heat,
    parse_env_result,
)
from backend.app.integrations.satellite import get_satellite_context, get_street_context_status
from backend.app.analysis.correlation import compute_correlations
from backend.app.analysis.anomaly import detect_anomaly
from backend.app.models import Location, Observation, RiskAssessment, Scenario, Anomaly
from backend.app.risk.scorer import score as compute_risk
from backend.app.scenario.simulator import simulate

OBS_CACHE_MINUTES = 2


def _loc(db: Session, location_id: int) -> Location:
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise ValueError(f"location {location_id} not found")
    return loc


def _store_observation(db: Session, loc: Location, obs) -> Observation:
    o = Observation(
        location_id=loc.id,
        raw_json=json.dumps(obs.raw_json),
        temperature=obs.temperature,
        heat_index=obs.heat_index,
        humidity=obs.humidity,
        aqi=obs.aqi,
        source_timestamp=obs.source_timestamp,
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return o


def _recent_obs(db: Session, location_id: int, max_age_minutes: int = OBS_CACHE_MINUTES):
    cutoff = utcnow() - timedelta(minutes=max_age_minutes)
    o = (
        db.query(Observation)
        .filter(Observation.location_id == location_id, Observation.fetched_at >= cutoff)
        .order_by(Observation.fetched_at.desc())
        .first()
    )
    if not o:
        return None, None
    raw = json.loads(o.raw_json) if o.raw_json else {}
    norm = parse_env_result(raw)
    if norm.data_status == "unavailable":
        return None, o
    return norm, o


async def _ensure_obs(db: Session, loc: Location):
    norm, o = _recent_obs(db, loc.id)
    if norm is not None:
        return norm, o, False
    obs = await fg_env(loc.lat, loc.lon)
    o = _store_observation(db, loc, obs)
    return obs, o, True


def _obs_read(o: Observation, obs_norm=None) -> dict:
    raw = json.loads(o.raw_json) if o.raw_json else {}
    norm = obs_norm or parse_env_result(raw)
    return {
        "id": o.id, "location_id": o.location_id,
        "temperature": o.temperature, "heat_index": o.heat_index,
        "humidity": o.humidity, "aqi": o.aqi, "wet_bulb": norm.wet_bulb,
        "source": norm.source, "data_status": norm.data_status,
        "representative_hour": norm.representative_hour,
        "source_timestamp": o.source_timestamp.isoformat() if o.source_timestamp else None,
        "fetched_at": o.fetched_at.isoformat() if o.fetched_at else None,
        "series": norm.series.model_dump() if norm.series else None,
    }


async def tool_get_environment(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    obs, o, fresh = await _ensure_obs(db, loc)
    if fresh:
        o = _store_observation(db, loc, obs)
    data = _obs_read(o, obs)
    summary = (
        f"{loc.name}: {obs.data_status} data (source={obs.source}); peak-hour (h{obs.representative_hour}) "
        f"heat_index={obs.heat_index}, wet_bulb={obs.wet_bulb}, aqi={obs.aqi}, humidity={obs.humidity}."
    )
    return {"summary": summary, "result": data}


async def tool_get_heatmap(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    hm = await fg_heat(loc.lat, loc.lon)
    summary = f"{loc.name} heatmap: n_cells={hm['n_cells']}, available={hm['available']}. {hm['note']}"
    result = {
        "location_id": loc.id, "location_name": loc.name,
        "n_cells": hm["n_cells"], "available": hm["available"],
        "source": hm["source"], "note": hm["note"],
        "features_count": len(hm["features"]),
    }
    return {"summary": summary, "result": result}


async def tool_get_risk_assessment(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    obs, _o, _fresh = await _ensure_obs(db, loc)
    rs, rc, drivers = compute_risk(obs)
    ra = RiskAssessment(
        location_id=loc.id, risk_score=rs, risk_class=rc,
        drivers_json=drivers.model_dump_json(), method="rule_v0.1",
    )
    db.add(ra)
    db.commit()
    db.refresh(ra)
    result = {
        "assessment_id": ra.id, "location_id": loc.id, "location_name": loc.name,
        "risk_score": rs, "risk_class": rc, "method": "rule_v0.1",
        "drivers": drivers.model_dump(),
        "inputs": {
            "heat_index": obs.heat_index, "wet_bulb": obs.wet_bulb,
            "aqi": obs.aqi, "humidity": obs.humidity,
            "representative_hour": obs.representative_hour, "source": obs.source,
        },
    }
    summary = (
        f"{loc.name} risk = {rs} ({rc}). "
        f"contributions: heat_index={drivers.heat_index.contribution}, "
        "wet_bulb={w}, aqi={a}, exceedance_triggered={e}."
    ).format(w=drivers.wet_bulb.contribution, a=drivers.aqi.contribution,
             e=drivers.exceedance_triggered)
    return {"summary": summary, "result": result}


async def tool_create_scenario(db: Session, location_id: int, scenario_type: str, params: dict | None = None) -> dict:
    loc = _loc(db, location_id)
    obs, _o, _fresh = await _ensure_obs(db, loc)
    baseline_score, _, _ = compute_risk(obs)
    alt_obs = None
    if scenario_type == "alternate_site":
        p = params or {}
        alt_lat, alt_lon = p.get("lat"), p.get("lon")
        if alt_lat is None or alt_lon is None:
            raise ValueError("alternate_site requires params {lat, lon}")
        alt_obs = await fg_env(alt_lat, alt_lon)
    res = simulate(baseline_score, obs, scenario_type, params, alt_obs=alt_obs)
    sc = Scenario(
        location_id=loc.id, type=scenario_type,
        params_json=json.dumps({"params": res["params_used"], "explanation": res["explanation"],
                                **({"energy_impact": res["energy_impact"]} if "energy_impact" in res else {})}),
        predicted_risk=res["predicted_risk"], risk_delta=res["risk_delta"],
    )
    db.add(sc)
    db.commit()
    db.refresh(sc)
    result = {
        "scenario_id": sc.id, "location_id": loc.id, "type": scenario_type,
        "params": res["params_used"], "predicted_risk": res["predicted_risk"],
        "risk_delta": res["risk_delta"], "baseline_risk": baseline_score,
        "explanation": res["explanation"],
    }
    if "energy_impact" in res:
        result["energy_impact"] = res["energy_impact"]
    summary = (
        f"Scenario {scenario_type} for {loc.name}: predicted_risk={res['predicted_risk']}, "
        f"delta={res['risk_delta']} (baseline {baseline_score}). {res['explanation']}"
    )
    return {"summary": summary, "result": result}


async def tool_compare_scenarios(db: Session, scenario_ids: list[int]) -> dict:
    ids = scenario_ids or []
    rows = db.query(Scenario).filter(Scenario.id.in_(ids)).all() if ids else []
    items = []
    for s in rows:
        pj = json.loads(s.params_json) if s.params_json else {}
        item = {
            "id": s.id, "location_id": s.location_id, "type": s.type,
            "params": pj.get("params", {}), "predicted_risk": s.predicted_risk,
            "risk_delta": s.risk_delta, "explanation": pj.get("explanation", ""),
        }
        if "energy_impact" in pj:
            item["energy_impact"] = pj["energy_impact"]
        items.append(item)
    items.sort(key=lambda x: x["predicted_risk"])
    best = items[0] if items else None
    summary = "Compared " + ", ".join(f"#{i['id']}({i['type']})={i['predicted_risk']}" for i in items) + "."
    if best:
        summary += f" Lowest risk: scenario #{best['id']} ({best['type']}) at {best['predicted_risk']}."
    return {"summary": summary, "result": {"scenarios": items, "lowest_risk": best}}


async def tool_get_satellite_context(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    try:
        import asyncio as _aio
        try:
            sat = await _aio.wait_for(get_satellite_context(loc.lat, loc.lon), timeout=240.0)
        except _aio.TimeoutError:
            sat = {"available": False, "note": "Satellite processing timed out", "segments": {}, "source": "fortyguard"}
    except Exception as exc:
        sat = {"available": False, "note": f"satellite context error: {exc}", "segments": {}, "source": "fortyguard"}
    segments = sat.get("segments", {})
    summary = (
        f"{loc.name} satellite: available={sat.get('available')}, "
        f"segments={segments}, year={sat.get('image_year')}. {sat.get('note', '')}"
    )
    result = {
        "location_id": loc.id, "location_name": loc.name,
        "available": sat.get("available", False), "source": sat.get("source", ""),
        "note": sat.get("note", ""), "segments": segments,
        "image_year": sat.get("image_year"),
        "image_dimensions": sat.get("image_dimensions"),
        "has_original_image": sat.get("has_original_image", False),
        "has_segmentation_image": sat.get("has_segmentation_image", False),
    }
    return {"summary": summary, "result": result}


async def tool_get_street_context(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    street = get_street_context_status()
    summary = f"{loc.name} street context: available={street['available']}. {street['note']}"
    result = {
        "location_id": loc.id, "location_name": loc.name,
        "available": street["available"], "note": street["note"], "source": street["source"],
    }
    return {"summary": summary, "result": result}


async def tool_detect_anomaly(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    obs, _o, _fresh = await _ensure_obs(db, loc)
    result = detect_anomaly(obs)
    an = Anomaly(
        location_id=loc.id,
        anomaly_score=result["anomaly_score"],
        is_anomalous=int(result["is_anomalous"]),
        explanation=result["explanation"],
        features_json=json.dumps(result["features"]),
        method=result["method"],
    )
    db.add(an)
    db.commit()
    db.refresh(an)
    result["anomaly_id"] = an.id
    result["location_name"] = loc.name
    summary = (
        f"{loc.name} anomaly: score={result['anomaly_score']}, "
        f"is_anomalous={result['is_anomalous']}, "
        f"drivers={result.get('drivers', [])}. {result['explanation']}"
    )
    return {"summary": summary, "result": result}


async def tool_simulate_scenario(db: Session, scenario_id: int) -> dict:
    sc = db.query(Scenario).filter(Scenario.id == scenario_id).first()
    if not sc:
        raise ValueError(f"scenario {scenario_id} not found")
    loc = _loc(db, sc.location_id)
    obs, _o, _fresh = await _ensure_obs(db, loc)
    baseline_score, _, _ = compute_risk(obs)
    pj = json.loads(sc.params_json) if sc.params_json else {}
    params = pj.get("params", {})
    alt_obs = None
    if sc.type == "alternate_site" and params.get("lat"):
        alt_obs = await fg_env(params["lat"], params["lon"])
    res = simulate(baseline_score, obs, sc.type, params, alt_obs=alt_obs)
    sc.predicted_risk = res["predicted_risk"]
    sc.risk_delta = res["risk_delta"]
    db.commit()
    summary = (
        f"Re-simulated scenario #{sc.id} ({sc.type}): predicted_risk={res['predicted_risk']}, "
        f"delta={res['risk_delta']}. {res['explanation']}"
    )
    result = {
        "scenario_id": sc.id, "type": sc.type, "params": res["params_used"],
        "predicted_risk": res["predicted_risk"], "risk_delta": res["risk_delta"],
        "baseline_risk": baseline_score, "explanation": res["explanation"],
    }
    if "energy_impact" in res:
        result["energy_impact"] = res["energy_impact"]
    return {"summary": summary, "result": result}


async def tool_get_correlations(db: Session, location_id: int) -> dict:
    loc = _loc(db, location_id)
    obs, _o, _fresh = await _ensure_obs(db, loc)
    result = compute_correlations(obs)
    result["location_name"] = loc.name
    corrs = result.get("correlations", {})
    summary_parts = []
    for k, v in corrs.items():
        r = v.get("coefficient")
        if r is not None:
            summary_parts.append(f"{k}: r={r} ({v.get('strength', '')})")
    summary = f"{loc.name} correlations (n={result.get('sample_size', 0)}): " + "; ".join(summary_parts)
    summary += f". {result.get('disclaimer', '')}"
    return {"summary": summary, "result": result}


TOOL_FUNCTIONS = {
    "get_environment": tool_get_environment,
    "get_heatmap": tool_get_heatmap,
    "get_risk_assessment": tool_get_risk_assessment,
    "create_scenario": tool_create_scenario,
    "compare_scenarios": tool_compare_scenarios,
    "get_satellite_context": tool_get_satellite_context,
    "get_street_context": tool_get_street_context,
    "detect_anomaly": tool_detect_anomaly,
    "simulate_scenario": tool_simulate_scenario,
    "get_correlations": tool_get_correlations,
}

TOOL_SPECS = [
    {
        "type": "function",
        "function": {
            "name": "get_environment",
            "description": "Fetch real FortyGuard environmental data (24h hourly series: heat_index, wet_bulb, aqi, humidity) for a monitored location and store it.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_heatmap",
            "description": "Fetch the FortyGuard spatial heatmap for a small area around a monitored location. May return 0 cells if data is unavailable for the area.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_risk_assessment",
            "description": "Compute and store the rule_v0.1 risk score (0-100, class Low/Moderate/High/Extreme) for a monitored location using real current data, with visible drivers.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_scenario",
            "description": "Create and simulate a scenario for a location. Types: 'shift_window' (params start_hour,end_hour 0-23), 'add_cooling' (params heat_index_reduction, wet_bulb_reduction), 'alternate_site' (params lat, lon), 'cooling_strategy' (params cooling_capacity_kw, target_heat_reduction). Re-runs the deterministic scorer with modified inputs; returns predicted risk + delta vs baseline.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location_id": {"type": "integer", "description": "Monitored location ID"},
                    "scenario_type": {"type": "string", "enum": ["shift_window", "add_cooling", "alternate_site", "cooling_strategy"]},
                    "params": {"type": "object", "description": "Scenario parameters (see description)"},
                },
                "required": ["location_id", "scenario_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_scenarios",
            "description": "Compare several stored scenarios by predicted risk and return the lowest-risk one.",
            "parameters": {
                "type": "object",
                "properties": {"scenario_ids": {"type": "array", "items": {"type": "integer"}}},
                "required": ["scenario_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_satellite_context",
            "description": "Fetch real FortyGuard satellite segmentation for a location — surface composition (building %, road %, ground %) and image metadata.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_street_context",
            "description": "Check for street-level imagery context. Currently returns 'unavailable on current plan' — no data is fabricated.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "detect_anomaly",
            "description": "Detect anomalies in the current environmental reading using z-score against the 24-hour baseline. Returns anomaly_score (0-100), which features drove it, and an explanation.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "simulate_scenario",
            "description": "Re-simulate an existing stored scenario with fresh data. Returns updated predicted risk and delta.",
            "parameters": {
                "type": "object",
                "properties": {"scenario_id": {"type": "integer", "description": "Stored scenario ID"}},
                "required": ["scenario_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_correlations",
            "description": "Compute Pearson correlations between heat_index and AQI, heat_index and wet_bulb, and heat_index and humidity from the 24h hourly series. Returns correlation coefficients with plain-language explanations. Correlation, not causation.",
            "parameters": {
                "type": "object",
                "properties": {"location_id": {"type": "integer", "description": "Monitored location ID"}},
                "required": ["location_id"],
            },
        },
    },
]


async def call_tool(db: Session, name: str, arguments: dict) -> dict:
    fn = TOOL_FUNCTIONS.get(name)
    if not fn:
        raise ValueError(f"unknown tool: {name}")
    return await fn(db, **(arguments or {}))
