"""FortyGuard API client — async, built on the VERIFIED contract.

See docs/fortyguard-api-contract.md for the real endpoints + field shapes (verified live).

Live mode (real key):  submit + poll the async /v1/env_params and /v1/heatmap
endpoints. Live failures raise FortyGuardError; callers surface a 503 / "data
unavailable" state — we NEVER fabricate values for a live source.

Mock mode (no key): deterministic demo data, labeled source="mock" everywhere.
"""
from __future__ import annotations

import asyncio
import logging
import math
import random
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.app.config import settings
from backend.app.schemas.observation import HourlySeries, ObservationNormalized

logger = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(20.0, connect=8.0)
MAX_RETRY = 3
RETRYABLE = {429, 502, 503, 504}


class FortyGuardError(Exception):
    """Raised when the live FortyGuard API fails or returns unusable data."""


def _headers() -> dict[str, str]:
    return {"api-key": settings.FORTYGUARD_API_KEY, "Content-Type": "application/json"}


async def _post(path: str, body: dict) -> dict:
    url = settings.FORTYGUARD_BASE_URL.rstrip("/") + path
    last = "unknown"
    for attempt in range(1, MAX_RETRY + 1):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as c:
                r = await c.post(url, json=body, headers=_headers())
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last = f"{type(exc).__name__}: {exc}"
            if attempt < MAX_RETRY:
                await asyncio.sleep(0.5 * 2 ** (attempt - 1))
            continue
        if r.status_code < 400:
            try:
                return r.json()
            except ValueError:
                raise FortyGuardError(f"{path}: non-JSON response (HTTP {r.status_code})")
        if r.status_code in RETRYABLE:
            last = f"HTTP {r.status_code}"
            if attempt < MAX_RETRY:
                await asyncio.sleep(0.5 * 2 ** (attempt - 1))
            continue
        raise FortyGuardError(f"{path} failed: HTTP {r.status_code} {r.text[:200]}")
    raise FortyGuardError(f"{path} failed after {MAX_RETRY} attempts: {last}")


async def _get(path: str) -> dict:
    url = settings.FORTYGUARD_BASE_URL.rstrip("/") + path
    last = "unknown"
    for attempt in range(1, 3):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as c:
                r = await c.get(url, headers=_headers())
            if r.status_code < 400:
                return r.json()
            raise FortyGuardError(f"GET {path} failed: HTTP {r.status_code}")
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last = f"{type(exc).__name__}: {exc}"
            if attempt < 2:
                await asyncio.sleep(2)
            continue
    raise FortyGuardError(f"GET {path} failed: {last}")


async def _poll(activity_id: str) -> dict:
    """Poll /v1/status/{aid} until Completed/Failed. Returns the full response dict."""
    for _ in range(settings.POLL_MAX_ATTEMPTS):
        resp = await _get(f"/status/{activity_id}")
        status = (resp.get("data") or {}).get("status", "")
        if status == "Completed":
            return resp
        if status in ("Failed", "Error"):
            raise FortyGuardError(f"activity {activity_id} status={status}")
        await asyncio.sleep(settings.POLL_INTERVAL_SECONDS)
    raise FortyGuardError(
        f"activity {activity_id} timed out after {settings.POLL_MAX_ATTEMPTS} polls"
    )


def _today_str() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def aoi_polygon(lat: float, lon: float, half_deg: float = 0.05) -> dict:
    """Small CCW GeoJSON Polygon around a point (~half_deg degrees => ~5km at half=0.05)."""
    d = half_deg
    ring = [
        [lon - d, lat - d],
        [lon + d, lat - d],
        [lon + d, lat + d],
        [lon - d, lat + d],
        [lon - d, lat - d],
    ]
    return {"type": "Polygon", "coordinates": [ring]}


