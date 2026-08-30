from sqlalchemy import Column, Integer, String, Float, DateTime

from backend.app.database import Base, utcnow


class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)
