from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text

from backend.app.database import Base, utcnow


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False, index=True)
    risk_score = Column(Float, nullable=False)
    risk_class = Column(String, nullable=False)
    drivers_json = Column(Text, nullable=False)
    method = Column(String, nullable=False, default="rule_v0.1")
    created_at = Column(DateTime, default=utcnow)
