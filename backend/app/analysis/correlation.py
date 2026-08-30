"""Data Analysis & Correlation — Track 07.

Computes Pearson correlation between environmental variables using
the 24-hour hourly series from FortyGuard observations.

IMPORTANT: These are CORRELATIONS, not causal claims. The UI must
label this explicitly.
"""
from __future__ import annotations

import math
from typing import Any

from backend.app.schemas.observation import ObservationNormalized


def pearson(x: list[float], y: list[float]) -> float | None:
    """Pearson correlation coefficient. Returns None if insufficient data."""
    n = min(len(x), len(y))
    if n < 3:
        return None
    xs = [x[i] for i in range(n) if x[i] is not None and y[i] is not None]
    ys = [y[i] for i in range(n) if x[i] is not None and y[i] is not None]
    n = len(xs)
    if n < 3:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    sxy = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return None
    return round(sxy / math.sqrt(sxx * syy), 3)


def _strength(r: float | None) -> str:
    if r is None:
        return "insufficient data"
    a = abs(r)
    if a < 0.2:
        return "negligible"
    if a < 0.4:
        return "weak"
    if a < 0.6:
        return "moderate"
    if a < 0.8:
        return "strong"
    return "very strong"


def _direction(r: float | None) -> str:
    if r is None:
        return ""
    return "positive" if r > 0 else "negative"


def compute_correlations(obs: ObservationNormalized) -> dict[str, Any]:
    """Compute correlations from the 24h hourly series."""
    series = obs.series
    if not series or not series.heat_index or len(series.heat_index) < 3:
        return {
            "sample_size": 0,
            "correlations": {},
            "note": "Insufficient data for correlation analysis (need >= 3 hourly readings).",
            "disclaimer": "Correlation does not imply causation.",
        }

    hi = series.heat_index
    wb = series.wet_bulb
    aqi = series.aqi
    hum = series.humidity

    n = len(hi)
    correlations: dict[str, Any] = {}

    r_hiq_aqi = pearson(hi, aqi)
    correlations["heat_index_vs_aqi"] = {
        "coefficient": r_hiq_aqi,
        "strength": _strength(r_hiq_aqi),
        "direction": _direction(r_hiq_aqi),
        "explanation": (
            f"Heat index and AQI show a {_strength(r_hiq_aqi)} {_direction(r_hiq_aqi)} correlation (r={r_hiq_aqi}). "
            f"This means as heat index rises, air quality tends to {'worsen' if r_hiq_aqi and r_hiq_aqi > 0 else 'improve' if r_hiq_aqi else '—'}."
        ) if r_hiq_aqi is not None else "Insufficient paired data.",
    }

    r_hiq_wb = pearson(hi, wb)
    correlations["heat_index_vs_wet_bulb"] = {
        "coefficient": r_hiq_wb,
        "strength": _strength(r_hiq_wb),
        "direction": _direction(r_hiq_wb),
        "explanation": (
            f"Heat index and wet bulb show a {_strength(r_hiq_wb)} {_direction(r_hiq_wb)} correlation (r={r_hiq_wb}). "
            f"This reflects the {'coupled' if r_hiq_wb and r_hiq_wb > 0 else 'decoupled'} relationship between sensible and latent heat."
        ) if r_hiq_wb is not None else "Insufficient paired data.",
    }

    r_hiq_hum = pearson(hi, hum)
    correlations["heat_index_vs_humidity"] = {
        "coefficient": r_hiq_hum,
        "strength": _strength(r_hiq_hum),
        "direction": _direction(r_hiq_hum),
        "explanation": (
            f"Heat index and humidity show a {_strength(r_hiq_hum)} {_direction(r_hiq_hum)} correlation (r={r_hiq_hum})."
        ) if r_hiq_hum is not None else "Insufficient paired data.",
    }

    impact_graph = [
        {"node": "Heat", "metric": "heat_index", "value": obs.heat_index, "unit": "C"},
        {"node": "Exposure", "metric": "wet_bulb", "value": obs.wet_bulb, "unit": "C",
         "linked_to": "Heat", "correlation": r_hiq_wb},
        {"node": "Environmental Stress", "metric": "aqi", "value": obs.aqi, "unit": "",
         "linked_to": "Heat", "correlation": r_hiq_aqi},
        {"node": "Operational Impact", "metric": "risk_score", "value": None, "unit": "",
         "linked_to": "Environmental Stress", "correlation": None,
         "note": "Risk score is a deterministic function of the above inputs (rule_v0.1), not a correlation."},
    ]

    return {
        "sample_size": n,
        "time_frame": "24-hour hourly series",
        "correlations": correlations,
        "impact_graph": impact_graph,
        "disclaimer": "Correlation does not imply causation. These statistics describe observed co-variation in a single 24-hour window.",
    }
