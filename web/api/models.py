"""Pydantic response models — source of truth for the OpenAPI schema."""
from pydantic import BaseModel


class LeadRow(BaseModel):
    email: str
    name: str
    state: str
    unit_preference: str
    income_verified: str
    last_updated: str
    last_email_id: str


class ThreadMessage(BaseModel):
    role: str   # "user" | "assistant"
    content: str


class LeadDetail(LeadRow):
    thread: list[ThreadMessage]


class StateUpdateRequest(BaseModel):
    state: str


class LogsResponse(BaseModel):
    lines: list[str]
