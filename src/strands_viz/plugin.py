import logging
import os

from strands import Agent
from strands.hooks import (
    AfterMultiAgentInvocationEvent,
    AfterNodeCallEvent,
    BeforeMultiAgentInvocationEvent,
    BeforeNodeCallEvent,
)
from strands.multiagent import MultiAgentBase, Swarm
from strands.multiagent.graph import Graph
from strands.plugins import MultiAgentPlugin, hook

from .guard import safe
from .models.events import (
    Handoff,
    NodeFinished,
    NodeStarted,
    RunFinished,
    RunStarted,
    Usage,
)
from .node_hooks import NodeAgentHooks
from .session import RunSession
from .topology import extract_topology
from .writer import RunWriter

logger = logging.getLogger(__name__)


class VizPlugin(MultiAgentPlugin):
    """Records each run of a Graph or Swarm as a JSONL run file. Usage: `Graph(..., plugins=[VizPlugin()])`.

    One instance can be attached to several orchestrators, nested ones included; each run gets its
    own file. An orchestrator records one run at a time, like Strands runs it. An agent is recorded
    in the run that last started with it, so one agent shared by two orchestrators running at the
    same time is recorded in only one of them. A failure inside the recorder is logged and never
    breaks the workflow.

    Args:
        root: The project folder, or its `.strands-viz` folder. None means $STRANDS_VIZ_DIR, else
            ./.strands-viz. See `storage.runs_dir`.
        max_chars: The longest a text value may be in the run file (a node's input or output, a
            tool argument, an error); longer text is cut with a "... [truncated N chars]" marker.
            None keeps everything.
    """

    name = "strands-viz"
    # Shared by every instance: an agent is hooked once, however many plugins record it.
    _node_hooks = NodeAgentHooks()

    def __init__(self, root: str | os.PathLike | None = None, max_chars: int | None = 20_000) -> None:
        super().__init__()
        self._root = root
        self._max_chars = max_chars
        self._sessions: dict[MultiAgentBase, RunSession] = {} 

    @hook
    @safe
    def on_run_start(self, event: BeforeMultiAgentInvocationEvent) -> None:
        """Open the run file, hook the agent nodes and record `RunStarted` with the topology.

        Anything but a Graph or a Swarm is logged and not recorded.
        """
        orchestrator = event.source
        unfinished = self._sessions.pop(orchestrator, None)
        if unfinished is not None:
            unfinished.close()
        if not isinstance(orchestrator, (Graph, Swarm)):
            logger.warning("strands-viz records Graph and Swarm only; %s is not recorded", type(orchestrator).__name__)
            return
        topology = extract_topology(orchestrator)
        writer = RunWriter(self._root, max_chars=self._max_chars)
        session = RunSession(writer, writer.run_id, orchestrator)
        self._sessions[orchestrator] = session
        session.emit(
            RunStarted(
                pattern="swarm" if isinstance(orchestrator, Swarm) else "graph",
                orchestrator_id=orchestrator.id,
                topology=topology,
            )
        )
        self._node_hooks.attach(session)

    @hook
    @safe
    def on_node_start(self, event: BeforeNodeCallEvent) -> None:
        """Record a Swarm `Handoff`, and `NodeStarted` for a nested Graph/Swarm node.

        Swarm picks the next agent at run time and has no handoff hook: a change of node is the
        handoff. An agent node's `NodeStarted` comes from its own hook, with its input.
        """
        session = self._sessions.get(event.source)
        if session is None:
            return
        orchestrator = session.orchestrator
        if isinstance(orchestrator, Swarm) and session.last_node and session.last_node != event.node_id:
            session.emit(
                Handoff(from_node=session.last_node, to_node=event.node_id, message=orchestrator.state.handoff_message)
            )
        if not isinstance(orchestrator.nodes[event.node_id].executor, Agent):
            session.emit(NodeStarted(node_id=event.node_id, input=None))
        session.last_node = event.node_id

    @hook
    @safe
    def on_node_end(self, event: AfterNodeCallEvent) -> None:
        """Record `NodeFinished` from the node's result. Strands stores it before it fires this hook.

        A node cancelled by another hook (`BeforeNodeCallEvent.cancel_node`) never ran: it gets the
        `NodeStarted` it missed, and a Swarm, which stores no result for it, a failed `NodeFinished`.
        """
        session = self._sessions.get(event.source)
        if session is None:
            return
        if event.node_id not in session.running:
            session.emit(NodeStarted(node_id=event.node_id, input=None))
        result = session.orchestrator.state.results.get(event.node_id)
        if result is None:
            session.emit(
                NodeFinished(
                    node_id=event.node_id,
                    status="failed",
                    duration_ms=0,
                    usage=Usage(),
                    output=None,
                    error="cancelled before it ran",
                )
            )
            return
        failed = isinstance(result.result, Exception)
        session.emit(
            NodeFinished(
                node_id=event.node_id,
                status=result.status.value,
                duration_ms=result.execution_time,
                usage=Usage(
                    inputTokens=result.accumulated_usage["inputTokens"],
                    outputTokens=result.accumulated_usage["outputTokens"],
                    totalTokens=result.accumulated_usage["totalTokens"],
                ),
                output=None if failed else str(result.result),
                error=f"{type(result.result).__name__}: {result.result}" if failed else None,
            )
        )

    @hook
    @safe
    def on_run_end(self, event: AfterMultiAgentInvocationEvent) -> None:
        """Record `RunFinished` and close the run file. Strands sets the final status before it fires this hook."""
        session = self._sessions.pop(event.source, None)
        if session is None:
            return
        orchestrator = session.orchestrator
        status = orchestrator.state.completion_status if isinstance(orchestrator, Swarm) else orchestrator.state.status
        session.emit(
            RunFinished(
                status=status.value,
                duration_ms=orchestrator.state.execution_time,
                usage=Usage(
                    inputTokens=orchestrator.state.accumulated_usage["inputTokens"],
                    outputTokens=orchestrator.state.accumulated_usage["outputTokens"],
                    totalTokens=orchestrator.state.accumulated_usage["totalTokens"],
                ),
            )
        )
        session.close()
