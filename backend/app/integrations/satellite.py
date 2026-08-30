"""Satellite context integration — Track 01.

Uses the VERIFIED /v1/satellite endpoint (submit + poll async).
Returns segmentation data: building %, road %, ground %, plus images.

Street context: /v1/street_view returns 404 on this account — we surface
an honest "unavailable on current plan" state rather than faking it.
"""
from __future__ import annotations

import logging

import httpx

from backend.app.config import settings
from backend.app.integrations.fortyguard import (
    FortyGuardError,
    _post,
    _poll,
    _today_str,
)

logger = logging.getLogger(__name__)


async def get_satellite_context(lat: float, lon: float, start_date: str | None = None) -> dict:
    """Fetch satellite segmentation for a location. Returns surface composition + images."""
    if not settings.FORTYGUARD_API_KEY:
        return {
            "available": False,
            "source": "mock",
            "note": "Satellite context requires a FortyGuard API key.",
            "segments": {},
            "image_year": None,
            "image_dimensions": None,
        }

    sd = start_date or _today_str()
    body = {
        "sat": {"latitude": lat, "longitude": lon},
        "date_time": {"start_date": sd, "filter_type": 3},
    }
    try:
        submit = await _post("/satellite", body)
        aid = (submit.get("data") or {}).get("activity_id")
        if not aid:
            raise FortyGuardError(f"satellite submit missing activity_id: {submit}")
        completed = await _poll(aid)
        result = (completed.get("data") or {}).get("result") or {}
        seg = result.get("segmentation") or {}
        segments = seg.get("segments") or {}
        legend = seg.get("image_legend") or {}
        return {
            "available": True,
            "source": "fortyguard",
            "note": "",
            "coordinates": result.get("coordinates"),
            "image_year": result.get("image_year"),
            "image_dimensions": seg.get("image_dimensions"),
            "processing_time_seconds": seg.get("processing_time_seconds"),
            "mode": seg.get("mode"),
            "segments": segments,
            "image_legend": legend,
            "has_original_image": bool(result.get("original_image")),
            "has_segmentation_image": bool(seg.get("image_content")),
        }
    except FortyGuardError:
        raise
    except Exception as exc:
        raise FortyGuardError(f"satellite failed: {exc}") from exc


def get_street_context_status() -> dict:
    """Street context endpoint (/v1/street_view) returns 404 on this account.
    Surface an honest 'unavailable on current plan' state."""
    return {
        "available": False,
        "source": "fortyguard",
        "note": "Street-level imagery endpoint (/v1/street_view) is not available on the current FortyGuard plan. No data has been fabricated.",
    }
