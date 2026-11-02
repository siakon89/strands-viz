from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .topology import Topology

Status = Literal["pending", "dispatched", "executing", "completed", "failed", "interrupted"]


class Usage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inputTokens: int = 0
    outputTokens: int = 0
    totalTokens: int = 0


class Event(BaseModel):
    """Fields every line of a run file has, as the viewer reads them.

    A field the viewer does not know, a missing field or a `v` other than 1 makes the line invalid.
    """

    model_config = ConfigDict(extra="forbid")

    v: int = Field(ge=1, le=1)
    run_id: str = Field(min_length=1)
    seq: int = Field(ge=0)
    ts: float


class RunStarted(Event):
    type: Literal["run_started"]
    pattern: Literal["graph", "swarm"]
    orchestrator_id: str | None
    topology: Topology


class NodeStarted(Event):
    type: Literal["node_started"]
    node_id: str
    input: str | None


class ToolStarted(Event):
    type: Literal["tool_started"]
    node_id: str
    tool_use_id: str
    tool_name: str
    input: Any


class ToolFinished(Event):
    type: Literal["tool_finished"]
    node_id: str
    tool_use_id: str
    tool_name: str
    status: Literal["success", "error"]
    duration_s: float | None
    error: str | None


class ModelFinished(Event):
    type: Literal["model_finished"]
    node_id: str
    stop_reason: str | None
    error: str | None


class NodeFinished(Event):
    type: Literal["node_finished"]
    node_id: str
    status: Status
    duration_ms: int
    usage: Usage
    output: str | None
    error: str | None


class Handoff(Event):
    type: Literal["handoff"]
    from_node: str
    to_node: str
    message: str | None


class RunFinished(Event):
    type: Literal["run_finished"]
    status: Status
    duration_ms: int
    usage: Usage


RunEvent = Annotated[
    RunStarted | NodeStarted | ToolStarted | ToolFinished | ModelFinished | NodeFinished | Handoff | RunFinished,
    Field(discriminator="type"),
]
