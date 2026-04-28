from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)


class AskResponse(BaseModel):
    query: str
    result: list[dict[str, Any]]
    explanation: str
    latency_ms: int
    retries: int
    tables: list[str]


class ErrorResponse(BaseModel):
    detail: str
