from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text

from backend.app.database import Base, utcnow


class Scenario(Base):
    __tablename__ = "scenarios"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False, index=True)
    type = Column(String, nullable=False)
    params_json = Column(Text, nullable=False)
    predicted_risk = Column(Float, nullable=False)
    risk_delta = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)
