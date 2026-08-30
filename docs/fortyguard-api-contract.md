# FortyGuard API — Verified Contract (THERMOS)

> Verified live on 2026-08-26 against `https://api.fortyguard.com/v1` with a real API key.
> Every field name below is taken from a **real API response**, not guessed.
> This satisfies the HARD SCOPE rule: "Verify every field against a real API response before using it."

## Auth & rate limits
- Request header: `api-key: <key>`
- Rate limit: 100 requests per window (response headers `x-ratelimit-limit`, `x-ratelimit-remaining`, `x-ratelimit-reset`)
- Server: `envoy` (FastAPI application behind an Envoy gateway)

## Async model (important)
Both data endpoints are **asynchronous**:
1. `POST` a submission → response body `{"data":{"activity_id":"<uuid>"}}`
2. `GET /v1/status/{activity_id}` → poll until `data.status == "Completed"` (it is `"Processing"` while running)

---

## POST /v1/env_params — submit environmental analysis

Request body:
```json
{
  "latitude": 25.2048,
  "longitude": 55.2708,
  "temperature": 35,
  "date_time": {"start_date": "2024-07-15", "filter_type": 3}
}
```
- `date_time.filter_type` MUST be an integer literal: **1, 2, 3, or 4**. Only **3** returned 200 with a single `start_date` (1, 2, 4 → HTTP 500). `filter_type=3` returns a full 24-hour hourly series for `start_date`.
- `start_date` format: `YYYY-MM-DD` (verified accepted).
- `temperature`: number (Celsius); echoed back in the result as `locations[].temperature`.

Submit response (HTTP 200):
```json
{"error":false,"status_code":200,
 "message":"Environment Parameters Analysis Submitted Successfully",
 "data":{"activity_id":"8dbb9fcc-28a8-483e-92d7-f1451aa550c8"}}
```

Completed result (`GET /v1/status/{activity_id}`):
```json
{"error":false,"status_code":200,"message":"Completed","data":{
  "activity_id":"...","status":"Completed",
  "result":{
    "metadata":{
      "timezone":"GMT+4","timezone_offset_hours":4,
      "time_range":{"start":"2024-07-15T00:00:00+04:00","end":"2024-07-15T23:00:00+04:00","interval":"1h","count":24},
      "timestamps":["2024-07-15T00:00:00+04:00", "...24 hourly timestamps..."]
    },
    "locations":[{
      "lat":25.2048,"lon":55.2708,"elevation":6.0,"temperature":35.0,
      "parameters":{
        "heat_index_celsius":[55.0,58.1,61.1,63.6,65.6,65.0,66.4,63.8,57.3,48.9,43.4,40.6,40.4,41.3,38.7,39.7,45.8,43.2,49.9,51.2,51.4,52.5,54.5,55.5],
        "apparent_temperature_celsius":[40.8,"..."],
        "relative_humidity_percent":[77.7,"..."],
        "precipitation_mm":[0.0,"..."],
        "cloud_cover_octas":[12.0,"..."],
        "wet_bulb_temperature_celsius":[29.4,29.6,29.9,"..."],
        "air_quality:idx":[196.9,164.5,"..."],
        "air_quality_pm2p5:idx":[157.1,"..."],
        "air_quality_pm10:idx":[122.5,"..."],
        "air_quality_no2:idx":[12.6,"..."],
        "aqi_us_co":[3.7,"..."],
        "air_quality_o3:idx":[196.9,"..."],
        "air_quality_so2:idx":[8.5,"..."],
        "methane_ppb":[null,"..."],
        "co2_ppm":[null,"..."]
      },
      "solar_irradiance":{"clear_sky":{"ghi":475.21,"dni":413.98,"dhi":151.21},"description":"..."}
    }]
  }
}}
```

> **Note:** the AQI key contains a colon — `air_quality:idx`. Parse with a tolerant dict access, not attribute access.

---

## POST /v1/heatmap — submit heatmap analysis

Request body:
```json
{
  "polygon_aoi": {"type":"Polygon","coordinates":[[[55.20,25.15],[55.30,25.15],[55.30,25.25],[55.20,25.25],[55.20,25.15]]]},
  "date_time": {"start_date": "2024-07-15", "filter_type": 3}
}
```
- `polygon_aoi` MUST be a GeoJSON object: `Polygon`, `Feature`, or `FeatureCollection`.
  - A bare coordinate list is rejected (422 `dict_type`).
  - An empty object `{}` is rejected (400 "Expected one of: FeatureCollection, Feature, Polygon").
- GeoJSON `Polygon.coordinates` = `[[[lon,lat],...]]` — an array of rings, each ring an array of `[lon, lat]` positions, closed (first == last).

Submit response (HTTP 200):
```json
{"error":false,"status_code":200,"message":"Heatmap Submitted Successfully",
 "data":{"activity_id":"70d64104-ddd3-44f6-851a-a9b3701c1111"}}
```

Completed result:
```json
{"data":{"result":{
  "map_data":{"type":"FeatureCollection","features":[...]},
  "stats_data":{"activity_id":"...","n_cells":<int>}
}}}
```

### Data-coverage note (honest)
For the test key, `/v1/heatmap` returned `features: []` and `n_cells: 0` across multiple AOI sizes (0.01°, 0.1°, 0.5°) for Dubai on 2024-07-15, while `/v1/env_params` returned complete data for the same area/date. THERMOS therefore:
- uses **`env_params` as the primary data source** for risk scoring, scenarios, and the operating-window analysis;
- still calls `/v1/heatmap` and renders its features when `n_cells > 0`;
- surfaces a real **"heatmap data unavailable for this area"** state when `n_cells == 0` (this is also the Phase 5 "data unavailable" failure-path demonstration).

---

## GET /v1/status/{activity_id} — poll result
- While running: `{"data":{"activity_id":"...","status":"Processing"}}`
- When done: `{"data":{"activity_id":"...","status":"Completed","result":{...}}}`

---

## Verified field-name map → risk model inputs
| Risk input | Verified field (`result.locations[].parameters`) | Type |
|---|---|---|
| heat_index | `heat_index_celsius` | float[24] |
| wet_bulb | `wet_bulb_temperature_celsius` | float[24] |
| aqi | `air_quality:idx` (colon in key) | float[24] |
| humidity | `relative_humidity_percent` | float[24] |
| temperature (input echo) | `locations[].temperature` | float |

Each array is indexed by `metadata.timestamps` (24 hourly values for `start_date`, local timezone `metadata.timezone`).

## Error responses
- **401** — missing/invalid `api-key` header: `{"error":true,"status_code":401,"details":{"message":"Missing required 'api-key' header. ..."}}`
- **422** — validation error: `{"error":true,"status_code":422,"message":"Field 'X' is required.","detail":[{"type":...,"loc":["body",...],"msg":...,"input":{...}}]}`. These responses reveal the real required fields and valid enum values.
- **500** — upstream error (plain text `Internal Server Error`). Observed for `filter_type` 1/2/4 on `env_params`.
