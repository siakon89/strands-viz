import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from builders import agent, graph, swarm
from pydantic import TypeAdapter
from strands import tool
from strands.hooks import BeforeNodeCallEvent, BeforeToolCallEvent
from strands.multiagent import GraphBuilder
from strands.multiagent.base import Status
from strands.plugins import MultiAgentPlugin, hook

from strands_viz import VizPlugin
from strands_viz.models.events import RunEvent
from strands_viz.storage import runs_dir

RUN_EVENT = TypeAdapter(RunEvent)


def read_run(root: Path) -> list[dict]:
    """The events of the only run file under `root`. Each line must validate as a `RunEvent`."""
    files = list(runs_dir(root).glob("*.jsonl"))
    assert len(files) == 1, files
    events = [json.loads(line) for line in files[0].read_text().splitlines()]
    for e in events:
        RUN_EVENT.validate_python(e)
    return events


def types(events: list[dict]) -> list[str]:
    return [e["type"] for e in events]


@tool
def lookup(topic: str) -> str:
    """Look something up."""
    return f"facts about {topic}"


def test_graph_pipeline(tmp_path):
    def is_long(state) -> bool:
        """Only continue when the draft is long."""
        return True

    workflow = graph(
        ("research", agent("research", ("tool", "lookup", {"topic": "owls"}), "owls are birds", tools=[lookup])),
        ("write", agent("write", "A paragraph.")),
        edges=[("research", "write", is_long)],
        entry=["research"],
        plugins=[VizPlugin(tmp_path)],
    )

    workflow("tell me about owls")
    events = read_run(tmp_path)

    assert [e["seq"] for e in events] == list(range(len(events)))
    assert types(events)[0] == "run_started" and types(events)[-1] == "run_finished"

    topology = events[0]["topology"]
    assert events[0]["pattern"] == "graph"
    assert topology["dynamic_edges"] is False
    assert {n["id"]: n["entry"] for n in topology["nodes"]} == {"research": True, "write": False}
    assert topology["nodes"][0]["model"] == "fake-model"
    (edge,) = topology["edges"]
    assert (edge["source"], edge["target"]) == ("research", "write")
    assert edge["condition"]["name"] == "is_long"
    assert edge["condition"]["doc"] == "Only continue when the draft is long."

    started = [e for e in events if e["type"] == "node_started"]
    assert [e["node_id"] for e in started] == ["research", "write"]
    assert "owls" in started[0]["input"]

    tool_started = next(e for e in events if e["type"] == "tool_started")
    assert (tool_started["node_id"], tool_started["tool_name"], tool_started["input"]) == (
        "research", "lookup", {"topic": "owls"})
    tool_finished = next(e for e in events if e["type"] == "tool_finished")
    assert tool_finished["status"] == "success" and tool_finished["duration_s"] is not None

    finished = {e["node_id"]: e for e in events if e["type"] == "node_finished"}
    assert finished["research"]["output"] == "owls are birds\n"
    assert finished["write"]["status"] == "completed"
    assert finished["write"]["usage"]["totalTokens"] > 0
    assert events[-1]["status"] == "completed"


def test_swarm_handoff(tmp_path):
    a = agent("a", ("tool", "handoff_to_agent", {"agent_name": "b", "message": "over to you"}), "handed off")
    b = agent("b", "final answer")
    workflow = swarm(a, b, plugins=[VizPlugin(tmp_path)])

    workflow("do it")
    events = read_run(tmp_path)

    assert events[0]["pattern"] == "swarm"
    assert events[0]["topology"]["dynamic_edges"] is True
    assert events[0]["topology"]["edges"] == []
    assert {n["id"] for n in events[0]["topology"]["nodes"]} == {"a", "b"}
    (handoff,) = [e for e in events if e["type"] == "handoff"]
    assert (handoff["from_node"], handoff["to_node"]) == ("a", "b")
    assert handoff["message"] == "over to you"
    assert types(events)[-1] == "run_finished"
    assert [e["node_id"] for e in events if e["type"] == "node_started"] == ["a", "b"]
    handoff_tool = next(e for e in events if e["type"] == "tool_started")
    assert (handoff_tool["node_id"], handoff_tool["tool_name"]) == ("a", "handoff_to_agent")


