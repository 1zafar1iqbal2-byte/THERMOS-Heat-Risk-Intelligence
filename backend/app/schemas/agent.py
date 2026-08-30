from datetime import datetime

from pydantic import BaseModel


class ToolCallRecord(BaseModel):
    tool: str
    arguments: dict
    result_summary: str
    result: dict | None = None


class AgentQuery(BaseModel):
    query: str
    location_id: int | None = None


class AgentResponse(BaseModel):
    run_id: int
    query: str
    tool_calls: list[ToolCallRecord]
    response: str
    mode: str
    created_at: datetime
