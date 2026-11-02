import time

from strands_viz.serve.errors import RunNotFoundError
from strands_viz.serve.models.events import (
    NodeFinished,
    NodeStarted,
    RunEvent,
    RunFinished,
    RunStarted,
    Usage,
)
from strands_viz.serve.models.topology import Topology, TopologyNode
from strands_viz.serve.repository.run_repository import RunCursor, RunRepository


def run_started(run_id, ts=1.0, nodes=("a", "b"), pattern="graph") -> RunStarted:
    topology = Topology(
        nodes=[TopologyNode(id=n, type="agent", model=None, entry=i == 0) for i, n in enumerate(nodes)],
        edges=[],
        dynamic_edges=pattern == "swarm",
    )
    return RunStarted(
        v=1, run_id=run_id, seq=0, ts=ts, type="run_started", pattern=pattern, orchestrator_id=None, topology=topology
    )


def node_started(run_id, node_id, seq, ts=2.0) -> NodeStarted:
    return NodeStarted(v=1, run_id=run_id, seq=seq, ts=ts, type="node_started", node_id=node_id, input=None)


def node_finished(run_id, node_id, seq, ts=3.0) -> NodeFinished:
    return NodeFinished(
        v=1, run_id=run_id, seq=seq, ts=ts, type="node_finished", node_id=node_id,
        status="completed", duration_ms=1, usage=Usage(), output="done", error=None,
    )  # fmt: skip


def run_finished(run_id, seq, ts=6.0, status="completed", duration_ms=5000, total_tokens=42) -> RunFinished:
    return RunFinished(
        v=1, run_id=run_id, seq=seq, ts=ts, type="run_finished", status=status,
        duration_ms=duration_ms, usage=Usage(totalTokens=total_tokens),
    )  # fmt: skip


def run_events(run_id, ts=1.0, nodes=("a", "b"), pattern="graph", finish=True) -> list[RunEvent]:
    """`run_started` at `ts`, a node start and finish per node, and `run_finished` at `ts + 5` unless `finish` is False."""
    events: list[RunEvent] = [run_started(run_id, ts, nodes, pattern)]
    for node in nodes:
        events.append(node_started(run_id, node, len(events), ts + 1))
        events.append(node_finished(run_id, node, len(events), ts + 2))
    if finish:
        events.append(run_finished(run_id, len(events), ts + 5))
    return events


class InMemoryCursor(RunCursor):
    def __init__(self, items: list) -> None:
        self._items = items
        self._next = 0

    def poll(self) -> list[RunEvent]:
        events = []
        while self._next < len(self._items):
            item = self._items[self._next]
            if isinstance(item, Exception):
                if events:
                    break
                raise item
            events.append(item)
            self._next += 1
        return events


class InMemoryRepository(RunRepository):
    """Runs in a dict. A run's items are events, or an exception to raise where a bad line would be.

    Attributes:
        unreadable: Run ids whose file cannot be read: asking for them raises `PermissionError`.
        ghosts: Run ids that are listed but have no run, as when a file is deleted after it was listed.
    """

    def __init__(self, location="memory") -> None:
        self.location = location
        self.runs: dict[str, list] = {}
        self.modified: dict[str, float] = {}
        self.unreadable: set[str] = set()
        self.ghosts: list[str] = []

    def add(self, run_id, items, modified_at=None) -> None:
        self.runs[run_id] = list(items)
        self.modified[run_id] = time.time() if modified_at is None else modified_at

    def _items(self, run_id) -> list:
        if run_id not in self.runs:
            raise RunNotFoundError(f"Run not found: {run_id}")
        if run_id in self.unreadable:
            raise PermissionError(13, "Permission denied", f"{run_id}.jsonl")
        return self.runs[run_id]

    @staticmethod
    def _event(item) -> RunEvent:
        if isinstance(item, Exception):
            raise item
        return item

    def run_ids(self) -> list[str]:
        return [*self.runs, *self.ghosts]

    def first_event(self, run_id) -> RunEvent | None:
        items = self._items(run_id)
        return self._event(items[0]) if items else None

    def last_event(self, run_id) -> RunEvent | None:
        items = self._items(run_id)
        return self._event(items[-1]) if items else None

    def events(self, run_id) -> list[RunEvent]:
        return [self._event(item) for item in self._items(run_id)]

    def modified_at(self, run_id) -> float:
        self._items(run_id)
        return self.modified[run_id]

    def cursor(self, run_id) -> RunCursor:
        return InMemoryCursor(self._items(run_id))
