import time
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from .topology import Topology

SCHEMA_VERSION = 1

# Strands' `Status` values, recorded as Strands reports them. Normally completed, failed or interrupted.
Status = Literal["pending", "dispatched", "executing", "completed", "failed", "interrupted"]


class Usage(BaseModel):
    """Token counts. Strands' usage has more keys (cache tokens); only these three are recorded."""

    model_config = ConfigDict(extra="forbid")

    inputTokens: int = 0
    outputTokens: int = 0
    totalTokens: int = 0


class Event(BaseModel):
    """Fields every event has. Each event is one JSON line of a run file (schema version `v`).

    A run file starts with `run_started` and, when the run ends normally, ends with `run_finished`.
    `run_id` is set by `RunSession`; `seq` and `ts` by `RunWriter`, which refuses an event that did
    not go through the run's session. Unknown fields are rejected, and so is a line with an empty
    `run_id`.
    """

    model_config = ConfigDict(extra="forbid")

    v: int = SCHEMA_VERSION
    run_id: str = Field(default="", min_length=1)  # the default is a placeholder until RunSession stamps it
    seq: int = Field(default=0, ge=0)  # position in the run file: 0, 1, 2, ...
    ts: float = Field(default_factory=time.time)  # unix seconds; when the event was written


class RunStarted(Event):
    type: Literal["run_started"] = "run_started"
    pattern: Literal["graph", "swarm"]
    orchestrator_id: str | None
    topology: Topology


class NodeStarted(Event):
    type: Literal["node_started"] = "node_started"
    node_id: str
    input: str | None  # text of the last message the node's agent is invoked with


class ToolStarted(Event):
    type: Literal["tool_started"] = "tool_started"
    node_id: str
    tool_use_id: str
    tool_name: str
    input: Any  # the tool's arguments, as the model sent them


class ToolFinished(Event):
    type: Literal["tool_finished"] = "tool_finished"
    node_id: str
    tool_use_id: str
    tool_name: str
    status: Literal["success", "error"]
    duration_s: float | None
    error: str | None


class ModelFinished(Event):
    type: Literal["model_finished"] = "model_finished"
    node_id: str
    stop_reason: str | None
    error: str | None  # "ExceptionType: message" when the model call raised


class NodeFinished(Event):
    type: Literal["node_finished"] = "node_finished"
    node_id: str
    status: Status
    duration_ms: int
    usage: Usage
    output: str | None  # the node's text; None when it failed
    error: str | None  # "ExceptionType: message" when it failed


class Handoff(Event):
    """Swarm only: the running agent changed. Swarm has no handoff hook, so this is inferred."""

    type: Literal["handoff"] = "handoff"
    from_node: str
    to_node: str
    message: str | None  # what the previous agent passed on


class RunFinished(Event):
    type: Literal["run_finished"] = "run_finished"
    status: Status
    duration_ms: int
    usage: Usage


RunEvent = Annotated[
    RunStarted | NodeStarted | ToolStarted | ToolFinished | ModelFinished | NodeFinished | Handoff | RunFinished,
    Field(discriminator="type"),
]
