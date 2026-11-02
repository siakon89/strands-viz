import gc

import pytest
from builders import agent, graph, swarm
from strands import tool

from strands_viz.models.events import (
    Event,
    ModelFinished,
    NodeStarted,
    ToolFinished,
    ToolStarted,
)
from strands_viz.node_hooks import NodeAgentHooks
from strands_viz.session import RunSession


@tool
def lookup(topic: str) -> str:
    """Look something up."""
    return f"facts about {topic}"


@tool
def broken(topic: str) -> str:
    """Always fails."""
    raise RuntimeError("no network")


class Recorder:
    """Hooks agents into in-memory runs. Keeps the sessions alive, as the plugin does while a run lasts."""

    def __init__(self) -> None:
        self.hooks = NodeAgentHooks()
        self.events: list[Event] = []
        self.sessions: list[RunSession] = []

    def attach(self, orchestrator) -> None:
        session = RunSession(self, "run", orchestrator)
        self.sessions.append(session)
        self.hooks.attach(session)

    def write(self, event: Event) -> None:
        self.events.append(event)

    def close(self) -> None:
        pass


def test_records_input_tool_calls_and_model_calls():
    rec = Recorder()
    researcher = agent("research", ("tool", "lookup", {"topic": "owls"}), "owls are birds", tools=[lookup])
    workflow = swarm(researcher)
    rec.attach(workflow)

    workflow("tell me about owls")

    assert [type(e) for e in rec.events] == [NodeStarted, ModelFinished, ToolStarted, ToolFinished, ModelFinished]
    started, first_model, tool_started, tool_finished, last_model = rec.events
    assert started.node_id == "research" and "owls" in started.input
    assert first_model.stop_reason == "tool_use" and first_model.error is None
    assert (tool_started.tool_name, tool_started.input) == ("lookup", {"topic": "owls"})
    assert tool_finished.tool_use_id == tool_started.tool_use_id
    assert (tool_finished.status, tool_finished.error) == ("success", None)
    assert tool_finished.duration_s is not None
    assert last_model.stop_reason == "end_turn"


def test_failed_tool_records_its_error_text():
    rec = Recorder()
    workflow = swarm(agent("a", ("tool", "broken", {"topic": "x"}), "gave up", tools=[broken]))
    rec.attach(workflow)

    workflow("go")

    (finished,) = [e for e in rec.events if isinstance(e, ToolFinished)]
    assert finished.status == "error"
    assert "no network" in finished.error


def test_model_error_is_recorded():
    rec = Recorder()
    workflow = graph(("boom", agent("boom", RuntimeError("model exploded"))))
    rec.attach(workflow)

    with pytest.raises(RuntimeError, match="model exploded"):
        workflow("go")

    errors = [e.error for e in rec.events if isinstance(e, ModelFinished) and e.error]
    assert errors and errors[0] == "RuntimeError: model exploded"


def test_nested_orchestrators_get_no_hooks():
    rec = Recorder()
    inner = agent("inner", "inner answer")
    workflow = graph("start", ("team", swarm(inner)), edges=[("start", "team")])
    rec.attach(workflow)

    workflow("go")

    assert {e.node_id for e in rec.events} == {"start"}


def test_agent_reused_under_another_node_id_is_recorded_under_the_new_one():
    rec = Recorder()
    shared = agent("shared", "first", "second")
    first_run = graph(("first_id", shared))
    rec.attach(first_run)
    first_run("go")

    second_run = graph(("second_id", shared))
    rec.attach(second_run)  # the agent already has the hooks: they are not added a second time
    second_run("go")

    assert [e.node_id for e in rec.events if isinstance(e, NodeStarted)] == ["first_id", "second_id"]


def test_agents_dropped_between_runs_are_forgotten_and_new_ones_are_hooked():
    rec = Recorder()
    rec.attach(swarm("old_a", "old_b"))
    rec.sessions.clear()  # the run is over
    gc.collect()
    assert len(rec.hooks._runs) == 0

    workflow = swarm("new")
    rec.attach(workflow)
    workflow("go")

    assert [e.node_id for e in rec.events if isinstance(e, NodeStarted)] == ["new"]


def test_agent_used_after_its_run_is_over_is_not_recorded():
    rec = Recorder()
    workflow = swarm(agent("a", ("tool", "lookup", {"topic": "owls"}), "done", tools=[lookup]))
    rec.attach(workflow)
    rec.sessions.clear()  # the run is over; the user keeps the workflow and runs it again unrecorded
    gc.collect()

    workflow("go")

    assert rec.events == []
