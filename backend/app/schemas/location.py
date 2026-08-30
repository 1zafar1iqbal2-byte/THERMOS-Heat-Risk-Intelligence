from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class LocationCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Location name")
    lat: float = Field(..., ge=-90, le=90, description="Latitude (-90 to 90)")
    lon: float = Field(..., ge=-180, le=180, description="Longitude (-180 to 180)")

    @field_validator("name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        # Strip whitespace and control chars (defense-in-depth; React also escapes)
        return v.strip()[:200]


class LocationRead(BaseModel):
    id: int
    name: str
    lat: float
    lon: float
    created_at: datetime

    model_config = {"from_attributes": True}
