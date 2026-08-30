from sqlalchemy import Column, Integer, String, DateTime, Text

from backend.app.database import Base, utcnow


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    query = Column(Text, nullable=False)
    tool_calls_json = Column(Text, nullable=False)
    response = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)