def _to_utc_naive(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def parse_env_result(result: dict, input_temperature: float | None = None) -> ObservationNormalized:
    """Parse a Completed env_params result dict into ObservationNormalized.

    Pure function — also used to re-derive display fields from stored raw_json.
    Representative scalar = the peak heat_index hour (conservative worst-case baseline).
    """
    locations = result.get("locations") or []
    if not locations:
        return ObservationNormalized(source="fortyguard", data_status="unavailable", raw_json=result)
    loc = locations[0]
    params = loc.get("parameters") or {}
    meta = result.get("metadata") or {}
    timestamps = meta.get("timestamps") or []

    hi = params.get("heat_index_celsius") or []
    wb = params.get("wet_bulb_temperature_celsius") or []
    aqi = params.get("air_quality:idx") or []  # NOTE: colon in key (verified)
    hum = params.get("relative_humidity_percent") or []

    n = 0
    if hi and wb and aqi and hum:
        n = min(len(hi), len(wb), len(aqi), len(hum))
    series = (
        HourlySeries(
            timestamps=list(timestamps[:n]),
            heat_index=[float(x) for x in hi[:n]],
            wet_bulb=[float(x) for x in wb[:n]],
            aqi=[float(x) for x in aqi[:n]],
            humidity=[float(x) for x in hum[:n]],
        )
        if n else None
    )

    def _at(arr, i):
        if 0 <= i < len(arr) and arr[i] is not None:
            return float(arr[i])
        return None

    rep_hour = None
    if hi:
        rep_hour = max(range(len(hi)), key=lambda i: hi[i] if hi[i] is not None else -1e9)
        heat_index = _at(hi, rep_hour)
        wet_bulb = _at(wb, rep_hour)
        aqi_v = _at(aqi, rep_hour)
        hum_v = _at(hum, rep_hour)
        rep_ts = timestamps[rep_hour] if rep_hour < len(timestamps) else None
    else:
        heat_index = wet_bulb = aqi_v = hum_v = None
        rep_ts = None

    present = sum(1 for v in (heat_index, wet_bulb, aqi_v, hum_v) if v is not None)
    data_status = "ok" if present >= 4 else ("partial" if present > 0 else "unavailable")

    return ObservationNormalized(
        temperature=loc.get("temperature", input_temperature),
        heat_index=heat_index,
        humidity=hum_v,
        wet_bulb=wet_bulb,
        aqi=aqi_v,
        source="fortyguard",
        source_timestamp=_to_utc_naive(rep_ts),
        data_status=data_status,
        representative_hour=rep_hour,
        series=series,
        raw_json=result,
    )


async def get_environment(
    lat: float, lon: float, start_date: str | None = None, temperature: float | None = None
) -> ObservationNormalized:
    if not settings.FORTYGUARD_API_KEY:
        return _mock_environment(lat, lon)
    sd = start_date or _today_str()
    temp = temperature if temperature is not None else settings.DEFAULT_INPUT_TEMPERATURE
    body = {
        "latitude": lat,
        "longitude": lon,
        "temperature": temp,
        "date_time": {"start_date": sd, "filter_type": 3},
    }
    last_err = None
    for attempt in range(2):
        try:
            submit = await _post("/env_params", body)
            aid = (submit.get("data") or {}).get("activity_id")
            if not aid:
                raise FortyGuardError(f"env_params submit missing activity_id: {submit}")
            completed = await _poll(aid)
            result = (completed.get("data") or {}).get("result") or {}
            obs = parse_env_result(result, input_temperature=temp)
            if obs.data_status == "unavailable":
                raise FortyGuardError("env_params returned no usable environmental fields.")
            return obs
        except FortyGuardError as exc:
            last_err = exc
            if attempt < 1:
                await asyncio.sleep(3)
                continue
            raise
        except Exception as exc:
            raise FortyGuardError(f"env_params failed: {exc}") from exc
    raise last_err if last_err else FortyGuardError("env_params failed")


async def get_heatmap(
    lat: float, lon: float, start_date: str | None = None, half_deg: float = 0.05
) -> dict:
    """Submit a heatmap for a small AOI around (lat, lon). Returns features/n_cells/available."""
    if not settings.FORTYGUARD_API_KEY:
        return {"features": [], "n_cells": 0, "available": False, "source": "mock",
                "note": "mock mode — no API key"}
    sd = start_date or _today_str()
    body = {"polygon_aoi": aoi_polygon(lat, lon, half_deg),
            "date_time": {"start_date": sd, "filter_type": 3}}
    try:
        submit = await _post("/heatmap", body)
        aid = (submit.get("data") or {}).get("activity_id")
        if not aid:
            raise FortyGuardError(f"heatmap submit missing activity_id: {submit}")
        completed = await _poll(aid)
        result = (completed.get("data") or {}).get("result") or {}
        map_data = result.get("map_data") or {}
        stats = result.get("stats_data") or {}
        features = map_data.get("features") or []
        n_cells = stats.get("n_cells", 0) or 0
        return {
            "features": features,
            "n_cells": n_cells,
            "available": n_cells > 0 and len(features) > 0,
            "source": "fortyguard",
            "note": "" if n_cells > 0 else "heatmap data unavailable for this area (n_cells=0)",
        }
    except FortyGuardError:
        raise
    except Exception as exc:
        raise FortyGuardError(f"heatmap failed: {exc}") from exc


def _mock_environment(lat: float, lon: float) -> ObservationNormalized:
    rng = random.Random(int(abs(lat * 1000 + lon * 100)))
    today = datetime.now(timezone.utc).date()
    timestamps = [
        datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
        .replace(hour=h)
        .isoformat()
        for h in range(24)
    ]
    base = 33 + 8 * abs(math.sin(lat * 0.1)) + 4 * abs(math.cos(lon * 0.1))
    hi = [round(base + 8 * math.sin((h - 6) * 0.5) + rng.uniform(-1, 1), 1) for h in range(24)]
    wb = [round(base - 5 + 2 * math.cos(h * 0.4), 1) for h in range(24)]
    aqi = [round(120 + 60 * abs(math.sin(h * 0.3)), 1) for h in range(24)]
    hum = [round(50 + 30 * math.cos(h * 0.3), 1) for h in range(24)]
    hi = [min(max(v, 20.0), 70.0) for v in hi]
    rep = max(range(24), key=lambda i: hi[i])
    series = HourlySeries(timestamps=timestamps, heat_index=hi, wet_bulb=wb, aqi=aqi, humidity=hum)
    raw = {"source": "mock", "timestamps": timestamps, "heat_index_celsius": hi,
           "wet_bulb_temperature_celsius": wb, "air_quality:idx": aqi,
           "relative_humidity_percent": hum}
    return ObservationNormalized(
        temperature=round(base, 1),
        heat_index=hi[rep],
        humidity=hum[rep],
        wet_bulb=wb[rep],
        aqi=aqi[rep],
        source="mock",
        source_timestamp=_to_utc_naive(timestamps[rep]),
        data_status="mock",
        representative_hour=rep,
        series=series,
        raw_json=raw,
    )
