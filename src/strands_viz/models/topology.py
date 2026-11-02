from typing import Literal

from pydantic import BaseModel, ConfigDict


class EdgeCondition(BaseModel):
    """A Graph edge condition is Python code, so it is recorded as written, not as a rule."""

    model_config = ConfigDict(extra="forbid")

    name: str
    doc: str | None
    source: str | None


class TopologyNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: Literal["agent", "graph", "swarm"]
    model: str | None
    entry: bool


class TopologyEdge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str
    target: str
    condition: EdgeCondition | None


class Topology(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nodes: list[TopologyNode]
    edges: list[TopologyEdge]
    dynamic_edges: bool  # true for Swarm: edges only appear as `handoff` events
