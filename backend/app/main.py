"""THERMOS — FastAPI backend entry point (modular monolith).

Routes: /api/locations, /api/observations, /api/risk, /api/scenarios,
        /api/scenario-types, /api/heatmap, /api/agent/chat, /api/dashboard, /api/config
"""
from __future__ import annotations

import json
import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from sqlalchemy.orm import Session

from backend.app.agent.orchestrator import run_agent
from backend.app.config import settings
from backend.app.database import SessionLocal, get_db, init_db, utcnow
from backend.app.integrations.fortyguard import (
    FortyGuardError,
    get_environment as fg_env,
    get_heatmap as fg_heat,
    parse_env_result,
)
from backend.app.models import Location, Observation, RiskAssessment, Scenario, Anomaly
from backend.app.risk.scorer import (
    EXCEED_HEAT_INDEX,
    EXCEED_WET_BULB,
    NORM_RANGES,
    score as compute_risk,
)
from backend.app.scenario.simulator import list_scenario_types, simulate
from backend.app.analysis.correlation import compute_correlations
from backend.app.analysis.anomaly import detect_anomaly as run_anomaly_detection
from backend.app.integrations.satellite import get_satellite_context, get_street_context_status
from backend.app.schemas.agent import AgentQuery, AgentResponse
from backend.app.schemas.location import LocationCreate, LocationRead
from backend.app.schemas.observation import ObservationRead
from backend.app.schemas.risk import RiskAssessmentRead, RiskDrivers
from backend.app.schemas.scenario import ScenarioCreate, ScenarioRead

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DEMO_LOCATIONS = [
    ("Dubai Industrial City", 25.2048, 55.2708),
    ("Abu Dhabi Mussafah Zone", 24.4539, 54.3773),
    ("Doha Industrial Area", 25.2854, 51.5310),
    ("Sharjah Industrial Park", 25.2964, 55.4033),
    ("Jeddah Industrial Zone", 21.4858, 39.1925),
    ("New York City", 40.7128, -74.0060),
    ("Los Angeles, CA", 34.0522, -118.2437),
    ("San Francisco, CA", 37.7749, -122.4194),
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    _seed_demo_locations()
    logger.info("THERMOS backend started (fortyguard_key=%s, openai_key=%s)",
                bool(settings.FORTYGUARD_API_KEY), bool(settings.OPENAI_API_KEY))
    yield


app = FastAPI(title="THERMOS — Heat Risk Intelligence", version="0.1.0", lifespan=lifespan)

# --- Security headers middleware (Point 18) ---
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        # CSP allows Mapbox tiles + API + inline styles (Next.js requires inline)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data: blob: https://*.mapbox.com https://api.mapbox.com; "
            "connect-src 'self' http://localhost:8000 http://localhost:3000 "
            "https://api.mapbox.com https://api.fortyguard.com https://openrouter.ai; "
            "worker-src 'self' blob:;"
        )
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


app.add_middleware(SecurityHeadersMiddleware)

# --- CORS: strict origins, restricted methods (Point 22) ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# --- Simple in-memory rate limiter (Point 11) ---
_rate_store: dict[str, list[float]] = defaultdict(list)
RATE_WINDOW = 60  # seconds
RATE_LIMIT_EXPENSIVE = 30  # per-endpoint limit for expensive endpoints (selecting a location fires ~6 at once)
RATE_LIMIT_GENERAL = 120  # per-endpoint limit for general endpoints

_EXPENSIVE_PATHS = {"/api/observations", "/api/risk", "/api/agent/chat", "/api/satellite", "/api/analysis", "/api/anomaly"}


def _check_rate_limit(client_ip: str, path: str) -> bool:
    now = time.time()
    is_expensive = any(path.startswith(p) for p in _EXPENSIVE_PATHS)
    limit = RATE_LIMIT_EXPENSIVE if is_expensive else RATE_LIMIT_GENERAL
    # Per-endpoint bucket (not shared across all expensive endpoints)
    key = f"{client_ip}:{path}"
    reqs = _rate_store[key]
    _rate_store[key] = [t for t in reqs if now - t < RATE_WINDOW]
    if len(_rate_store[key]) >= limit:
        return False
    _rate_store[key].append(now)
    return True


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Skip CORS preflight (OPTIONS) — not a real request, shouldn't count toward rate limit
    if request.method == "OPTIONS":
        return await call_next(request)
    if request.url.path.startswith("/api/"):
        client_ip = request.client.host if request.client else "unknown"
        if not _check_rate_limit(client_ip, request.url.path):
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please slow down."},
            )
    return await call_next(request)


