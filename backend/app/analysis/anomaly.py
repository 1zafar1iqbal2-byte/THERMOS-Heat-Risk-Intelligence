"""Anomaly Detection — Track 05.

Uses z-score against the 24-hour hourly series for the location.
Lightweight, statistical, explainable — no deep learning.

An anomaly is flagged when any feature's value deviates > 2 standard
deviations from the daily mean for that location.
"""
from __future__ import annotations

import math
from typing import Any

from backend.app.schemas.observation import ObservationNormalized


def _mean(xs: list[float]) -> float:
    valid = [x for x in xs if x is not None]
    return sum(valid) / len(valid) if valid else 0.0


def _std(xs: list[float]) -> float:
    valid = [x for x in xs if x is not None]
    if len(valid) < 2:
        return 0.0
    m = sum(valid) / len(valid)
    var = sum((x - m) ** 2 for x in valid) / len(valid)
    return math.sqrt(var)


def _zscore(value: float | None, xs: list[float]) -> float | None:
    if value is None:
        return None
    s = _std(xs)
    if s == 0:
        return 0.0
    m = _mean(xs)
    return round((value - m) / s, 2)


def detect_anomaly(obs: ObservationNormalized) -> dict[str, Any]:
    """Detect anomalies in the current observation against the 24h series."""
    series = obs.series
    if not series or not series.heat_index or len(series.heat_index) < 3:
        return {
            "anomaly_score": 0.0,
            "is_anomalous": False,
            "method": "z_score_v0.1",
            "explanation": "Insufficient data for anomaly detection (need >= 3 hourly readings).",
            "features": {},
            "sample_size": 0,
        }

    features: dict[str, Any] = {}
    max_z = 0.0
    drivers: list[str] = []

    for name, value, series_data in [
        ("heat_index", obs.heat_index, series.heat_index),
        ("wet_bulb", obs.wet_bulb, series.wet_bulb),
        ("aqi", obs.aqi, series.aqi),
        ("humidity", obs.humidity, series.humidity),
    ]:
        z = _zscore(value, series_data)
        is_anomalous_feat = z is not None and abs(z) > 2.0
        features[name] = {
            "value": value,
            "daily_mean": round(_mean(series_data), 2),
            "daily_std": round(_std(series_data), 2),
            "z_score": z,
            "is_anomalous": is_anomalous_feat,
        }
        if z is not None and abs(z) > max_z:
            max_z = abs(z)
        if is_anomalous_feat:
            drivers.append(name)

    # Anomaly score: 0-100, scaled from max z-score (z=2 => 50, z=3 => 75, z=4+ => 100)
    anomaly_score = min(100.0, max_z * 25.0) if max_z > 0 else 0.0
    is_anomalous = max_z > 2.0

    if is_anomalous:
        explanation = (
            f"Anomalous reading detected: {', '.join(drivers)} deviates significantly "
            f"from the 24-hour baseline (max z-score={max_z:.2f}). "
            f"The representative hour's value is unusual compared to the daily pattern."
        )
    else:
        explanation = (
            f"No anomalies detected. All features are within 2 standard deviations "
            f"of the 24-hour mean (max z-score={max_z:.2f})."
        )

    return {
        "anomaly_score": round(anomaly_score, 1),
        "is_anomalous": is_anomalous,
        "method": "z_score_v0.1",
        "explanation": explanation,
        "features": features,
        "drivers": drivers,
        "sample_size": len(series.heat_index),
    }
