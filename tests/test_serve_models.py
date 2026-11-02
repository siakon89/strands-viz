import pytest
from pydantic import TypeAdapter, ValidationError

from strands_viz.serve.models.events import NodeFinished, RunEvent, ToolFinished, Usage
from strands_viz.serve.models.topology import TopologyNode

RUN_EVENT = TypeAdapter(RunEvent)
FINISHED = {
    "v": 1,
    "run_id": "r",
    "seq": 3,
    "ts": 1.5,
    "type": "node_finished",
    "node_id": "a",
    "status": "completed",
    "duration_ms": 5,
    "usage": {},
    "output": "x",
    "error": None,
}


def test_a_line_is_parsed_as_the_event_its_type_names():
    event = RUN_EVENT.validate_python(FINISHED)

    assert isinstance(event, NodeFinished)
    assert event.usage == Usage()


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"type": "node_cancelled"}, "type"),
        ({"status": "done"}, "status"),
        ({"duration_ms": "fast"}, "duration_ms"),
        ({"usage": {"totalTokens": "many"}}, "totalTokens"),
        ({"run_id": ""}, "run_id"),
        ({"seq": -1}, "seq"),
        ({"v": 2}, "v"),
        ({"v": 0}, "v"),
    ],
)
def test_invalid_values_are_rejected(change, field):
    with pytest.raises(ValidationError, match=field):
        RUN_EVENT.validate_python(FINISHED | change)


@pytest.mark.parametrize(
    "field", ["v", "run_id", "seq", "ts", "type", "node_id", "usage"]
)
def test_a_missing_field_is_rejected(field):
    with pytest.raises(ValidationError, match=field):
        RUN_EVENT.validate_python({k: v for k, v in FINISHED.items() if k != field})


@pytest.mark.parametrize(
    "change",
    [{"outptu": "x"}, {"usage": {"totalTokens": 1, "cacheReadInputTokens": 0}}],
    ids=["event", "usage"],
)
def test_unknown_fields_are_rejected(change):
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RUN_EVENT.validate_python(FINISHED | change)


def test_unknown_topology_fields_are_rejected():
    started = {
        "v": 1,
        "run_id": "r",
        "seq": 0,
        "ts": 1.5,
        "type": "run_started",
        "pattern": "graph",
        "orchestrator_id": None,
        "topology": {
            "nodes": [
                {"id": "a", "type": "agent", "model": None, "entry": True, "x": 1}
            ],
            "edges": [],
            "dynamic_edges": False,
        },
    }

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RUN_EVENT.validate_python(started)


def test_tool_status_is_success_or_error_only():
    with pytest.raises(ValidationError, match="status"):
        ToolFinished(
            v=1, run_id="r", seq=0, ts=1.0, node_id="a", tool_use_id="t", tool_name="x",
            status="cancelled", duration_s=None, error=None,
        )  # fmt: skip


def test_topology_node_type_is_agent_graph_or_swarm_only():
    with pytest.raises(ValidationError, match="type"):
        TopologyNode(id="a", type="workflow", model=None, entry=True)
