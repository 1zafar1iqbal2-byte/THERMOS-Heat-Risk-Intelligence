from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Text

from backend.app.database import Base, utcnow


class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False, index=True)
    anomaly_score = Column(Float, nullable=False)
    is_anomalous = Column(Integer, nullable=False, default=0)
    explanation = Column(Text, nullable=False)
    features_json = Column(Text, nullable=False)
    method = Column(String, nullable=False, default="z_score_v0.1")
    created_at = Column(DateTime, default=utcnow)
