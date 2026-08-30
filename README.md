# THERMOS — Heat Risk Intelligence

THERMOS is an autonomous hyperlocal heat intelligence platform for industrial operations teams. It pulls real environmental data from the FortyGuard API, fuses it into a transparent risk score, detects anomalies, correlates environmental stress factors, simulates operational alternatives, and lets an AI agent answer decision questions by calling real tools — never fabricating numbers.

Built for the FortyGuard Hackathon 2026.

---

## Tracks Covered

| Track | How THERMOS addresses it |
|-------|--------------------------|
| **01 — Spatial/Context Intelligence** | Real FortyGuard satellite segmentation (building/road/ground percentages) via `/v1/satellite`. Street View honestly marked "unavailable on current plan" — no fabricated data. |
| **02 — Buildings & Energy** | Cooling strategy scenario estimates energy impact (kWh) from risk delta — labeled as an estimate, not a validated energy model. |
| **03 — Environmental Data Fusion** | FortyGuard `env_params` returns 24-hour hourly series (heat_index, wet_bulb, AQI, humidity). Fused into a single risk score with transparent, auditable weights. |
| **04 — (Excluded)** | Brief was never provided. |
| **05 — Model Designing (Anomaly)** | Z-score anomaly detection against the 24-hour baseline. Outputs score (0-100), which features drove it, and a plain-language explanation. Stored in a dedicated `anomalies` table. |
| **06 — Agentic AI** | 10-tool LLM agent with native function calling. Each tool call and its result is visibly shown in the chat UI in real time. Multi-step queries orchestrate across risk, anomaly, and comparison tools. |
| **07 — Data Analysis & Correlation** | Pearson correlation between heat_index and AQI / wet_bulb / humidity from the 24h series. Impact graph shows Heat → Exposure → Environmental Stress → Operational Impact. Explicitly labeled "correlation, not causation." |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Frontend (Next.js + Mapbox)                   │
│  Command Center (single page):                                    │
│  Map │ Risk Gauge │ Anomaly │ Satellite │ Correlations │          │
│  Scenarios │ Agent Chat (visible tool calls)                      │
└──────────────────────────┬──────────────────────────────────────┘
                           │ REST API (CORS + rate-limited)
