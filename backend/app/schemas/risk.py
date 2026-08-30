from datetime import datetime

from pydantic import BaseModel


class RiskDriver(BaseModel):
    name: str
    raw_value: float | None
    normalized: float
    weight: float
    contribution: float


class RiskDrivers(BaseModel):
    heat_index: RiskDriver
    wet_bulb: RiskDriver
    aqi: RiskDriver
    exceedance: RiskDriver
    weights_sum: float
    exceedance_triggered: bool


class RiskAssessmentRead(BaseModel):
    id: int
    location_id: int
    risk_score: float
    risk_class: str
    drivers: RiskDrivers
    method: str
    created_at: datetime
