from typing import Literal

from pydantic import BaseModel, ConfigDict

from .events import RunEvent, Status

RunStatus = Status | Literal["running", "incomplete"]


class RunSummary(BaseModel):
    """One line of the run list.

    `status` is the status of `run_finished` when the run has one. Without it the run is `running`,
    or `incomplete` when its file has not been written to for longer than the repository's `stale_after`.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: str  # the run file's name without `.jsonl`
    pattern: Literal["graph", "swarm"]
    status: RunStatus
    started_at: float
    ended_at: float | None
    duration_ms: int | None
    node_count: int
    total_tokens: int | None


class RunDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: RunSummary
    events: list[RunEvent]
