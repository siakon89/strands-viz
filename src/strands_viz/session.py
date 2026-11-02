from typing import Protocol

from strands.multiagent import Swarm
from strands.multiagent.graph import Graph

from .models.events import Event, NodeFinished, NodeStarted


class EventSink(Protocol):
    """Where a run's events go. `RunWriter` is the file implementation."""

    def write(self, event: Event) -> None: ...

    def close(self) -> None: ...


class RunSession:
    """One recorded run of one orchestrator.

    Args:
        sink: Where the run's events go.
        run_id: The run's id, stamped on every event.
        orchestrator: The Graph or Swarm being run.

    Attributes:
        last_node: The node that started last. A Swarm handoff is a change of this node.
        running: The nodes that have a `node_started` and no `node_finished` yet.
    """

    def __init__(self, sink: EventSink, run_id: str, orchestrator: Graph | Swarm) -> None:
        self.run_id = run_id
        self.orchestrator = orchestrator
        self.last_node: str | None = None
        self.running: set[str] = set()
        self._sink = sink

    def emit(self, event: Event) -> None:
        """Stamp the event with this run's id, send it to the sink and keep `running` up to date."""
        event.run_id = self.run_id
        self._sink.write(event)
        if isinstance(event, NodeStarted):
            self.running.add(event.node_id)
        elif isinstance(event, NodeFinished):
            self.running.discard(event.node_id)

    def close(self) -> None:
        """Close the sink. Later events are dropped."""
        self._sink.close()