def test_failing_node(tmp_path):
    workflow = graph(
        ("ok", agent("ok", "fine")),
        ("boom", agent("boom", RuntimeError("model exploded"))),
        edges=[("ok", "boom")],
        entry=["ok"],
        plugins=[VizPlugin(tmp_path)],
    )

    with pytest.raises(RuntimeError, match="model exploded"):
        workflow("go")
    events = read_run(tmp_path)

    failed = next(e for e in events if e["type"] == "node_finished" and e["node_id"] == "boom")
    assert failed["status"] == "failed"
    assert "model exploded" in failed["error"]
    assert failed["output"] is None
    assert types(events)[-1] == "run_finished"
    assert events[-1]["status"] == "failed"


def test_nested_swarm_node_records_its_output(tmp_path):
    team = swarm(agent("s1", "inner answer"))
    workflow = graph("start", ("team", team), edges=[("start", "team")], entry=["start"], plugins=[VizPlugin(tmp_path)])

    workflow("go")
    events = read_run(tmp_path)

    finished = {e["node_id"]: e for e in events if e["type"] == "node_finished"}
    assert finished["team"]["status"] == "completed"
    assert "inner answer" in finished["team"]["output"]
    assert finished["team"]["usage"]["totalTokens"] > 0
    assert (events[-1]["type"], events[-1]["status"]) == ("run_finished", "completed")


def all_runs(root: Path) -> list[list[dict]]:
    """Every run file under `root`, each as its events, ordered by start time."""
    runs = [[json.loads(line) for line in f.read_text().splitlines()] for f in runs_dir(root).glob("*.jsonl")]
    for e in (e for events in runs for e in events):
        RUN_EVENT.validate_python(e)
    return sorted(runs, key=lambda events: events[0]["ts"])


def test_nested_node_gets_node_started(tmp_path):
    workflow = graph(
        "start", ("team", swarm(agent("s1", "inner answer"))), edges=[("start", "team")], plugins=[VizPlugin(tmp_path)]
    )

    workflow("go")
    events = read_run(tmp_path)

    team = [e["type"] for e in events if e.get("node_id") == "team"]
    assert team == ["node_started", "node_finished"]
    started = next(e for e in events if e["type"] == "node_started" and e["node_id"] == "team")
    assert started["input"] is None


def test_one_plugin_on_a_graph_and_its_nested_swarm(tmp_path):
    plugin = VizPlugin(tmp_path)
    inner = swarm(agent("s1", "inner answer"), plugins=[plugin])
    outer = graph("start", ("team", inner), edges=[("start", "team")], plugins=[plugin])

    outer("go")
    outer_run, inner_run = all_runs(tmp_path)

    assert (outer_run[0]["pattern"], outer_run[-1]["type"], outer_run[-1]["status"]) == ("graph", "run_finished", "completed")
    assert (inner_run[0]["pattern"], inner_run[-1]["type"], inner_run[-1]["status"]) == ("swarm", "run_finished", "completed")
    assert {e.get("node_id") for e in outer_run} - {None} == {"start", "team"}
    assert {e.get("node_id") for e in inner_run} - {None} == {"s1"}
    assert outer_run[0]["run_id"] != inner_run[0]["run_id"]


def test_one_plugin_records_each_run_of_the_same_graph_in_its_own_file(tmp_path):
    workflow = graph(("a", agent("a", "one", "two")), plugins=[VizPlugin(tmp_path)])

    workflow("first")
    workflow("second")

    first, second = all_runs(tmp_path)
    assert [e["type"] for e in first][-1] == [e["type"] for e in second][-1] == "run_finished"
    assert [e["output"] for e in second if e["type"] == "node_finished"] == ["two\n"]


def test_swarm_run_status_comes_from_completion_status(tmp_path):
    workflow = swarm(agent("a", RuntimeError("model exploded")), plugins=[VizPlugin(tmp_path)])

    workflow("go")  # a Swarm reports a failed node in its result instead of raising
    events = read_run(tmp_path)

    assert (events[-1]["type"], events[-1]["status"]) == ("run_finished", "failed")


