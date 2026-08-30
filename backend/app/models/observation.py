from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, Text

from backend.app.database import Base, utcnow


class Observation(Base):
    __tablename__ = "observations"

    id = Column(Integer, primary_key=True, index=True)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=False, index=True)
    raw_json = Column(Text, nullable=False)
    temperature = Column(Float, nullable=True)
    heat_index = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    aqi = Column(Float, nullable=True)
    source_timestamp = Column(DateTime, nullable=True)
    fetched_at = Column(DateTime, default=utcnow)