# --- Global exception handler: sanitize errors, never expose internals (Point 26) ---
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        # HTTPException messages are controlled by us, safe to pass through
        return JSONResponse(status_code=exc.status_code, content={"detail": str(exc.detail)})
    # Log the full error server-side, but return a generic message to the client
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


def _seed_demo_locations():
    db = SessionLocal()
    try:
        if db.query(Location).count() == 0:
            db.add_all([Location(name=n, lat=la, lon=lo) for n, la, lo in DEMO_LOCATIONS])
            db.commit()
            logger.info("Seeded %d demo locations", len(DEMO_LOCATIONS))
    finally:
        db.close()


async def _fetch_env_or_503(lat: float, lon: float):
    try:
        return await fg_env(lat, lon)
    except FortyGuardError as exc:
        raise HTTPException(503, "Environmental data is currently unavailable. Please try again shortly.")


def _store_obs(db: Session, location_id: int, obs) -> Observation:
    o = Observation(
        location_id=location_id,
        raw_json=json.dumps(obs.raw_json),
        temperature=obs.temperature,
        heat_index=obs.heat_index,
        humidity=obs.humidity,
        aqi=obs.aqi,
        source_timestamp=obs.source_timestamp,
    )
    db.add(o)
    return o


def _recent_obs_norm(db: Session, location_id: int, max_age_minutes: int = 2):
    """Return (ObservationNormalized, Observation) for the latest fresh stored obs, else (None, None)."""
    from datetime import timedelta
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


def _obs_to_read(o: Observation, obs_norm=None) -> ObservationRead:
    raw = json.loads(o.raw_json) if o.raw_json else {}
    norm = obs_norm or parse_env_result(raw)
    return ObservationRead(
        id=o.id, location_id=o.location_id,
        temperature=o.temperature, heat_index=o.heat_index, humidity=o.humidity, aqi=o.aqi,
        source_timestamp=o.source_timestamp, fetched_at=o.fetched_at,
        wet_bulb=norm.wet_bulb, source=norm.source, data_status=norm.data_status,
        representative_hour=norm.representative_hour, series=norm.series,
    )


@app.get("/health")
async def health():
    return {"status": "ok", "service": "thermos"}


@app.get("/api/config")
async def get_config():
    """Transparent risk methodology + status flags for the UI."""
    return {
        "risk_method": "rule_v0.1 (rule-based, not ML)",
        "weights": {"heat_index": settings.W_HEAT_INDEX, "wet_bulb": settings.W_WET_BULB,
                    "aqi": settings.W_AQI, "exceedance": settings.W_EXCEEDANCE},
        "weights_sum": round(settings.weights_sum, 2),
        "norm_ranges": NORM_RANGES,
        "exceedance": {"heat_index_gt": EXCEED_HEAT_INDEX, "wet_bulb_gt": EXCEED_WET_BULB},
        "thresholds": {"low": settings.THRESHOLD_LOW, "moderate": settings.THRESHOLD_MODERATE,
                       "high": settings.THRESHOLD_HIGH},
        "scenario_types": list_scenario_types(),
        "status": {"fortyguard_connected": bool(settings.FORTYGUARD_API_KEY),
                   "llm_enabled": bool(settings.OPENAI_API_KEY)},
    }


@app.get("/api/locations", response_model=list[LocationRead])
async def list_locations(db: Session = Depends(get_db)):
    return db.query(Location).order_by(Location.id).all()


@app.post("/api/locations", response_model=LocationRead, status_code=201)
async def create_location(payload: LocationCreate, db: Session = Depends(get_db)):
    loc = Location(name=payload.name, lat=payload.lat, lon=payload.lon)
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return loc


