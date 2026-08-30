"""Rule-based risk scorer — rule_v0.1. Transparent, NOT ML.

risk_score = w1*normalize(heat_index) + w2*normalize(wet_bulb)
           + w3*normalize(aqi) + w4*exceedance_flag
risk_class = Low / Moderate / High / Extreme (by thresholds)

The LLM is never the source of numerical truth: all scores come from here.
"""
from backend.app.config import settings
from backend.app.schemas.observation import ObservationNormalized
from backend.app.schemas.risk import RiskDriver, RiskDrivers

NORM_RANGES = {
    "heat_index": (27.0, 54.0),
    "wet_bulb": (20.0, 35.0),
    "aqi": (0.0, 300.0),
}
EXCEED_HEAT_INDEX = 45.0
EXCEED_WET_BULB = 32.0


def _normalize(field: str, value: float | None) -> float:
    if value is None:
        return 0.0
    lo, hi = NORM_RANGES[field]
    if value <= lo:
        return 0.0
    if value >= hi:
        return 100.0
    return (value - lo) / (hi - lo) * 100.0


def _class(score: float) -> str:
    if score < settings.THRESHOLD_LOW:
        return "Low"
    if score < settings.THRESHOLD_MODERATE:
        return "Moderate"
    if score < settings.THRESHOLD_HIGH:
        return "High"
    return "Extreme"


def score_vector(heat_index: float | None, wet_bulb: float | None, aqi: float | None):
    n_hi = _normalize("heat_index", heat_index)
    n_wb = _normalize("wet_bulb", wet_bulb)
    n_aqi = _normalize("aqi", aqi)
    exceed = 100.0 if (
        (heat_index is not None and heat_index > EXCEED_HEAT_INDEX)
        or (wet_bulb is not None and wet_bulb > EXCEED_WET_BULB)
    ) else 0.0
    score = (
        settings.W_HEAT_INDEX * n_hi
        + settings.W_WET_BULB * n_wb
        + settings.W_AQI * n_aqi
        + settings.W_EXCEEDANCE * exceed
    )
    return score, n_hi, n_wb, n_aqi, exceed


def score(obs: ObservationNormalized):
    s, n_hi, n_wb, n_aqi, exceed = score_vector(obs.heat_index, obs.wet_bulb, obs.aqi)
    triggered = exceed > 0
    drivers = RiskDrivers(
        heat_index=RiskDriver(
            name="heat_index", raw_value=obs.heat_index, normalized=round(n_hi, 1),
            weight=settings.W_HEAT_INDEX, contribution=round(settings.W_HEAT_INDEX * n_hi, 1),
        ),
        wet_bulb=RiskDriver(
            name="wet_bulb", raw_value=obs.wet_bulb, normalized=round(n_wb, 1),
            weight=settings.W_WET_BULB, contribution=round(settings.W_WET_BULB * n_wb, 1),
        ),
        aqi=RiskDriver(
            name="aqi", raw_value=obs.aqi, normalized=round(n_aqi, 1),
            weight=settings.W_AQI, contribution=round(settings.W_AQI * n_aqi, 1),
        ),
        exceedance=RiskDriver(
            name="exceedance", raw_value=None, normalized=round(exceed, 1),
            weight=settings.W_EXCEEDANCE, contribution=round(settings.W_EXCEEDANCE * exceed, 1),
        ),
        weights_sum=round(settings.weights_sum, 2),
        exceedance_triggered=triggered,
    )
    return round(s, 1), _class(s), drivers


def peak_in_window(obs: ObservationNormalized, start_hour: int, end_hour: int) -> float:
    """Peak (worst) risk score within [start_hour, end_hour] inclusive, using the 24h series."""
    if not obs.series or not obs.series.heat_index:
        return round(score_vector(obs.heat_index, obs.wet_bulb, obs.aqi)[0], 1)
    n = len(obs.series.heat_index)
    s = max(0, start_hour)
    e = min(n - 1, end_hour)
    if s > e:
        s, e = 0, n - 1
    worst = 0.0
    for h in range(s, e + 1):
        v = score_vector(obs.series.heat_index[h], obs.series.wet_bulb[h], obs.series.aqi[h])[0]
        worst = max(worst, v)
    return round(worst, 1)


def safest_window(obs: ObservationNormalized, window: int = 4) -> dict:
    """Find the safest contiguous operating window of `window` hours. Uses real series only."""
    if not obs.series or not obs.series.heat_index or len(obs.series.heat_index) < window:
        return {"start_hour": 0, "end_hour": 23, "peak_risk": round(score_vector(obs.heat_index, obs.wet_bulb, obs.aqi)[0], 1)}
    best = None
    n = len(obs.series.heat_index)
    for s in range(0, n - window + 1):
        peak = peak_in_window(obs, s, s + window - 1)
        if best is None or peak < best["peak_risk"]:
            best = {"start_hour": s, "end_hour": s + window - 1, "peak_risk": peak}
    return best