def test_unsupported_orchestrator_is_not_recorded(tmp_path, caplog):
    class CustomOrchestrator:
        id = "custom"

    plugin = VizPlugin(tmp_path)
    other = CustomOrchestrator()

    plugin.on_run_start(SimpleNamespace(source=other))
    plugin.on_node_start(SimpleNamespace(source=other, node_id="x"))
    plugin.on_node_end(SimpleNamespace(source=other, node_id="x"))
    plugin.on_run_end(SimpleNamespace(source=other))

    assert not runs_dir(tmp_path).exists()
    assert "records Graph and Swarm only; CustomOrchestrator is not recorded" in caplog.text
    assert "failed to record" not in caplog.text  # no hook raised


def test_a_run_that_never_finished_is_closed_when_the_next_one_starts(tmp_path):
    plugin = VizPlugin(tmp_path)
    workflow = graph("a")
    start = SimpleNamespace(source=workflow)

    plugin.on_run_start(start)  # no run end follows
    plugin.on_run_start(start)

    first, second = all_runs(tmp_path)
    assert [e["type"] for e in first] == ["run_started"]
    assert [e["type"] for e in second] == ["run_started"]


def test_parallel_branches_are_all_recorded_with_unique_numbers(tmp_path):
    workflow = graph(
        "start",
        ("left", agent("left", ("tool", "lookup", {"topic": "l"}), "left done", tools=[lookup])),
        ("right", agent("right", ("tool", "lookup", {"topic": "r"}), "right done", tools=[lookup])),
        "join",
        edges=[("start", "left"), ("start", "right"), ("left", "join"), ("right", "join")],
        plugins=[VizPlugin(tmp_path)],
    )

    workflow("go")
    events = read_run(tmp_path)

    assert [e["seq"] for e in events] == list(range(len(events)))
    for node in ("start", "left", "right", "join"):
        node_types = [e["type"] for e in events if e.get("node_id") == node]
        assert node_types[0] == "node_started" and node_types[-1] == "node_finished", node
    for node in ("left", "right"):
        tools = [e["type"] for e in events if e.get("node_id") == node and e["type"].startswith("tool_")]
        assert tools == ["tool_started", "tool_finished"], node
    assert events[-1]["status"] == "completed"


def test_a_node_revisited_in_a_cycle_is_recorded_each_time(tmp_path):
    b = GraphBuilder()
    b.add_node(agent("a"), "a")
    b.add_node(agent("b"), "b")
    b.add_edge("a", "b")
    b.add_edge("b", "a", condition=lambda state: len(state.execution_order) < 3)
    b.set_entry_point("a")
    b.reset_on_revisit(True)
    b.set_max_node_executions(10)
    b.set_plugins([VizPlugin(tmp_path)])

    b.build()("go")
    events = read_run(tmp_path)

    finished = [e["node_id"] for e in events if e["type"] == "node_finished"]
    started = [e["node_id"] for e in events if e["type"] == "node_started"]
    assert finished == started == ["a", "b", "a", "b"]
    assert events[-1]["status"] == "completed"


def test_swarm_multi_hop_handoffs_record_each_message(tmp_path):
    a = agent("a", ("tool", "handoff_to_agent", {"agent_name": "b", "message": "to b"}), "x", "final")
    b = agent("b", ("tool", "handoff_to_agent", {"agent_name": "a", "message": "back to a"}), "y")
    workflow = swarm(a, b, plugins=[VizPlugin(tmp_path)])

    workflow("go")
    events = read_run(tmp_path)

    handoffs = [(e["from_node"], e["to_node"], e["message"]) for e in events if e["type"] == "handoff"]
    assert handoffs == [("a", "b", "to b"), ("b", "a", "back to a")]
    assert [e["node_id"] for e in events if e["type"] == "node_started"] == ["a", "b", "a"]
    assert [e["node_id"] for e in events if e["type"] == "node_finished"] == ["a", "b", "a"]
    assert events[-1]["status"] == "completed"


