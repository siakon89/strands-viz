from weakref import WeakKeyDictionary, ref

from strands import Agent
from strands.hooks import (
    AfterModelCallEvent,
    AfterToolCallEvent,
    BeforeInvocationEvent,
    BeforeToolCallEvent,
)

from .guard import safe
from .models.events import ModelFinished, NodeStarted, ToolFinished, ToolStarted
from .session import RunSession


class NodeAgentHooks:
    """Records what happens inside each agent node: its input, its tool calls and its model calls.

    Nested Graph/Swarm nodes are not agents and get no hooks; only their node-level events are recorded.
    """

    def __init__(self) -> None:
        # Each hooked agent, the run it takes part in and its node id there. All weak: the session
        # holds the orchestrator, which holds the agent, so a strong reference would keep both alive
        # forever. An agent the user drops is forgotten, and a new agent never inherits its entry;
        # once a run is over, its agents' events are no longer recorded.
        self._runs: WeakKeyDictionary[Agent, tuple[ref[RunSession], str]] = WeakKeyDictionary()

    def attach(self, session: RunSession) -> None:
        """Record the agent nodes of the session's orchestrator into that session. Called at every run start.

        Not at plugin init: Swarm runs plugin init before it has created its nodes. An agent is
        hooked once, however many runs it takes part in; its run and node id are updated on every
        call, so an agent reused under another id, or in another orchestrator, is recorded there.

        Args:
            session: The run that is starting.
        """
        for node_id, node in session.orchestrator.nodes.items():
            agent = node.executor
            if not isinstance(agent, Agent):
                continue
            if agent not in self._runs:
                agent.add_hook(self._on_invocation, BeforeInvocationEvent)
                agent.add_hook(self._on_tool_start, BeforeToolCallEvent)
                agent.add_hook(self._on_tool_end, AfterToolCallEvent)
                agent.add_hook(self._on_model_end, AfterModelCallEvent)
            self._runs[agent] = (ref(session), node_id)

    @safe
    def _on_invocation(self, event: BeforeInvocationEvent) -> None:
        """Record `NodeStarted`. The node's input is the text of the last message it is invoked with."""
        blocks = event.messages[-1]["content"] if event.messages else []
        text = "\n".join(block["text"] for block in blocks if "text" in block)
        session_ref, node_id = self._runs[event.agent]
        session = session_ref()
        if session is None:
            return
        session.emit(NodeStarted(node_id=node_id, input=text or None))

    @safe
    def _on_tool_start(self, event: BeforeToolCallEvent) -> None:
        """Record `ToolStarted` with the arguments the model sent."""
        tool_use = event.tool_use
        session_ref, node_id = self._runs[event.agent]
        session = session_ref()
        if session is None:
            return
        session.emit(
            ToolStarted(
                node_id=node_id,
                tool_use_id=tool_use["toolUseId"],
                tool_name=tool_use["name"],
                input=tool_use["input"],
            )
        )

    @safe
    def _on_tool_end(self, event: AfterToolCallEvent) -> None:
        """Record `ToolFinished`. Its error is the cancel message, or the text of an error result."""
        tool_use = event.tool_use
        result = event.result
        error = event.cancel_message or (
            "\n".join(c.get("text", "") for c in result["content"]) if result["status"] == "error" else None
        )
        session_ref, node_id = self._runs[event.agent]
        session = session_ref()
        if session is None:
            return
        session.emit(
            ToolFinished(
                node_id=node_id,
                tool_use_id=tool_use["toolUseId"],
                tool_name=tool_use["name"],
                status=result["status"],
                duration_s=event.duration,
                error=error or None,
            )
        )

    @safe
    def _on_model_end(self, event: AfterModelCallEvent) -> None:
        """Record `ModelFinished`: why the model stopped, or the exception it raised."""
        stop = event.stop_response
        session_ref, node_id = self._runs[event.agent]
        session = session_ref()
        if session is None:
            return
        session.emit(
            ModelFinished(
                node_id=node_id,
                stop_reason=stop.stop_reason if stop else None,
                error=f"{type(event.exception).__name__}: {event.exception}" if event.exception else None,
            )
        )