@app.get("/api/locations/{location_id}", response_model=LocationRead)
async def get_location(location_id: int, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    return loc


@app.get("/api/observations/{location_id}", response_model=list[ObservationRead])
async def list_observations(location_id: int, db: Session = Depends(get_db)):
    if not db.query(Location).filter(Location.id == location_id).first():
        raise HTTPException(404, "Location not found")
    rows = (
        db.query(Observation)
        .filter(Observation.location_id == location_id)
        .order_by(Observation.fetched_at.desc())
        .limit(20)
        .all()
    )
    return [_obs_to_read(o) for o in rows]


@app.post("/api/observations/{location_id}/fetch", response_model=ObservationRead)
async def fetch_observation(location_id: int, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    obs = await _fetch_env_or_503(loc.lat, loc.lon)
    o = _store_obs(db, location_id, obs)
    db.commit()
    db.refresh(o)
    return _obs_to_read(o, obs)


@app.post("/api/risk/{location_id}", response_model=RiskAssessmentRead)
async def assess_risk(location_id: int, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    # Reuse recently-fetched observation if available (avoids extra API call)
    obs, _o = _recent_obs_norm(db, location_id)
    if obs is None:
        obs = await _fetch_env_or_503(loc.lat, loc.lon)
        _store_obs(db, location_id, obs)
        db.commit()
    rs, rc, drivers = compute_risk(obs)
    ra = RiskAssessment(
        location_id=location_id, risk_score=rs, risk_class=rc,
        drivers_json=drivers.model_dump_json(), method="rule_v0.1",
    )
    db.add(ra)
    db.commit()
    db.refresh(ra)
    return RiskAssessmentRead(
        id=ra.id, location_id=ra.location_id, risk_score=ra.risk_score,
        risk_class=ra.risk_class, drivers=drivers, method=ra.method, created_at=ra.created_at,
    )


@app.get("/api/risk/{location_id}/history", response_model=list[RiskAssessmentRead])
async def risk_history(location_id: int, db: Session = Depends(get_db)):
    if not db.query(Location).filter(Location.id == location_id).first():
        raise HTTPException(404, "Location not found")
    rows = (
        db.query(RiskAssessment)
        .filter(RiskAssessment.location_id == location_id)
        .order_by(RiskAssessment.created_at.desc())
        .limit(20)
        .all()
    )
    out = []
    for a in rows:
        d = RiskDrivers(**json.loads(a.drivers_json)) if a.drivers_json else None
        out.append(RiskAssessmentRead(
            id=a.id, location_id=a.location_id, risk_score=a.risk_score,
            risk_class=a.risk_class, drivers=d, method=a.method, created_at=a.created_at,
        ))
    return out


@app.get("/api/scenario-types")
async def get_scenario_types():
    return list_scenario_types()


@app.post("/api/scenarios/{location_id}", response_model=ScenarioRead)
async def create_scenario(location_id: int, payload: ScenarioCreate, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    obs, _o = _recent_obs_norm(db, location_id)
    if obs is None:
        obs = await _fetch_env_or_503(loc.lat, loc.lon)
        _store_obs(db, location_id, obs)
    baseline_score, _, _ = compute_risk(obs)
    alt_obs = None
    if payload.type == "alternate_site":
        alt_lat = payload.params.get("lat")
        alt_lon = payload.params.get("lon")
        if alt_lat is None or alt_lon is None:
            raise HTTPException(400, "alternate_site requires params {lat, lon}")
        alt_obs = await _fetch_env_or_503(alt_lat, alt_lon)
        _store_obs(db, location_id, alt_obs)
    try:
        res = simulate(baseline_score, obs, payload.type, payload.params, alt_obs=alt_obs)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    sc = Scenario(
        location_id=location_id, type=payload.type,
        params_json=json.dumps({"params": res["params_used"], "explanation": res["explanation"]}),
        predicted_risk=res["predicted_risk"], risk_delta=res["risk_delta"],
    )
    db.add(sc)
    db.commit()
    db.refresh(sc)
    return ScenarioRead(
        id=sc.id, location_id=sc.location_id, type=sc.type, params=res["params_used"],
        predicted_risk=sc.predicted_risk, risk_delta=sc.risk_delta,
        explanation=res["explanation"], created_at=sc.created_at,
    )


@app.get("/api/scenarios/{location_id}", response_model=list[ScenarioRead])
async def list_scenarios(location_id: int, db: Session = Depends(get_db)):
    if not db.query(Location).filter(Location.id == location_id).first():
        raise HTTPException(404, "Location not found")
    rows = (
        db.query(Scenario)
        .filter(Scenario.location_id == location_id)
        .order_by(Scenario.created_at.desc())
        .limit(20)
        .all()
    )
    out = []
    for s in rows:
        pj = json.loads(s.params_json) if s.params_json else {}
        out.append(ScenarioRead(
            id=s.id, location_id=s.location_id, type=s.type, params=pj.get("params", {}),
            predicted_risk=s.predicted_risk, risk_delta=s.risk_delta,
            explanation=pj.get("explanation", ""), created_at=s.created_at,
        ))
    return out


@app.get("/api/heatmap/{location_id}")
async def fetch_heatmap(location_id: int, db: Session = Depends(get_db)):
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    try:
        hm = await fg_heat(loc.lat, loc.lon)
    except FortyGuardError as exc:
        raise HTTPException(503, "Heatmap data is currently unavailable for this area.")
    return {
        "location_id": loc.id, "location_name": loc.name,
        "n_cells": hm["n_cells"], "available": hm["available"],
        "source": hm["source"], "note": hm["note"], "features": hm["features"],
    }


@app.post("/api/agent/chat", response_model=AgentResponse)
async def agent_chat(payload: AgentQuery, db: Session = Depends(get_db)):
    result = await run_agent(payload.query, db, payload.location_id)
    return AgentResponse(
        run_id=result["run_id"], query=result["query"], tool_calls=result["tool_calls"],
        response=result["response"], mode=result["mode"], created_at=utcnow(),
    )


@app.get("/api/dashboard")
async def dashboard(db: Session = Depends(get_db)):
    locs = db.query(Location).order_by(Location.id).all()
    out = []
    for loc in locs:
        latest = (
            db.query(RiskAssessment)
            .filter(RiskAssessment.location_id == loc.id)
            .order_by(RiskAssessment.created_at.desc())
            .first()
        )
        latest_obs = (
            db.query(Observation)
            .filter(Observation.location_id == loc.id)
            .order_by(Observation.fetched_at.desc())
            .first()
        )
        out.append({
            "id": loc.id, "name": loc.name, "lat": loc.lat, "lon": loc.lon,
            "risk_score": latest.risk_score if latest else None,
            "risk_class": latest.risk_class if latest else None,
            "heat_index": latest_obs.heat_index if latest_obs else None,
            "last_updated": latest.created_at.isoformat() if latest else None,
        })
    return out


# ---------------------------------------------------------------------------
# Track 07: Data Analysis & Correlation
# ---------------------------------------------------------------------------

@app.post("/api/analysis/{location_id}")
async def get_analysis(location_id: int, db: Session = Depends(get_db)):
    """Compute correlations + impact graph for a location."""
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    obs, _o = _recent_obs_norm(db, location_id)
    if obs is None:
        obs = await _fetch_env_or_503(loc.lat, loc.lon)
        _store_obs(db, location_id, obs)
        db.commit()
    return compute_correlations(obs)


# ---------------------------------------------------------------------------
# Track 05: Anomaly Detection
# ---------------------------------------------------------------------------

@app.post("/api/anomaly/{location_id}")
async def detect_anomaly_endpoint(location_id: int, db: Session = Depends(get_db)):
    """Detect anomalies in the current environmental reading."""
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    obs, _o = _recent_obs_norm(db, location_id)
    if obs is None:
        obs = await _fetch_env_or_503(loc.lat, loc.lon)
        _store_obs(db, location_id, obs)
        db.commit()
    result = run_anomaly_detection(obs)
    an = Anomaly(
        location_id=location_id,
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
    return result


@app.get("/api/anomaly/{location_id}/history")
async def anomaly_history(location_id: int, db: Session = Depends(get_db)):
    """Get anomaly detection history for a location."""
    if not db.query(Location).filter(Location.id == location_id).first():
        raise HTTPException(404, "Location not found")
    rows = (
        db.query(Anomaly)
        .filter(Anomaly.location_id == location_id)
        .order_by(Anomaly.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": a.id, "location_id": a.location_id,
            "anomaly_score": a.anomaly_score, "is_anomalous": bool(a.is_anomalous),
            "explanation": a.explanation,
            "features": json.loads(a.features_json) if a.features_json else {},
            "method": a.method, "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


# ---------------------------------------------------------------------------
# Track 01: Spatial/Context Intelligence (Satellite)
# ---------------------------------------------------------------------------

@app.post("/api/satellite/{location_id}")
async def get_satellite(location_id: int, db: Session = Depends(get_db)):
    """Fetch satellite segmentation context for a location."""
    loc = db.query(Location).filter(Location.id == location_id).first()
    if not loc:
        raise HTTPException(404, "Location not found")
    try:
        import asyncio as _aio
        sat = await _aio.wait_for(get_satellite_context(loc.lat, loc.lon), timeout=240.0)
    except FortyGuardError as exc:
        raise HTTPException(503, "Satellite context is currently unavailable.")
    except _aio.TimeoutError:
        raise HTTPException(504, "Satellite processing timed out")
    return {
        "location_id": loc.id, "location_name": loc.name,
        "available": sat.get("available", False), "source": sat.get("source", ""),
        "note": sat.get("note", ""), "segments": sat.get("segments", {}),
        "image_year": sat.get("image_year"),
        "image_dimensions": sat.get("image_dimensions"),
        "has_original_image": sat.get("has_original_image", False),
        "has_segmentation_image": sat.get("has_segmentation_image", False),
    }


@app.get("/api/street-context/{location_id}")
async def get_street_context(location_id: int, db: Session = Depends(get_db)):
    """Check street context availability (honest state if unavailable)."""
    if not db.query(Location).filter(Location.id == location_id).first():
        raise HTTPException(404, "Location not found")
    return get_street_context_status()