┌──────────────────────────▼──────────────────────────────────────┐
│                    Backend (FastAPI, single service)              │
│                                                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐  │
│  │FortyGuard│  │ Risk     │  │ Anomaly  │  │ Correlation      │  │
│  │ Client   │  │ Scorer   │  │ Detector │  │ (Pearson r)       │  │
│  │(async)   │  │(rule_v0.1│  │(z-score) │  │                  │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────────────┘  │
│       │              │              │              │               │
│  ┌────▼──────────────▼──────────────▼──────────────▼─────────┐    │
│  │              Agent Orchestrator (10 tools)                 │    │
│  │  LLM tool-calling + deterministic fallback                │    │
│  └──────────────────────────────────────────────────────────┘    │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────┐    │
│  │         SQLite (6 tables: locations, observations,       │    │
│  │    risk_assessments, scenarios, anomalies, agent_runs)   │    │
│  └──────────────────────────────────────────────────────────┘    │
└───────────────────────────────────────────────────────────────────┘
                           │
              ┌────────────▼────────────┐
              │   FortyGuard API (v1)    │
              │  /env_params (24h data)  │
              │  /heatmap (spatial)      │
              │  /satellite (segmentation)│
              └─────────────────────────┘
```

**Stack:** Next.js + TypeScript + Tailwind + Mapbox | FastAPI + SQLAlchemy | SQLite (6 tables) | Rule-based risk scoring (not ML) | 10-tool LLM agent (OpenRouter, OpenAI-compatible)

---

## What Makes This Different From a Weather Dashboard

A weather dashboard shows you numbers. THERMOS closes a **decision loop**:

1. **Fusion** — FortyGuard returns 24 hourly readings per parameter. THERMOS fuses heat_index, wet_bulb, AQI, and humidity into one auditable risk score using a documented weighted formula (not a black box).

2. **Risk** — Dubai: heat_index=48.1°C, wet_bulb=28.3°C, AQI=166.2 → **score 63.3 (High)**, with driver contributions shown (heat_index=27.4, wet_bulb=9.9, AQI=11.1, exceedance triggered).

3. **Anomaly** — Z-score against the 24-hour baseline. If any feature deviates >2σ from the daily mean, it's flagged with an explanation. (Dubai: max z=1.46, no anomaly — all features within normal range.)

4. **Correlation** — Real Pearson coefficients from 24 hourly readings: heat_index vs humidity r=0.984 (very strong positive), heat_index vs AQI r=-0.798 (strong negative). These are real computed statistics, not placeholders.

5. **Scenario** — Shift the operating window to 08:00-12:00 → risk drops from 63.3 to 24.6 (delta -38.7). Add cooling → risk drops to 32.0. Cooling strategy with 50kW capacity → ~22.9 kWh estimated energy impact.

6. **Agent** — Ask "Which operating window is safest?" → the agent calls `get_heatmap`, `get_environment`, `get_risk_assessment`, creates 4 shift-window scenarios, calls `compare_scenarios`, and recommends the safest window citing the exact numbers — every one from real API data, never from the LLM.

---

## Honesty / Transparency Design Choices

THERMOS explicitly does not overclaim. This is a strength, not a limitation:

- **Risk score is rule-based (rule_v0.1), not trained ML.** The formula is shown in the UI via an info icon:
  ```
  score = 0.35×normalize(heat_index) + 0.30×normalize(wet_bulb)
        + 0.20×normalize(aqi) + 0.15×exceedance_flag
  ```
  We chose transparency over fake AI. A judge can verify every number by hand.

- **Anomaly detection uses z-score (z_score_v0.1), not deep learning.** The method is shown in the UI: `z = (value - mean) / std`, flagged when |z| > 2.0. No black box.

- **Street View shows "unavailable on current plan."** The `/v1/street_view` endpoint returns 404 on this FortyGuard key. Rather than faking data or hiding the panel, THERMOS shows an honest unavailable state.

- **"Correlation does not imply causation."** This disclaimer is shown in the Impact Graph panel. The UI never implies causal claims.

- **Heatmap shows "unavailable for this area" when n_cells=0.** The FortyGuard heatmap API returns 0 cells for all tested locations on this key. THERMOS surfaces this honestly rather than fabricating a heat overlay.

- **The LLM is never the source of numerical truth.** All risk scores, correlations, anomaly scores, and scenario predictions come from deterministic Python code. The LLM only orchestrates tool calls and writes natural-language answers citing the numbers the tools returned.

---

## How This Scales

THERMOS is the smallest reliable version of the same decision loop that powers the full commercial architecture. The hackathon build uses SQLite (6 tables) and a rule-based scorer; the production system uses PostgreSQL + PostGIS (17 tables), an XGBoost ensemble trained on historical incident data, full observability (Prometheus/Grafana), CI/CD, and 13 agent tools (satellite, street-view, anomaly, impact, reports). The fusion → risk → anomaly → correlation → scenario → agent pattern transfers directly — we built the core loop first, not a demo of a loop.

---

## Setup

### Prerequisites
- Python 3.12+
- Node.js 20+

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # Fill in your keys
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### Frontend
```bash
cd frontend
npm install
copy .env.local.example .env.local   # Fill in your Mapbox token
npm run build
npm run start
```

Open http://localhost:3000

### Environment Variables

| Variable | Where | Required | Description |
|----------|-------|----------|-------------|
| `FORTYGUARD_API_KEY` | backend/.env | Yes | Real heat/environmental data |
| `OPENAI_API_KEY` | backend/.env | No | LLM agent (blank = deterministic fallback) |
| `OPENAI_BASE_URL` | backend/.env | No | OpenAI-compatible endpoint (OpenRouter, GLM, etc.) |
| `OPENAI_MODEL` | backend/.env | No | Tool-capable model ID |
| `NEXT_PUBLIC_MAPBOX_TOKEN` | frontend/.env.local | Yes | Map rendering (free at account.mapbox.com) |

---

## Security Notes

- **Rate limiting:** Per-endpoint in-memory rate limiter (30/min expensive, 120/min general). CORS preflight (OPTIONS) excluded from counting.
- **CORS:** Strict origin allowlist (`http://localhost:3000` only). Methods restricted to GET/POST/OPTIONS.
- **Input validation:** Pydantic validates all inputs — lat/lon bounded to valid ranges, name length capped, all fields type-checked.
- **Error sanitization:** Global exception handler returns generic "Internal server error" to clients; full stack traces logged server-side only. No API internals, SQL errors, or file paths exposed.
- **Security headers:** CSP, X-Content-Type-Options, X-Frame-Options (DENY), Referrer-Policy, Permissions-Policy, HSTS (HTTPS only).
- **Secrets:** All keys in `.env` (gitignored). No secrets in frontend code. `.env.example` documents required vars without real values.