class CancelBefore(MultiAgentPlugin):
    """Cancels `node_id` before it runs."""

    name = "cancel-before"

    def __init__(self, node_id: str) -> None:
        super().__init__()
        self.node_id = node_id

    @hook
    def before(self, event: BeforeNodeCallEvent) -> None:
        if event.node_id == self.node_id:
            event.cancel_node = "blocked"


@pytest.mark.parametrize(
    "build",
    [
        lambda plugins: graph("a", "b", edges=[("a", "b")], plugins=plugins),
        lambda plugins: swarm(
            agent("a", ("tool", "handoff_to_agent", {"agent_name": "b", "message": "to b"}), "x"),
            agent("b", "done"),
            plugins=plugins,
        ),
    ],
    ids=["graph", "swarm"],
)
def test_cancelled_node_is_started_and_finished_as_failed(tmp_path, caplog, build):
    workflow = build([VizPlugin(tmp_path), CancelBefore("b")])

    try:
        workflow("go")
    except RuntimeError as error:  # a Graph raises the cancel message; a Swarm reports it as failed
        assert str(error) == "blocked"
    events = read_run(tmp_path)

    b = [(e["type"], e.get("status")) for e in events if e.get("node_id") == "b"]
    assert b == [("node_started", None), ("node_finished", "failed")]
    assert events[-1]["status"] == "failed"
    assert "strands-viz:" not in caplog.text  # no hook failed


def test_a_new_plugin_per_run_hooks_a_kept_agent_only_once(tmp_path):
    kept = agent("a")
    for _ in range(3):
        graph(("a", kept), plugins=[VizPlugin(tmp_path)])("go")

    assert len(kept.hooks._registered_callbacks[BeforeToolCallEvent]) == 1
    assert len(all_runs(tmp_path)) == 3


def test_run_file_starts_with_run_started_even_if_hooking_the_agents_fails(tmp_path, monkeypatch):
    def broken_attach(session):
        raise RuntimeError("cannot hook")

    monkeypatch.setattr(VizPlugin._node_hooks, "attach", broken_attach)
    graph("a", plugins=[VizPlugin(tmp_path)])("go")

    events = read_run(tmp_path)
    assert events[0]["type"] == "run_started"
    assert events[-1]["type"] == "run_finished"


class AskBefore(MultiAgentPlugin):
    """Interrupts the run before `node_id` runs, asking for approval."""

    name = "ask-before"

    def __init__(self, node_id: str) -> None:
        super().__init__()
        self.node_id = node_id

    @hook
    def before(self, event: BeforeNodeCallEvent) -> None:
        if event.node_id == self.node_id:
            event.interrupt("approve", reason="needs approval")


@pytest.mark.parametrize(
    "build",
    [
        lambda plugins: graph("a", "b", edges=[("a", "b")], plugins=plugins),
        lambda plugins: swarm(
            agent("a", ("tool", "handoff_to_agent", {"agent_name": "b", "message": "to b"}), "x"),
            agent("b", "done"),
            plugins=plugins,
        ),
    ],
    ids=["graph", "swarm"],
)
def test_interrupted_run_and_its_resume_are_recorded_as_two_runs(tmp_path, build):
    workflow = build([VizPlugin(tmp_path), AskBefore("b")])

    result = workflow("go")
    assert result.status == Status.INTERRUPTED
    workflow([{"interruptResponse": {"interruptId": i.id, "response": "yes"}} for i in result.interrupts])

    interrupted, resumed = all_runs(tmp_path)
    assert interrupted[-1]["status"] == "interrupted"
    assert "b" not in {e.get("node_id") for e in interrupted}
    assert [e["node_id"] for e in resumed if e["type"] == "node_finished"] == ["b"]
    assert resumed[-1]["status"] == "completed"


def test_plugin_cuts_long_node_output(tmp_path):
    workflow = graph(("a", agent("a", "x" * 50)), plugins=[VizPlugin(tmp_path, max_chars=10)])

    workflow("go")

    (finished,) = [e for e in read_run(tmp_path) if e["type"] == "node_finished"]
    assert finished["output"] == "x" * 10 + "... [truncated 41 chars]"  # 50 x and a newline
