# THERMOS Demo Script — 3-4 Minute Live Walkthrough

## Pre-Demo Checklist (2 min before)
- [ ] Backend running: `curl http://localhost:8000/health` → `{"status":"ok"}`
- [ ] Frontend running: `http://localhost:3000` loads without errors
- [ ] Have a backup: pre-run an agent query on Dubai so if the live one is slow, you can point to the chat panel showing the previous result
- [ ] Browser zoom: 100%, dev tools closed (open only if asked)

---

## 0:00–0:20 — Opening Pitch

> "THERMOS is a heat-risk decision platform for industrial operations. It's not a weather dashboard — it pulls real hyperlocal environmental data, fuses it into a transparent risk score, and lets an AI agent make evidence-backed operational recommendations by calling real tools. Six tracks, one decision loop."

**Action:** App is loaded, showing the Command Center with the map and panels.

---

## 0:20–0:50 — Select Location + Show Risk

**Action:** Click "Dubai Industrial City" in the location dropdown (or search for it).

> "Watch the map fly to Dubai. The markers are color-coded by risk class — green is Low, orange is High, red is Extreme."

**Action:** The risk gauge animates to the score. Point at the breathing thermal gauge.

> "This is real FortyGuard data — heat index 48°C, risk score 63, High class. The gauge glows because the exceedance flag is triggered. Every number comes from a live API call."

**If data is slow:** "The FortyGuard API is asynchronous — it submits an analysis and we poll for results. This takes 5-10 seconds."

---

## 0:50–1:20 — Risk Methodology Transparency

**Action:** Click the **ⓘ info icon** next to "Risk Methodology" below the risk gauge.

> "This is the part most teams hide. We don't use a black-box model — the score is a transparent weighted rule. Heat index gets 35% weight, wet bulb 30%, AQI 20%, and an exceedance flag 15%. You can verify every number by hand. We chose honesty over fake AI."

**Action:** Close the tooltip. Point to the anomaly panel beside the risk gauge.

> "Next to the risk score is anomaly detection. It uses z-score against the 24-hour baseline — if any reading deviates more than 2 standard deviations from the daily norm, it's flagged. Right now Dubai shows no anomalies — everything is within normal range."

---

## 1:20–1:50 — Context + Correlations

**Action:** Scroll down to the Context panel (satellite segmentation).

> "This is real satellite segmentation from FortyGuard — Dubai's surface is 34% building, 64% road, 2% ground. Street-level imagery honestly shows 'unavailable on current plan' — we don't fake data we don't have."

**Action:** Point to the Street View line showing "unavailable on current plan."

> "That's a design principle, not a limitation to hide."

**Action:** Scroll to the Impact Graph panel.

> "This shows real Pearson correlations computed from 24 hourly readings. Heat index and humidity have a very strong positive correlation — r=0.98. Heat index and AQI have a strong negative correlation — r=-0.80. And we're explicit: correlation is not causation. That disclaimer is right there in the UI."

---

## 1:50–2:20 — Scenario Simulator

**Action:** Scroll to the Scenario Simulator. Show the "Shift Operating Window" option.

> "Let's say we want to move operations to an earlier window. I set 8 AM to 12 noon and simulate."

**Action:** Set start_hour=8, end_hour=12, click "Simulate."

> "Risk drops from 63 to 25 — a 38-point improvement. The delta bar shows green, meaning safer. There's also a cooling strategy option that estimates energy impact in kilowatt-hours."

**Action:** Point to the delta bar and explanation text.

---

## 2:20–3:20 — THE CENTERPIECE: Agent Tool-Calling

**Action:** Scroll to the Agent chat panel at the bottom. Type (or click the suggestion):

> "Which operating window is safest?"

**Action:** Click "Ask." Narrate as tool calls appear:

> "Watch this — the agent is calling real tools. First it fetches the heatmap data. Then it gets the environment. Then it computes the risk assessment. Now it's creating scenarios — one for each 6-hour window. Four scenarios. And now it calls compare_scenarios to find the lowest-risk option."

**Action:** Expand each tool call to show the result. Point at the numbers.

> "Every number you see — heat index, risk score, scenario predictions — came from a real tool call. The LLM didn't generate any of these numbers. It just orchestrated the tools and wrote the recommendation."

**Action:** Read the agent's final answer aloud.

> "Safest operating window: 06:00 to 12:00, peak risk 25, delta -38 from baseline. That's an evidence-backed recommendation, not a guess."

**If the agent is slow (>30s):** "The agent is calling multiple real APIs — FortyGuard for data, then running scenarios. If it times out, it falls back to a deterministic mode that calls the same tools." Point to the pre-run result from the backup.

---

## 3:20–3:40 — Close

> "One decision system. Six tracks. Real data from FortyGuard. Transparent scoring — no fake AI, no fabricated numbers. The agent calls real tools and shows you exactly what it retrieved. That's THERMOS."

---

## Fallback Notes

| Step | If it breaks | Fallback |
|------|-------------|----------|
| Location select | API slow/timeout | "FortyGuard is async — it takes a few seconds. Let me try another location." |
| Risk score | 503 error | "Data unavailable for this location right now — this is our honest error state, not a crash." |
| Agent slow | >30s | Point to pre-run backup result. "The agent called these 8 tools — here's the full trace." |
| Agent 429 | Rate limited | "Rate limit hit from rapid testing — let me wait a moment and retry." |
| Map blank | No Mapbox token | "The map needs a token, but all data and analysis still work without it." |
| Heatmap "unavailable" | 0 cells | "The heatmap API returns no cells for this area on our current plan — we show this honestly rather than faking a heat overlay." |

---

## Key Numbers to Cite (from testing, not made up)

| Metric | Value | Source |
|--------|-------|--------|
| Dubai heat_index | 48.1°C | FortyGuard env_params |
| Dubai risk score | 63.3 (High) | rule_v0.1 scorer |
| Dubai safest window | 06:00-12:00, risk 24.6 | compare_scenarios |
| Risk delta (safest) | -38.7 | compare_scenarios |
| Heat index vs humidity r | 0.984 (very strong) | Pearson correlation |
| Heat index vs AQI r | -0.798 (strong negative) | Pearson correlation |
| Anomaly max z-score | 1.46 (no anomaly) | z_score_v0.1 |
| Satellite: Dubai building % | 33.75% | FortyGuard /satellite |
| Satellite: Dubai road % | 64.36% | FortyGuard /satellite |
| Agent tools called | 8 per query | deterministic fallback |
| QA pass rate | 5/5 locations | QA trials |
