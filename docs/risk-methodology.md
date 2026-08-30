# THERMOS Risk Methodology — v0.1 (Rule-Based, NOT ML)

THERMOS uses a **transparent, rule-based risk scoring function** — not a trained ML model.
This is a deliberate design choice: the scoring logic is fully auditable, the weights are
configurable via environment, and every number shown in the UI is reproducible from the
inputs. The LLM agent is never the source of numerical truth — all scores come from this
deterministic function.

## Formula

```
risk_score = w1 * normalize(heat_index)
           + w2 * normalize(wet_bulb)
           + w3 * normalize(aqi)
           + w4 * exceedance_flag
```
where `exceedance_flag` is 100 if either critical threshold is breached, else 0.

### Default weights (configurable; must sum to 1.0)

| Component    | Weight | Rationale |
|--------------|--------|-----------|
| Heat Index   | 0.35   | Primary driver of outdoor heat stress |
| Wet Bulb     | 0.30   | Governs evaporative cooling capacity |
| AQI          | 0.20   | Respiratory stress compounds heat risk |
| Exceedance   | 0.15   | Binary flag for critical threshold breach |

### Normalization ranges (raw → 0–100)

| Parameter   | Low (0) | High (100) | Unit |
|-------------|---------|------------|------|
| Heat Index  | 27 C    | 54 C       | C    |
| Wet Bulb    | 25 C    | 35 C       | C    |
| AQI         | 0       | 300        | -    |

Values below the low bound score 0; above the high bound score 100; linear between.

### Exceedance flag

Returns 100 if **either** is true: Heat Index > 45 C, or Wet Bulb > 32 C. Otherwise 0.

## Risk classification (0–100)

| Score range | Class    | Meaning |
|-------------|----------|---------|
| 0 – 24      | Low      | Normal operations |
| 25 – 49     | Moderate | Monitor; ensure hydration |
| 50 – 74     | High     | Reduce exposure; enforce rest cycles |
| 75 – 100    | Extreme  | Suspend outdoor ops / emergency protocols |

Thresholds are configurable (`THRESHOLD_LOW/MODERATE/HIGH`).

## Representative value & the 24-hour series

The FortyGuard `env_params` endpoint returns **24 hourly values** per parameter for the
requested date. The baseline observation stores the full series in `raw_json` (audit) and
uses the **peak heat-index hour** as the representative scalar for the baseline risk
(conservative worst-case exposure). The full series is available for the scenario simulator
and the "which operating window is safest" analysis.

## Scenario modeling (re-runs the scorer with modified inputs)

| Scenario type   | How inputs change | Deterministic result |
|-----------------|-------------------|----------------------|
| shift_window    | Restrict to hours [start,end]; take the peak risk within that window | peak_in_window over the real 24h series |
| add_cooling     | heat_index -= d, wet_bulb -= d; re-score the peak hour | score_vector with reduced inputs |
| alternate_site  | Fetch real FortyGuard data for another location; score it | score_vector on the alt site's peak-hour values |

`risk_delta = predicted_risk - baseline_risk` (negative = improvement).

## Limitations (honest)

1. Weights are expert-estimated, not fitted to incident data.
2. No temporal accumulation (cumulative exposure over a shift).
3. No individual factors (fitness, acclimatization, PPE).
4. Static normalization ranges (no regional adjustment).
5. The FortyGuard `heatmap` grid currently returns 0 cells for tested areas on this API key;
   THERMOS surfaces that as an explicit "data unavailable" state and uses `env_params` as the
   primary data source.

## Production path (out of scope for this build)

- Replace with an XGBoost ensemble trained on historical incident data.
- Add PostGIS spatial interpolation for microclimate resolution.
- Integrate wearable sensor data + temporal accumulation models.
- See the THERMOS Master Specification for the full commercial architecture.
