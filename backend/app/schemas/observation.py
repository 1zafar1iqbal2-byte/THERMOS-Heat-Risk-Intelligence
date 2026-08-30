from datetime import datetime

from pydantic import BaseModel


class HourlySeries(BaseModel):
    timestamps: list[str] = []
    heat_index: list[float] = []
    wet_bulb: list[float] = []
    aqi: list[float] = []
    humidity: list[float] = []


class ObservationNormalized(BaseModel):
    """In-memory normalized observation (before DB insert / used by scorer + simulator)."""
    temperature: float | None = None
    heat_index: float | None = None
    humidity: float | None = None
    wet_bulb: float | None = None
    aqi: float | None = None
    source: str = "fortyguard"
    source_timestamp: datetime | None = None
    data_status: str = "ok"
    representative_hour: int | None = None
    series: HourlySeries | None = None
    raw_json: dict = {}


class ObservationRead(BaseModel):
    """API response for a stored observation. raw_json stays in the DB for audit;
    display fields (wet_bulb, series, source, ...) are derived from it by the route."""
    id: int
    location_id: int
    temperature: float | None = None
    heat_index: float | None = None
    humidity: float | None = None
    aqi: float | None = None
    source_timestamp: datetime | None = None
    fetched_at: datetime
    wet_bulb: float | None = None
    source: str = "fortyguard"
    data_status: str = "ok"
    representative_hour: int | None = None
    series: HourlySeries | None = None
