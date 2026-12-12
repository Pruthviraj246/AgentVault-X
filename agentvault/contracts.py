"""Read models exposed by the API. Diagnostic payloads keep their original evidence."""

from typing import Any, Literal

from pydantic import BaseModel


class AgentRecord(BaseModel):
    id: str
    name: str
    role: str
    description: str
    instructions: str
    provider: str
    model: str
    temperature: float
    output_limit: int
    status: str
    created: str
    updated: str


class ToolRecord(BaseModel):
    name: str
    enabled: bool
    arguments: dict
    result: dict
    example: dict
    resources: list[str]
    side_effect: str
    description: str


class PermissionRecord(BaseModel):
    agent: str
    tool: str
    scope: list[str]
    updated: str


class SessionRecord(BaseModel):
    id: str
    agent: str | None
    workflow: str | None
    title: str
    created: str


class WorkflowRecord(BaseModel):
    id: str
    name: str
    entry: str
    edges: list[list[str]]
    ceiling: dict[str, list[str]]


class RunRecord(BaseModel):
    id: str
    root: str
    parent: str | None
    session: str
    agent: str
    workflow: str | None
    mode: Literal["LIVE", "OFFLINE_TEST"]
    provider: str
    model: str
    status: str
    created: str
    finished: str | None
    task: str
    reason: str
    answer: str
    ms: float | None
    request_key: str | None
    snapshot: str


class ActivityRecord(BaseModel):
    id: str
    created: str
    kind: str
    reason: str
    run: str | None
    agent: str | None
    severity: str


class AlertRecord(BaseModel):
    id: str
    event: str
    category: str
    severity: str
    reason: str
    status: str
    note: str
    updated: str
    run: str | None = None
    agent: str | None = None


class ModelRecord(BaseModel):
    id: str
    tools: Literal["supported", "unsupported", "unknown"]


class PublicProvider(BaseModel):
    name: str
    configured: bool
    default_model: str


class TurnRecord(BaseModel):
    seq: int
    session: str
    agent: str
    run: str
    body: list[dict[str, Any]]
    created: str


class BatchSummary(BaseModel):
    id: str
    config: str
    status: str
    created: str


class CaseResult(BaseModel):
    id: str
    batch: str
    case_id: str
    trial: int
    run: str | None
    status: str
    expected: str
    actual: dict
    created: str


class BatchRecord(BaseModel):
    id: str
    config: dict
    status: str
    created: str
    results: list[CaseResult]
    metrics: dict[str, float | int | None]
