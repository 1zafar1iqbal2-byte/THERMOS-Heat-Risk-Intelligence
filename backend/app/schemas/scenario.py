from datetime import datetime

from pydantic import BaseModel


class ScenarioCreate(BaseModel):
    type: str
    params: dict = {}


class ScenarioRead(BaseModel):
    id: int
    location_id: int
    type: str
    params: dict
    predicted_risk: float
    risk_delta: float
    explanation: str = ""
    created_at: datetime
